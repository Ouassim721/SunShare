"""Preuves : SunShare face à ses concurrents, chiffres, verdicts et phrases (A1).

    python -m sunshare.experiments.evidence    ->  experiments/results/evidence/evidence.json

L'interface affiche ce fichier sans rien en déduire. Chaque phrase de conclusion est fabriquée à partir des
verdicts : un résultat défavorable donne une phrase défavorable (tests/test_evidence.py). Une case ne dit
« gagne » que si l'écart est établi, selon la règle de l'ADR-019.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from typing import Any

import numpy as np
import pandas as pd
import yaml

from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR, deep_merge, load_settings
from sunshare.core.engine import NeighborhoodEngine
from sunshare.experiments.objectives import Campaign, fr
from sunshare.experiments.runner_ray import WORKERS
from sunshare.experiments.statistics import LOSS, TIE, WIN, compare, correct_family, mean_interval, rules
from sunshare.metrics.summary import summarize

FOLDER = RESULTS_DIR / "evidence"
NAMES = {
    "C1": "Aujourd'hui", "C2": "Règles simples", "C2I": "IA isolée", "C3R": "IA centralisée", "C3": "Limite théorique",
    "C6": "SunShare",
}  # fmt: skip
AGAINST = {
    "C1": "la situation d'aujourd'hui",
    "C2": "les règles simples",
    "C2I": "l'IA isolée",
    "C3R": "l'IA centralisée",
}


FACING = {
    "C1": "à la situation d'aujourd'hui",
    "C2": "aux règles simples",
    "C2I": "à l'IA isolée",
    "C3R": "à l'IA centralisée",
}


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "evidence.yaml").read_text(encoding="utf-8"))
    if QUICK:
        plan["courbes"] |= {"seeds": 2, "scenarios": {"ete": plan["courbes"]["scenarios"]["ete"]}}
        plan["degradation"]["seeds"] = 2
        plan["degradation"]["messages"]["pertes"] = [0.0, 0.2]
        plan["degradation"]["panne"]["heures"] = [7, 19]
    return plan


# --- 1. Le verdict : critères x concurrents ---------------------------------------------------------------------


def verdict_table(campaign: Campaign, plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Une ligne par journée et par critère. Tous les tests de la page sont corrigés ensemble."""
    ours, rivals = plan["reference"], plan["concurrents"]
    rows, tests = [], {}
    for day, info in plan["journees"].items():
        for number, rule in enumerate(plan["criteres"]):
            scenario = rule.get("scenario", info["scenario"])
            names = rule.get("variantes", {})
            series = {
                code: campaign.series(rule["experience"], scenario, names.get(code, code), rule["cle"])
                for code in (ours, *rivals)
            }
            row = {k: rule[k] for k in ("cle", "nom", "unite", "digits", "sens", "pourquoi")}
            row |= {"journee": day, "rang": number, "valeur": round(float(series[ours].mean()), 4)}
            try:  # la limite théorique est un repère : elle n'a pas de verdict
                limit = campaign.series(rule["experience"], scenario, plan["limite"], rule["cle"])
                row["limite"] = round(float(limit.mean()), 4) if not names else None
            except KeyError:
                row["limite"] = None
            for code in rivals:
                tests[f"{day}|{number}|{code}"] = compare(series[ours], series[code])
                row.setdefault("moyennes", {})[code] = round(float(series[code].mean()), 4)
            rows.append(row)
    corrected = correct_family(tests)
    for row in rows:
        row["cases"] = {}
        for code in rivals:
            c = corrected[f"{row['journee']}|{row['rang']}|{code}"]
            row["cases"][code] = {
                "moyenne": row["moyennes"][code], "verdict": c.verdict(row["sens"] == "bas"), "ecart": round(c.mean, 4),
                "intervalle": [round(c.low, 4), round(c.high, 4)], "p_holm": round(c.p_holm, 6),
                "effet": round(c.effect, 2) if np.isfinite(c.effect) else None, "effet_rang": round(c.rank_effect, 3),
                "tirages": c.pairs,
            }  # fmt: skip
        del row["moyennes"]
        # Pour trier par écart mesuré : écart moyen aux concurrents, en part de leur valeur.
        gaps = [
            abs(x["ecart"]) / max(abs(x["moyenne"]), abs(row["valeur"]), 1e-9) for x in row["cases"].values()
        ]
        row["force"] = round(float(np.mean(gaps)), 4)
    return rows


