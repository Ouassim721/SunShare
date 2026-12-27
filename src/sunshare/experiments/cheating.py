"""Des tricheurs plus malins : qui les voit, et que coûtent-ils vraiment ? (A19 ; P6)

    python -m sunshare.experiments.cheating [--textes]

Six triches, deux défenses. La RÉPUTATION suit livré / promis et exclut en direct. Le DÉTECTEUR D'ANOMALIES lit la journée
entière et compare à des journées honnêtes. Pour être juste, les compteurs sont un peu faux et les honnêtes ratent
parfois une livraison : sans cela, le moindre défaut trahirait un tricheur.
[Cours SMA — confiance ; cours Science des données — anomalies, précision, rappel, ROC]

Écrit experiments/results/cheating/triche.json.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import groupby
from typing import Any

import numpy as np
import pandas as pd
import yaml

from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR, load_settings
from sunshare.core.engine import NeighborhoodEngine
from sunshare.experiments.statistics import compare, correct_family
from sunshare.market.watch import concentration, market_shares
from sunshare.metrics.economics import stored_energy_value
from sunshare.metrics.summary import summarize
from sunshare.trust.anomaly import AnomalyDetector, describe_day, roc

FOLDER = RESULTS_DIR / "cheating"
HONEST = "Aucun tricheur"
DETECTORS = {
    "reputation": "Réputation",
    "moyenne": "Moyenne simple",
    "mediane": "Médiane simple",
    "foret": "Détecteur d'anomalies",
}


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "triche.yaml").read_text(encoding="utf-8"))
    if QUICK:
        plan |= {"seeds": 2, "ordinary_seeds": {"learn": [1001, 1004], "calibrate": [1041, 1044]}}
    return plan


def one_day(plan: dict[str, Any], job: tuple[str, bool, int, str]) -> dict[str, Any]:
    """Une journée C6 : coût du quartier, compte de chaque vendeur, et ce que voient les deux défenses."""
    name, protected, seed, noise = (
        job  # noise : « noise » (compteur de classe 1) ou « rough » (bien plus mauvais)
    )
    cheaters = plan["kinds"].get(name, {}) | {
        "count": plan["cheaters"] if name != HONEST else 0,
        "draw": seed,
    }
    model = NeighborhoodEngine(load_settings("C6", plan["scenario"], overrides={
        "simulation": {"seed": seed}, "cheaters": cheaters, "trust": plan[noise] | {"enabled": protected}}))  # fmt: skip
    model.run()
    trades = model.recorder.trades
    facts, tolerance = summarize(model), model.settings.trust.tolerance
    readings = sorted(model.meter.readings, key=lambda r: r.seller)
    sellers = [{"id": seller, "tricheur": seller in model.cheaters, "exclu": seller in model.trust.first_exclusion,
                "reputation": 1 - float(model.trust.lowest.get(seller, 1.0)), "mesures": describe_day(list(day), tolerance)}
               for seller, day in groupby(readings, key=lambda r: r.seller)]  # fmt: skip
    homes = {h.id: h.ledger.bill + (h.battery.wear_dh - stored_energy_value(model, h.battery) if h.battery else 0.0)
             for h in model.buildings}  # fmt: skip
    return {"nom": name, "protege": protected, "graine": seed, "cout": facts["cout_total_dh_j"], "pertes": facts["pertes_triche_dh_j"],
            "tricheurs": list(model.cheaters), "foyers": homes, "vendeurs": sellers, "parts": {"ventes": market_shares(trades), "achats": market_shares(trades, "buyer")}}  # fmt: skip


# --- 1. Ce que coûte la triche ------------------------------------------------------------------------------------------


def costs(plan: dict[str, Any], days: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Écarts à la MÊME journée sans tricheur : coût du quartier, pertes des voisins, gain du tricheur."""
    found = {(d["nom"], d["protege"], d["graine"]): d for d in days}
    seeds, tests, lines = range(1, plan["seeds"] + 1), {}, []
    for name in plan["kinds"]:
        for on in (True, False):
            mine = [found[name, on, s] for s in seeds]
            calm = [found[HONEST, on, s] for s in seeds]
            tests[name, on, "cout"] = compare(
                pd.Series([d["cout"] for d in mine]), pd.Series([d["cout"] for d in calm])
            )
            bills = [[sum(d["foyers"][c] for c in m["tricheurs"]) / len(m["tricheurs"]) for d in (c0, m)]
                     for m, c0 in zip(mine, calm, strict=True)]  # fmt: skip
            tests[name, on, "gain"] = compare(
                pd.Series([b[0] for b in bills]), pd.Series([b[1] for b in bills])
            )
    tests = correct_family(tests)
    for name in plan["kinds"]:
        for on in (True, False):
            cost, gain = tests[name, on, "cout"], tests[name, on, "gain"]
            lines.append({
                "nom": name, "protege": on, "pertes_dh_j": round(float(np.mean([found[name, on, s]["pertes"] for s in seeds])), 2),
                "cout_dh_j": round(float(np.mean([found[name, on, s]["cout"] for s in seeds])), 1),
                "surcout": {"moyenne": round(cost.mean, 1), "bas": round(cost.low, 1), "haut": round(cost.high, 1), "verdict": cost.verdict()},
                "gain_tricheur": {"moyenne": round(gain.mean, 2), "bas": round(gain.low, 2), "haut": round(gain.high, 2),
                                  "verdict": gain.verdict(low_is_better=False)},
            })  # fmt: skip
    return lines


