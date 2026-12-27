"""Une journée de Ramadan : SunShare s'adapte-t-il à d'autres habitudes ? (A20 ; P2, P3, P5)

    python -m sunshare.experiments.ramadan [--textes]

Même saison, mêmes tirages, quatre journées : mars ordinaire (UTC+1), mars à l'heure GMT, Ramadan installé (GMT, repas du soir
et de l'aube), et premier jour, quand les agents ne connaissent encore que des journées ordinaires. On sépare ainsi l'effet
de l'horloge de celui des habitudes. Rien n'est réentraîné.
Le Maroc est à GMT toute l'année depuis le 20 septembre 2026, alors que le projet simule UTC+1 : on mesure aussi ce que
cela change en été et en hiver.
Les habitudes décalées sont des hypothèses [HYP] : configs/scenarios/ramadan.yaml.

Écrit experiments/results/ramadan/ramadan.json.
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

from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR, load_settings
from sunshare.core.engine import NeighborhoodEngine
from sunshare.experiments.statistics import Comparison, compare, correct_family
from sunshare.metrics.summary import summarize

FOLDER = RESULTS_DIR / "ramadan"
MEASURES = ("cout_total_dh_j", "pointe_soir_kw", "pointe_jour_kw", "surcharge_h", "autoconsommation_pct", "confort_respecte_pct",
            "erreur_prevision_pct")  # fmt: skip
ORDINARY, GMT, FIRST, SETTLED = "Mars ordinaire", "Mars à l'heure GMT", "Ramadan, premier jour", "Ramadan"
SHIFTED = {"utc_offset_h": 0, "timezone": "Etc/GMT"}


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "ramadan.yaml").read_text(encoding="utf-8"))
    return plan | {"seeds": 2} if QUICK else plan


def forecast_error(model: NeighborhoodEngine) -> float:
    """Erreur moyenne de la prévision faite à 7 h pour la journée, par heure, en % de la consommation des foyers."""
    homes = [h.index for h in model.buildings if h.spec.is_household]
    day = model.clock.steps_per_day
    guess = (
        np.stack([model.forecaster.load(i, 0, day) for i in homes]).reshape(len(homes), 24, -1).mean(axis=2)
    )
    real = model.base_kw[homes, :day].reshape(len(homes), 24, -1).mean(axis=2)
    return 100 * float((np.abs(guess - real).mean(axis=1) / real.mean(axis=1)).mean())


def one_day(plan: dict[str, Any], job: tuple[str, str, int]) -> dict[str, Any]:
    day, configuration, seed = job
    overrides = dict(plan["days"][day])
    scenario = overrides.pop("scenario")
    model = NeighborhoodEngine(
        load_settings(configuration, scenario, overrides=overrides | {"simulation": {"seed": seed}})
    )
    error = forecast_error(model)
    model.run()
    homes = [h.index for h in model.buildings if h.spec.is_household]
    facts = summarize(model) | {"erreur_prevision_pct": error}
    return {"jour": day, "configuration": configuration, "graine": seed, **{k: facts[k] for k in MEASURES},
            "charge_kw": model.base_kw[homes].sum(axis=0), "soleil_kw": model.pv_kw.sum(axis=0)}  # fmt: skip


def _gap(c: Comparison) -> dict[str, Any]:
    return {
        "moyenne": round(c.mean, 1),
        "bas": round(c.low, 1),
        "haut": round(c.high, 1),
        "verdict": c.verdict(),
    }


def analyse(plan: dict[str, Any], frame: pd.DataFrame) -> dict[str, Any]:
    """Moyennes et écarts appariés de coût : effet de l'horloge, effet des habitudes, et SunShare contre l'IA centralisée."""
    wide = frame.pivot(index="graine", columns=["jour", "configuration"], values=list(MEASURES))
    cost = wide["cout_total_dh_j"]
    tests = {}
    for c in plan["configurations"]:
        tests[GMT, c] = compare(cost[GMT][c], cost[ORDINARY][c])  # l'horloge seule
        for day in (FIRST, SETTLED):
            tests[day, c] = compare(cost[day][c], cost[GMT][c])  # les habitudes seules
    for day in plan["days"]:
        tests["chef", day] = compare(cost[day]["C6"], cost[day]["C3R"])
    tests = correct_family(tests)
    lines = []
    for day in plan["days"]:
        for c in plan["configurations"]:
            line: dict[str, Any] = {"jour": day, "configuration": c}
            line |= {k: round(float(wide[k][day][c].mean()), 2) for k in MEASURES}
            if day != ORDINARY:
                line["ecart"] = _gap(tests[day, c])
            if c == "C6":
                line["ecart_centralisee"] = _gap(tests["chef", day])
            lines.append(line)
    curves = {
        day: {k: np.round(np.mean(list(part[k]), axis=0), 2).tolist() for k in ("charge_kw", "soleil_kw")}
        for day, part in frame[frame["configuration"] == "C6"].groupby("jour")
    }
    return {"lignes": lines, "courbes": curves}


def clock_effect(plan: dict[str, Any], frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Coût d'une journée d'été et d'hiver, à UTC+1 (nos résultats) puis à GMT (l'heure légale depuis septembre 2026)."""
    tests, wide = {}, frame.pivot(index="graine", columns=["jour", "configuration"], values="cout_total_dh_j")
    for season in plan["clock"]["scenarios"]:
        usual, shifted = (wide[f"{season}, {hour}"] for hour in ("UTC+1", "GMT"))
        for c in plan["clock"]["configurations"]:
            tests[season, "horloge", c] = compare(shifted[c], usual[c])
        for hour, table in (("UTC+1", usual), ("GMT", shifted)):
            tests[season, hour, "C6"] = compare(table["C6"], table["C3R"])
    tests = correct_family(tests)
    return [
        {
            "saison": season,
            "couts": {c: [round(float(wide[f"{season}, {h}"][c].mean()), 1) for h in ("UTC+1", "GMT")] for c in plan["clock"]["configurations"]},
            "ecarts": {c: _gap(tests[season, "horloge", c]) for c in plan["clock"]["configurations"]},
            "contre_centralisee": {h: _gap(tests[season, h, "C6"]) for h in ("UTC+1", "GMT")},
        }
        for season in plan["clock"]["scenarios"]
    ]  # fmt: skip