def headline(rows: list[dict[str, Any]], day_name: str) -> str:
    """La phrase du haut de page, face au concurrent le plus fort : l'IA centralisée."""
    verdicts = [row["cases"]["C3R"]["verdict"] for row in rows]
    won, lost, tied = (verdicts.count(v) for v in (WIN, LOSS, TIE))
    cost = next(r for r in rows if r["cle"] == "cout_total_dh_j" and "panne" not in r["nom"])
    case = cost["cases"]["C3R"]
    says = {
        WIN: "SunShare coûte moins cher que l'IA centralisée",
        LOSS: "SunShare coûte plus cher que l'IA centralisée",
        TIE: "aucune différence de coût n'est établie avec l'IA centralisée",
    }[case["verdict"]]
    return (
        f"{day_name}, {says} ({fr(cost['valeur'])} contre {fr(case['moyenne'])} DH). "
        f"Sur {len(rows)} critères face à elle, SunShare gagne {won} fois, perd {lost} fois, et fait {tied} fois jeu égal."
    )


def rival_lines(rows: list[dict[str, Any]], rivals: list[str]) -> list[dict[str, Any]]:
    """Une phrase par concurrent, avec ses victoires sur SunShare nommées."""
    lines = []
    for code in rivals:
        verdicts = {row["nom"]: row["cases"][code]["verdict"] for row in rows}
        lost = [name for name, v in verdicts.items() if v == LOSS]
        won = sum(v == WIN for v in verdicts.values())
        text = f"Face {FACING[code]}, SunShare gagne sur {won} critères sur {len(rows)}"
        text += (
            f" et perd sur : {', '.join(n[0].lower() + n[1:] for n in lost)}."
            if lost
            else ", sans en perdre un seul."
        )
        lines.append({"contre": code, "gagnes": won, "perdus": len(lost), "phrase": text})
    return lines


# --- 2. Courbes : la même journée, cinq quartiers -----------------------------------------------------------------


def _curves(job: tuple[str, str, int, dict[str, Any]]) -> tuple[list[float], list[float]]:
    """Puissance au transformateur (kW) et coût cumulé (réseau et usure, DH) à chaque quart d'heure."""
    code, scenario, seed, overrides = job
    settings = load_settings(code, scenario, overrides=deep_merge(overrides, {"simulation": {"seed": seed}}))
    model = NeighborhoodEngine(settings)
    spent = []
    while model.t < model.total_steps:
        model.step()
        grid = sum(a.ledger.grid_cost - a.ledger.export_income for a in model.trading_agents)
        spent.append(grid + sum(a.battery.wear_dh for a in model.trading_agents if a.battery))
    return [round(float(x), 3) for x in model.recorder.transformer_kw], [round(float(x), 3) for x in spent]


def _band(table: np.ndarray) -> dict[str, list[float]]:
    low, high = mean_interval(table)
    return {
        "moyenne": [round(float(x), 1) for x in table.mean(axis=0)],
        "bas": [round(float(x), 1) for x in low],
        "haut": [round(float(x), 1) for x in high],
    }


def day_curves(pool: ProcessPoolExecutor, plan: dict[str, Any]) -> list[dict[str, Any]]:
    cfg = plan["courbes"]
    seeds = range(1, cfg["seeds"] + 1)
    jobs = {}
    for name, info in cfg["scenarios"].items():
        for code in cfg["variantes"]:
            overrides = deep_merge(info.get("pour_tous", {}), info.get("reglages", {}).get(code, {}))
            jobs[name, code] = [(code, info["scenario"], seed, overrides) for seed in seeds]
    flat = [job for group in jobs.values() for job in group]
    results = iter(pool.map(_curves, flat, chunksize=4))
    curves = {where: [next(results) for _ in group] for where, group in jobs.items()}
    return [
        {
            "cle": name, "nom": info["nom"], "heure": info.get("heure"),
            "courbes": {
                code: {
                    "kw": _band(np.array([kw for kw, _ in curves[name, code]])),
                    "dh": _band(np.array([dh for _, dh in curves[name, code]])),
                }
                for code in cfg["variantes"]
            },
        }
        for name, info in cfg["scenarios"].items()
    ]  # fmt: skip