# --- 2. Qui les voit ? ------------------------------------------------------------------------------------------------


def _table(days: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    sellers = [v for d in days for v in d["vendeurs"]]
    return (np.array([v["mesures"] for v in sellers]), np.array([v["tricheur"] for v in sellers]),
            np.array([v["reputation"] for v in sellers]), np.array([v["exclu"] for v in sellers]))  # fmt: skip


def detection(
    plan: dict[str, Any], ordinary: dict[str, list[dict]], days: list[dict[str, Any]]
) -> dict[str, Any]:
    """Précision, rappel et ROC de chaque défense, triche par triche. Une ligne = un vendeur pendant une journée."""
    learn, calibrate = (_table(ordinary[k])[0] for k in ("learn", "calibrate"))
    forest = AnomalyDetector().fit(learn).calibrate(calibrate, plan["false_alarm"])
    # Références sans apprentissage : une seule mesure, avec la même règle d'alarme que la forêt.
    simple, usual = (float(np.quantile(calibrate[:, k], 1 - plan["false_alarm"])) for k in (0, 4))
    guarded = [d for d in days if d["protege"] and d["nom"] != HONEST]
    result = {"lignes": [], "courbes": {}}
    for name in [*plan["kinds"], "Toutes"]:
        x, guilty, reputation, excluded = _table([d for d in guarded if name in (d["nom"], "Toutes")])
        scores = {
            "reputation": reputation,
            "moyenne": x[:, 0],
            "mediane": x[:, 4],
            "foret": forest.suspicion(x),
        }
        accused = {
            "reputation": excluded,
            "moyenne": x[:, 0] > simple,
            "mediane": x[:, 4] > usual,
            "foret": forest.accuses(x),
        }
        for key, label in DETECTORS.items():
            wrong, right, area = roc(scores[key], guilty)
            hits, alarms = int((accused[key] & guilty).sum()), int(accused[key].sum())
            result["lignes"].append({
                "nom": name, "defense": key, "libelle": label, "aire": round(area, 3), "tricheurs": int(guilty.sum()),
                "trouves": hits, "rappel_pct": round(100 * hits / max(int(guilty.sum()), 1)),
                "precision_pct": round(100 * hits / alarms) if alarms else None,
                "honnetes": int((~guilty).sum()), "accuses_a_tort": alarms - hits,
            })  # fmt: skip
            if name == "Toutes":
                grid = np.linspace(0, 1, 51)
                result["courbes"][key] = np.round(_curve(wrong, right, grid), 3).tolist()
    return result


def _curve(wrong: np.ndarray, right: np.ndarray, grid: np.ndarray) -> np.ndarray:
    """Meilleure part de tricheurs trouvés sans dépasser chaque part d'honnêtes accusés."""
    return np.array([right[wrong <= g + 1e-12].max() for g in grid])


# --- 3. Le gros participant -------------------------------------------------------------------------------------------------


def big_player(days: list[dict[str, Any]]) -> dict[str, Any]:
    """Poids de la batterie commune et de la plus grosse maison, et ce que gagnerait la première à mentir sur son prix.

    Elle ne vend presque rien au marché : elle sert les foyers aidés. C'est comme ACHETEUSE du soleil de midi qu'elle pèse.
    """
    calm = [d["parts"] for d in days if d["nom"] == HONEST and d["protege"]]
    lies = json.loads((RESULTS_DIR / "verifications" / "mensonge.json").read_text(encoding="utf-8"))[
        "lignes"
    ][-1]
    facts = {"mensonge_pct": lies["mensonge_pct"], "gain_commune_dh_j": round(lies["gain_commune_dh_j"], 2), "gain_maisons_dh_j": round(lies["gain_maisons_dh_j"], 2)}  # fmt: skip
    for side in ("ventes", "achats"):
        parts = [p[side] for p in calm]
        others = [max((v for k, v in p.items() if k != "batterie_commune"), default=0.0) for p in parts]
        facts[side] = {
            "commune_pct": round(100 * float(np.mean([p.get("batterie_commune", 0.0) for p in parts]))),
            "premiere_maison_pct": round(100 * float(np.mean(others))),
            "concentration": round(float(np.mean([concentration(p) for p in parts])), 2),
        }  # fmt: skip
    return facts


# --- 4. Phrases et point d'entrée ---------------------------------------------------------------------------------------


def n(value: float, digits: int = 0) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def sentences(facts: dict[str, Any]) -> dict[str, str]:
    on = [x for x in facts["couts"] if x["protege"]]
    off = {x["nom"]: x for x in facts["couts"] if not x["protege"]}
    seen = {(x["nom"], x["defense"]): x for x in facts["detection"]["lignes"]}
    worst = max(on, key=lambda x: x["surcout"]["moyenne"])
    winners = [x["nom"].lower() for x in on if x["gain_tricheur"]["verdict"] == "gagne"]
    unseen = [x["nom"] for x in on if seen[x["nom"], "reputation"]["rappel_pct"] < 20]
    both = [k for k in unseen if seen[k, "foret"]["rappel_pct"] < 20]
    caught = [k for k in unseen if k not in both]
    all_rep, all_forest, all_mean, all_median = (
        seen["Toutes", k] for k in ("reputation", "foret", "moyenne", "mediane")
    )
    rough = {x["defense"]: x for x in facts["detection_compteurs_mauvais"]["lignes"] if x["nom"] == "Toutes"}[
        "foret"
    ]
    best = max(DETECTORS, key=lambda k: seen["Toutes", k]["aire"])
    big = facts["gros_participant"]

    def names(kinds: list[str]) -> str:
        return " et ".join(f"« {k.lower()} »" for k in kinds)

    return {
        "cout": f"Payer seulement ce qui est livré ramène les pertes des voisins à 0 DH. Mais la triche coûte encore : jusqu'à "
                f"{n(worst['surcout']['moyenne'], 1)} DH de plus par jour pour le quartier ({worst['nom'].lower()}), contre "
                f"{n(off[worst['nom']]['surcout']['moyenne'], 1)} sans défense. L'énergie promise et jamais livrée est rachetée au réseau.",
        "gain": ("Avec nos règles, chacune de ces triches fait perdre de l'argent à celui qui triche." if all(x["gain_tricheur"]["verdict"] == "perd" for x in on)
                 else "Avec nos règles, aucune de ces triches ne rapporte de façon établie.") if not winners else
                f"Même avec nos règles, une triche rapporte encore : {', '.join(winners)}.",
        "vus": f"La réputation trouve {all_rep['rappel_pct']} % des tricheurs et accuse {all_rep['accuses_a_tort']} honnêtes sur {all_rep['honnetes']}. "
               f"Le détecteur d'anomalies en trouve {all_forest['rappel_pct']} % et en accuse {all_forest['accuses_a_tort']}."
               + (f" Il voit {names(caught)}, que la réputation laisse passer." if caught else "")
               + (f" Personne ne voit bien {names(both)}." if both else ""),
        "simple": f"Une seule mesure suffit-elle ? La moyenne de l'énergie manquante trouve {all_mean['rappel_pct']} % des tricheurs, la médiane "
                  f"{all_median['rappel_pct']} %. Chacune rate une famille de triches ; le détecteur les lit ensemble. "
                  f"Sur l'ensemble des réglages, le meilleur classement est celui de : {DETECTORS[best].lower()} (aire {n(seen['Toutes', best]['aire'], 2)}).",
        "limite": f"Ce résultat dépend des compteurs. Avec des lectures {n(facts['bruit_mauvais']['meter_error'] / facts['bruit']['meter_error'])} fois moins précises et "
                  f"{n(facts['bruit_mauvais']['incident_probability'] / facts['bruit']['incident_probability'])} fois plus d'incidents honnêtes, le détecteur ne trouve plus que "
                  f"{rough['rappel_pct']} % des tricheurs, avec {rough['accuses_a_tort']} honnêtes accusés sur {rough['honnetes']}.",
        "poids": f"La batterie commune achète {big['achats']['commune_pct']} % de l'énergie du marché, plus que n'importe quel autre acheteur ({big['achats']['premiere_maison_pct']} % au plus). "
                 f"En offrant {big['mensonge_pct']} % de moins que ce que l'énergie vaut pour elle, elle ferait baisser le prix et gagnerait {n(big['gain_commune_dh_j'], 1)} DH par jour. Ce n'est pas "
                 "une triche : elle tient ses promesses, donc aucun compteur ne le voit. Elle appartient à tous : sa règle de prix doit rester publique.",
    }  # fmt: skip


def publish(facts: dict[str, Any]) -> None:
    facts["phrases"] = sentences(facts)
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "triche.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    """`--textes` : refait seulement les phrases, à partir des mesures déjà publiées."""
    if "--textes" in sys.argv:
        return publish(json.loads((FOLDER / "triche.json").read_text(encoding="utf-8")))
    plan, start = read_plan(), time.perf_counter()
    seeds = range(1, plan["seeds"] + 1)
    jobs = [
        (name, on, s, "noise") for name in [HONEST, *plan["kinds"]] for on in (True, False) for s in seeds
    ]
    worse = [(name, True, s, "rough") for name in plan["kinds"] for s in seeds]
    with ProcessPoolExecutor(plan["workers"]) as pool:
        run = partial(pool.map, partial(one_day, plan), chunksize=4)
        days = list(run(jobs))
        bad_days = list(run(worse))
        ordinary, bad_ordinary = (
            {k: list(run([(HONEST, True, s, noise) for s in range(a, b + 1)])) for k, (a, b) in plan["ordinary_seeds"].items()}
            for noise in ("noise", "rough")
        )  # fmt: skip
    base = [d["cout"] for d in days if d["nom"] == HONEST and d["protege"]]
    facts = {
        "tirages": plan["seeds"], "tricheurs_par_jour": plan["cheaters"], "cout_sans_tricheur_dh_j": round(float(np.mean(base)), 1),
        "bruit": plan["noise"], "fausse_alarme_visee": plan["false_alarm"], "couts": costs(plan, days),
        "detection": detection(plan, ordinary, days),
        "bruit_mauvais": plan["rough"], "detection_compteurs_mauvais": detection(plan, bad_ordinary, bad_days), "gros_participant": big_player(days),
    }  # fmt: skip
    publish(facts)
    for text in facts["phrases"].values():
        print(text)
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