def n(value: float, digits: int = 0) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def sentences(facts: dict[str, Any]) -> dict[str, str]:
    lines = {(x["jour"], x["configuration"]): x for x in facts["lignes"]}
    gmt, first, settled = (lines[d, "C6"] for d in (GMT, FIRST, SETTLED))
    chief, change = settled["ecart_centralisee"], settled["ecart"]
    word = {
        "gagne": "coûte moins cher",
        "perd": "coûte plus cher",
        "égalité": "ne coûte ni plus ni moins de façon établie",
    }
    against = {"gagne": "SunShare reste moins chère que l'IA centralisée", "perd": "SunShare reste plus chère que l'IA centralisée",
               "égalité": "Aucune différence établie avec l'IA centralisée"}  # fmt: skip
    status_quo = 100 * (1 - settled["cout_total_dh_j"] / lines[SETTLED, "C1"]["cout_total_dh_j"])
    seasons = " ; ".join(
        f"{x['saison'].lower()} : {n(x['couts']['C6'][0])} DH par jour à GMT+1, {n(x['couts']['C6'][1])} à GMT"
        for x in facts["horloge"]
    )
    moved = [
        x["saison"].lower()
        for x in facts["horloge"]
        if len({g["verdict"] for g in x["contre_centralisee"].values()}) > 1
    ]
    verdict = (
        f"Le verdict face à l'IA centralisée change ({', '.join(moved)})."
        if moved
        else "Le verdict face à l'IA centralisée reste le même."
    )
    before, after = (lines[d, "C6"]["pointe_soir_kw"] for d in (ORDINARY, GMT))
    peak = f"En mars, le soleil se couche plus tôt à la montre : la pointe du soir passe de {n(before, 1)} à {n(after, 1)} kW."
    return {
        "adaptation": f"Avec SunShare, une journée de Ramadan {word[change['verdict']]} qu'une journée ordinaire de mars à la même heure légale "
                      f"({n(settled['cout_total_dh_j'])} DH contre {n(gmt['cout_total_dh_j'])}). Le confort est respecté à {n(settled['confort_respecte_pct'])} %, "
                      f"et le quartier paie {n(status_quo)} % de moins que sans SunShare.",
        "centralisee": f"{against[chief['verdict']]} ({n(settled['cout_total_dh_j'])} DH contre {n(lines[SETTLED, 'C3R']['cout_total_dh_j'])}).",
        "surprise": f"Le premier jour, les prévisions se trompent davantage : {n(first['erreur_prevision_pct'])} % d'erreur au lieu de "
                    f"{n(gmt['erreur_prevision_pct'])}. Une semaine plus tard, elles sont à {n(settled['erreur_prevision_pct'])} %, sans réapprendre : "
                    f"le modèle lit les habitudes récentes. Le premier jour coûte {n(first['cout_total_dh_j'])} DH.",
        "reserve": "Ces habitudes sont supposées : aucune mesure publique de la consommation marocaine pendant le Ramadan n'a été trouvée.",
        "horloge": f"Depuis le 20 septembre 2026, le Maroc vit à GMT toute l'année ; nos autres résultats sont à GMT+1. Ce que cela change avec SunShare, {seasons}. {peak} {verdict}",
    }  # fmt: skip


def publish(facts: dict[str, Any]) -> None:
    facts["phrases"] = sentences(facts)
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "ramadan.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    """`--textes` : refait seulement les phrases, à partir des mesures déjà publiées."""
    if "--textes" in sys.argv:
        return publish(json.loads((FOLDER / "ramadan.json").read_text(encoding="utf-8")))
    plan, start = read_plan(), time.perf_counter()
    jobs = [
        (d, c, s) for d in plan["days"] for c in plan["configurations"] for s in range(1, plan["seeds"] + 1)
    ]
    clock = {
        "days": {
            f"{season}, {hour}": {"scenario": name} | ({"site": SHIFTED} if hour == "GMT" else {})
            for season, name in plan["clock"]["scenarios"].items()
            for hour in ("UTC+1", "GMT")
        }
    }
    hours = [
        (d, c, s)
        for d in clock["days"]
        for c in plan["clock"]["configurations"]
        for s in range(1, plan["seeds"] + 1)
    ]
    with ProcessPoolExecutor(plan["workers"]) as pool:
        frame = pd.DataFrame(pool.map(partial(one_day, plan), jobs, chunksize=2))
        seasons = pd.DataFrame(pool.map(partial(one_day, clock), hours, chunksize=2))
    facts = {"tirages": plan["seeds"], **analyse(plan, frame), "horloge": clock_effect(plan, seasons)}
    publish(facts)
    for text in facts["phrases"].values():
        print(text)
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