# --- 3. Et si ça tourne mal ? ---------------------------------------------------------------------------------------


def _measure(key: str, job: tuple[str, str, int, dict[str, Any]]) -> float:
    code, scenario, seed, overrides = job
    settings = load_settings(code, scenario, overrides=deep_merge(overrides, {"simulation": {"seed": seed}}))
    return float(summarize(NeighborhoodEngine(settings).run())[key])


def degradation(pool: ProcessPoolExecutor, plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Coût et besoins vitaux selon les messages perdus ; coût selon l'heure de panne du nœud central."""
    cfg = plan["degradation"]
    seeds, lost, failure = range(1, cfg["seeds"] + 1), cfg["messages"], cfg["panne"]
    figures = [
        ("messages_cout", "Des messages se perdent : le coût", "messages perdus", "%", "cout_total_dh_j", "DH/j",
         [(100 * p, {c: {"network": {"loss_probability": p}} for c in cfg["variantes"]}) for p in lost["pertes"]], lost["cout"]),
        ("messages_vital", "Des messages se perdent : les besoins vitaux pendant un blackout", "messages perdus", "%",
         "vital_servi_pct", "%",
         [(100 * p, {c: {"network": {"loss_probability": p}} for c in cfg["variantes"]}) for p in lost["pertes"]], lost["vital"]),
        ("panne_cout", "Le nœud le plus important tombe : le coût, selon l'heure", "heure de la panne", "h", "cout_total_dh_j", "DH/j",
         [(h, {c: {failure["reglages"][c]: {"fail_hour": float(h)}} if c in failure["reglages"] else {}
               for c in cfg["variantes"]}) for h in failure["heures"]], failure["scenario"]),
    ]  # fmt: skip
    out = []
    for name, title, axis, unit_x, key, unit, points, scenario in figures:
        jobs = [(c, scenario, s, o[c]) for _, o in points for c in cfg["variantes"] for s in seeds]
        values = np.array(list(pool.map(partial(_measure, key), jobs, chunksize=4)))
        table = values.reshape(len(points), len(cfg["variantes"]), len(seeds))
        lines = {}
        for k, code in enumerate(cfg["variantes"]):
            lines[code] = _band(table[:, k].T)
        gap = table[:, cfg["variantes"].index("C6")] - table[:, cfg["variantes"].index("C3R")]
        out.append({
            "cle": name, "titre": title, "axe": axis, "unite_x": unit_x, "unite": unit, "x": [x for x, _ in points],
            "lignes": lines, "verdicts": point_verdicts(name, gap),
        })  # fmt: skip
    return out


def point_verdicts(name: str, gap: np.ndarray) -> list[str]:
    """Verdict de SunShare face à l'IA centralisée à chaque point mesuré, corrigé pour l'ensemble des points."""
    corrected = correct_family({str(i): compare(g, 0 * g) for i, g in enumerate(map(pd.Series, gap))})
    return [c.verdict(low_is_better=name != "messages_vital") for c in corrected.values()]


def degradation_sentence(name: str, x: list[float], verdicts: list[str]) -> str:
    """Conclusion par plages : « de 5 à 40 % de messages perdus ». L'intervalle décide, pas la moyenne."""
    says = {
        WIN: "SunShare résiste mieux que l'IA centralisée",
        LOSS: "SunShare résiste moins bien que l'IA centralisée",
        TIE: "aucune différence établie avec l'IA centralisée",
    }
    if len(set(verdicts)) == 1:
        sentence = f"{says[verdicts[0]]} sur tous les points mesurés."
        return sentence[0].upper() + sentence[1:]
    unit = "\u00a0h" if name == "panne_cout" else "\u00a0% de messages perdus"
    ranges: list[list[float]] = []
    for k, value in enumerate(x):  # regroupe les points voisins de même verdict
        if k and verdicts[k] == verdicts[k - 1]:
            ranges[-1][1] = value
        else:
            ranges.append([value, value])
    starts = [k for k in range(len(x)) if k == 0 or verdicts[k] != verdicts[k - 1]]
    parts = []
    for k, (low, high) in zip(starts, ranges, strict=True):
        where = f"à {fr(low)}{unit}" if low == high else f"de {fr(low)} à {fr(high)}{unit}"
        parts.append(f"{where}, {says[verdicts[k]]}")
    sentence = " ; ".join(parts) + "."
    return sentence[0].upper() + sentence[1:]


# --- 4. Ce que l'on perd, et pourquoi l'on gagne ---------------------------------------------------------------------


def losses(campaign: Campaign, plan: dict[str, Any], rows: list[dict[str, Any]]) -> list[str]:
    """Bloc toujours visible : prix de la décentralisation, messages, et cas où un concurrent gagne."""
    lines = []
    for info in plan["journees"].values():
        gap = campaign.compare("concurrents", info["scenario"], "C6", plan["limite"], "cout_total_dh_j")
        limit = campaign.mean("concurrents", info["scenario"], plan["limite"], "cout_total_dh_j")
        if gap.low > 0:
            lines.append(
                f"{info['nom']}, se passer de chef coûte {fr(gap.mean, 1)} DH de plus ({fr(100 * gap.mean / limit, 1)} %) "
                "que la limite théorique, un chef qui connaîtrait l'avenir."
            )
    for row in rows:
        beaten = [code for code, case in row["cases"].items() if case["verdict"] == LOSS]
        if not beaten or row["cle"] == "messages_par_pas":
            continue
        who = " et ".join(f"{AGAINST[c]} ({fr(row['cases'][c]['moyenne'], row['digits'])})" for c in beaten)
        day = plan["journees"][row["journee"]]["nom"]
        lines.append(f"{day}, {row['nom'][0].lower() + row['nom'][1:]} : SunShare ({fr(row['valeur'], row['digits'])} "
                     f"{row['unite']}) perd contre {who}.")  # fmt: skip
    talk = next((r for r in rows if r["cle"] == "messages_par_pas"), None)
    if talk:
        lines.append(f"SunShare parle beaucoup : {fr(talk['valeur'])} messages par quart d'heure pour tout le quartier, "
                     f"contre {fr(talk['cases']['C3R']['moyenne'])} pour l'IA centralisée.")  # fmt: skip
    return lines


def causes(rows: list[dict[str, Any]], plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Chaque cause, avec le chiffre qui la prouve un jour d'été ; sans gain établi, elle n'est pas affichée."""
    summer = [r for r in rows if r["journee"] == "ete"]
    out = []
    for cause in plan["causes"]:
        if cause["critere"] == "panne":
            row = next(r for r in summer if "panne" in r["nom"])
        else:
            row = next(r for r in summer if r["cle"] == cause["critere"] and "panne" not in r["nom"])
        case = row["cases"][cause["contre"]]
        if case["verdict"] != WIN:
            continue
        proof = (
            f"{row['nom']} : {fr(row['valeur'], row['digits'])} {row['unite']} avec SunShare, "
            f"{fr(case['moyenne'], row['digits'])} avec {AGAINST[cause['contre']]}."
        )
        shown = {k: cause[k] for k in ("cle", "titre", "texte", "scenario", "comparer")}
        out.append(shown | {"preuve": proof, "reglages": cause.get("reglages", {})})
    return out


def cascade(campaign: Campaign) -> dict[str, Any] | None:
    """De « Aujourd'hui » à « SunShare », brique par brique (parts de Shapley, ablation.py)."""
    path = RESULTS_DIR / "ablation" / "ablation.json"
    if not path.exists():
        return None
    facts = json.loads(path.read_text(encoding="utf-8"))
    for line in facts["lignes"]:
        today = campaign.mean("configurations", line["scenario"], "C1", line["indicateur"])
        line["aujourdhui"] = round(today, 4)
        useful = sorted((p for p in line["parts"] if p["verdict"] == "utile"), key=lambda p: p["part"])
        weak = [p["nom"] for p in line["parts"] if p["verdict"] != "utile"]
        text = (
            f"La brique qui compte le plus : {useful[0]['nom'].lower()}."
            if useful
            else "Aucune brique n'a d'effet établi."
        )
        if weak:
            text += f" Sans gain établi ici : {', '.join(n[0].lower() + n[1:] for n in weak)}."
        line["phrase"] = text
    return facts


def build(campaign: Campaign, plan: dict[str, Any]) -> dict[str, Any]:
    """Tout ce qui se calcule sans simuler."""
    rows = verdict_table(campaign, plan)
    by_day = {day: [r for r in rows if r["journee"] == day] for day in plan["journees"]}
    return {
        "tirages": rows[0]["cases"][plan["concurrents"][0]]["tirages"], "confiance": rules()["confiance"],
        "noms": NAMES, "reference": plan["reference"], "concurrents": plan["concurrents"], "limite": plan["limite"],
        "journees": [
            {"cle": day, "nom": plan["journees"][day]["nom"], "phrase": headline(by_day[day], plan["journees"][day]["nom"]),
             "concurrents": rival_lines(by_day[day], plan["concurrents"])}
            for day in plan["journees"]
        ],
        "criteres": rows, "pertes": losses(campaign, plan, rows), "causes": causes(rows, plan), "cascade": cascade(campaign),
    }  # fmt: skip


def known_limits() -> list[str]:
    """Limites mesurées ailleurs, à dire à côté des victoires : fuite des ordres (A13), longs blackouts (A22), complices (A19)."""
    lines = []
    leak, crisis = RESULTS_DIR / "privacy" / "vie_privee.json", RESULTS_DIR / "verifications" / "duree.json"
    if leak.exists():
        lines.append(json.loads(leak.read_text(encoding="utf-8"))["phrases"]["fuite"])
    if crisis.exists():
        measured = json.loads(crisis.read_text(encoding="utf-8"))
        kept = round(100 * load_settings("C6").community_battery.island_reserve_soc)
        for line in measured["lignes"]:
            if line["reserve_pct"] == kept and line["vital_premier_manque_h"] < measured["duree_h"]:
                lines.append(f"Pendant un long blackout en {line['saison']}, les besoins vitaux commencent à manquer après "
                             f"{fr(line['vital_premier_manque_h'])} h en moyenne, {fr(line['premier_manque_pire_h'])} h au pire.")  # fmt: skip
    cheats = RESULTS_DIR / "cheating" / "triche.json"
    if cheats.exists():
        measured = json.loads(cheats.read_text(encoding="utf-8"))
        name = "À deux, chacun son tour"
        cost = next(x for x in measured["couts"] if x["nom"] == name and x["protege"])
        seen = next(
            x for x in measured["detection"]["lignes"] if x["nom"] == name and x["defense"] == "reputation"
        )
        lines.append(f"Deux tricheurs qui se relaient échappent à la réputation ({seen['rappel_pct']} % trouvés). Ils n'y gagnent rien, "
                     f"mais le quartier paie {fr(cost['surcout']['moyenne'], 1)} DH de plus par jour.")  # fmt: skip
    return lines


def finish(facts: dict[str, Any]) -> dict[str, Any]:
    """Phrases tirées des courbes de dégradation ; une défaite y est ajoutée à ce que l'on perd."""
    for d in facts["degradation"]:
        d["phrase"] = degradation_sentence(d["cle"], d["x"], d["verdicts"])
        lost = [k for k, v in enumerate(d["verdicts"]) if v == LOSS]
        if lost:
            worst = lost[-1]
            ours, theirs = (d["lignes"][c]["moyenne"][worst] for c in ("C6", "C3R"))
            point = f"{fr(d['x'][worst])}\u00a0{'h' if d['unite_x'] == 'h' else '% de messages perdus'}"
            facts["pertes"].append(f"{d['titre']}, à {point}, SunShare ({fr(ours, 1)} {d['unite']}) perd contre l'IA centralisée "
                                   f"({fr(theirs, 1)}).")  # fmt: skip
    facts["pertes"] += known_limits()
    return facts


def main() -> None:
    """`--textes` : refait tableaux et phrases en gardant les courbes déjà simulées."""
    plan, start = read_plan(), time.perf_counter()
    facts, path = build(Campaign(), plan), FOLDER / "evidence.json"
    if "--textes" in sys.argv:
        old = json.loads(path.read_text(encoding="utf-8"))
        facts |= {k: old[k] for k in ("courbes", "degradation")}
    else:
        with ProcessPoolExecutor(WORKERS) as pool:
            facts["courbes"] = day_curves(pool, plan)
            print(f"courbes : {time.perf_counter() - start:.0f} s", flush=True)
            facts["degradation"] = degradation(pool, plan)
    finish(facts)
    FOLDER.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(facts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for day in facts["journees"]:
        print(day["phrase"])
    print(*facts["pertes"], *(d["phrase"] for d in facts["degradation"]), sep="\n")
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
