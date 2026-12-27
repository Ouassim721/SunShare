"""La fourchette tient-elle sa promesse, et à quoi sert-elle ? (A18 ; P2, P5, P7)

    python -m sunshare.experiments.uncertainty [--textes]

(1) Taux de couverture réel des fourchettes, sur des journées que ni le modèle ni le réglage n'ont vues.
(2) Effet d'une réserve de batterie qui grandit avec l'incertitude, sur la même journée et les mêmes tirages.
[Cours Science des données — prévision conforme, quantiles, validation]

Écrit experiments/results/uncertainty/incertitude.json.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import numpy as np
import pandas as pd
import yaml

from sunshare.core.config import CONFIG_DIR, MODELS_DIR, QUICK, RESULTS_DIR
from sunshare.core.engine import simulate
from sunshare.experiments.statistics import compare, correct_family, mean_interval
from sunshare.learning.forecasting.conformal import (
    LEVEL,
    HourlyBand,
    energy_margins,
    residuals,
    width,
)
from sunshare.learning.forecasting.dataset import STEPS, build_federated_dataset
from sunshare.learning.forecasting.network import NumpyForecastNet
from sunshare.metrics.summary import summarize

FOLDER = RESULTS_DIR / "uncertainty"
MEASURES = {"cout_total_dh_j": "Coût du quartier", "pointe_soir_kw": "Pointe du soir", "pointe_jour_kw": "Pointe sur 24 h",
            "effort_modeste_pct": "Effort des foyers modestes"}  # fmt: skip


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "incertitude.yaml").read_text(encoding="utf-8"))
    return plan | {"seeds": 2} if QUICK else plan


# --- 1. La promesse ---------------------------------------------------------------------------------------------------


def coverage(plan: dict[str, Any]) -> dict[str, Any]:
    """Part des heures vraiment dans la fourchette, foyer par foyer, puis moyenne et intervalle entre foyers."""
    houses, net = build_federated_dataset(), NumpyForecastNet.load(MODELS_DIR / "federated_forecaster.npz")
    bands = [HourlyBand(net, h) for h in houses]
    errors = [np.abs(residuals(net, h, "test")) for h in houses]

    def line(name: str, promise: float, rates: list[float], widths: list[float] | None = None) -> dict:
        low, high = mean_interval(np.array(rates))
        return {"nom": name, "promis_pct": 100 * promise, "reel_pct": round(100 * float(np.mean(rates)), 1),
                "intervalle": [round(100 * float(low), 1), round(100 * float(high), 1)],
                "pire_foyer_pct": round(100 * min(rates), 1),
                "demi_largeur_pct": round(100 * float(np.mean(widths)), 1) if widths else None}  # fmt: skip

    lines = []
    for level in plan["levels"]:
        fixed = [width(b.scores.ravel(), level) * b.usual[_hours(b)] for b in bands]
        rates = [float((e <= w).mean()) for e, w in zip(errors, fixed, strict=True)]
        lines.append(line("Réglage fixe", level, rates, [w.mean() for w in fixed]))
    daily = [b.half_width("test", daily=True) for b in bands]
    lines.append(line("Réglage refait chaque jour", LEVEL, [float((e <= w).mean()) for e, w in zip(errors, daily, strict=True)],
                      [w.mean() for w in daily]))  # fmt: skip
    energy = [float((np.cumsum(residuals(net, h, "test"), axis=1) <= energy_margins(net, h)).mean()) for h in houses]  # fmt: skip
    lines.append(line("Énergie des prochaines heures (haut seulement)", LEVEL, energy))
    return {"foyers": len(houses), "lignes": lines, "exemple": example(plan, houses, bands)}


def _hours(band: HourlyBand) -> np.ndarray:
    from sunshare.learning.forecasting.conformal import clock_hours

    return clock_hours(band.house, "test")


def example(plan: dict[str, Any], houses: list, bands: list[HourlyBand]) -> dict[str, Any]:
    """Une journée d'un foyer, prévue à 7 h : prévision, fourchette et réalité (kW)."""
    index = [h.name for h in houses].index(plan["example"]["house"])
    house, band = houses[index], bands[index]
    mornings = np.flatnonzero(house.origins["test"] % STEPS == 0)
    i = mornings[plan["example"]["day"]]
    guess = band.net.predict(house.inputs["test"][i : i + 1])[0, 1:]
    half, scale = band.half_width("test")[i], house.scale["test"][i]
    real = house.targets["test"][i, 1:]
    return {"foyer": house.name, "prevu_kw": (guess * scale).round(3).tolist(),
            "bas_kw": (np.clip(guess - half, 0, None) * scale).round(3).tolist(),
            "haut_kw": ((guess + half) * scale).round(3).tolist(), "reel_kw": (real * scale).round(3).tolist(),
            "dedans": int((np.abs(real - guess) <= half).sum())}  # fmt: skip


# --- 2. L'usage -------------------------------------------------------------------------------------------------------


def one_day(job: tuple[str, str, str, str, int]) -> dict[str, Any]:
    season, scenario, name, rule, seed = job
    facts = summarize(simulate("C6", scenario, storage={"reserve": rule}, simulation={"seed": seed}))
    return {"saison": season, "reserve": name, "graine": seed} | {k: facts[k] for k in MEASURES}


def usefulness(plan: dict[str, Any], frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Moyennes, et écarts appariés à « sans réserve » ; toutes les comparaisons sont corrigées ensemble."""
    base, *others = plan["reserves"]
    tests = {}
    for season in plan["scenarios"]:
        wide = frame[frame["saison"] == season].pivot(index="graine", columns="reserve")
        for name in others:
            for key in MEASURES:
                tests[season, name, key] = compare(wide[key][name], wide[key][base])
    tests = correct_family(tests)
    lines = []
    for season in plan["scenarios"]:
        part = frame[frame["saison"] == season]
        for name in plan["reserves"]:
            line: dict[str, Any] = {"saison": season, "nom": name}
            for key in MEASURES:
                line[key] = round(float(part.loc[part["reserve"] == name, key].mean()), 2)
                if name != base:
                    c = tests[season, name, key]
                    line[f"{key}_ecart"] = {"moyenne": round(c.mean, 2), "bas": round(c.low, 2), "haut": round(c.high, 2), "verdict": c.verdict()}  # fmt: skip
            lines.append(line)
    return lines


# --- 3. Phrases et point d'entrée ---------------------------------------------------------------------------------------


def n(value: float, digits: int = 0) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def sentences(facts: dict[str, Any]) -> dict[str, str]:
    lines = facts["couverture"]["lignes"]
    fixed = next(x for x in lines if x["nom"] == "Réglage fixe" and x["promis_pct"] == 100 * LEVEL)
    daily = next(x for x in lines if x["nom"] == "Réglage refait chaque jour")
    kept = fixed["intervalle"][0] <= fixed["promis_pct"] <= fixed["intervalle"][1]
    ours = [x for x in facts["reserve"] if x["nom"].endswith("fourchette")]
    base = {x["saison"]: x for x in facts["reserve"] if x["nom"] == "Sans réserve"}
    lower = [x for x in ours if x["pointe_soir_kw_ecart"]["verdict"] == "gagne"]
    same = [x["saison"].lower() for x in ours if x not in lower]
    peaks = " ; ".join(f"{x['saison'].lower()} : {n(base[x['saison']]['pointe_soir_kw'], 1)} → {n(x['pointe_soir_kw'], 1)} kW" for x in lower)  # fmt: skip
    peaks = f"La pointe du soir baisse ({peaks})." if lower else "Aucune baisse établie de la pointe du soir."
    if same and lower:
        peaks += f" Pas de différence établie : {', '.join(same)}."
    dearer = [x["saison"].lower() for x in ours if x["cout_total_dh_j_ecart"]["verdict"] == "perd"]
    cost = f"La journée coûte plus cher ({', '.join(dearer)})." if dearer else "Le coût de la journée n'augmente dans aucune saison."  # fmt: skip
    poor = [x["saison"].lower() for x in ours if x["effort_modeste_pct_ecart"]["verdict"] == "perd"]
    side = f" Contrepartie : moins d'énergie à vendre le soir, et l'effort des foyers modestes monte un peu ({', '.join(poor)})." if poor else ""  # fmt: skip
    return {
        "promesse": f"La fourchette promet de contenir la vraie valeur {n(fixed['promis_pct'])} fois sur 100. "
                    + (f"C'est tenu : {n(fixed['reel_pct'])} fois sur 100." if kept else
                       f"En vrai, c'est {n(fixed['reel_pct'])} fois : les habitudes changent d'une semaine à l'autre. "
                       f"En refaisant le réglage chaque jour, on obtient {n(daily['reel_pct'])}."),
        "pire": f"Dans le foyer le moins régulier, elle ne tient que {n(fixed['pire_foyer_pct'])} fois sur 100.",
        "usage": f"Chaque maison garde de quoi passer ses heures chères, même si la soirée consomme plus que prévu. {peaks} {cost}{side}",
    }  # fmt: skip


def publish(facts: dict[str, Any]) -> None:
    facts["phrases"] = sentences(facts)
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "incertitude.json").write_text(
        json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8"
    )


def main() -> None:
    """`--textes` : refait seulement les phrases, à partir des mesures déjà publiées."""
    if "--textes" in sys.argv:
        return publish(json.loads((FOLDER / "incertitude.json").read_text(encoding="utf-8")))
    plan, start = read_plan(), time.perf_counter()
    jobs = [(season, scenario, name, rule, seed) for season, scenario in plan["scenarios"].items()
            for name, rule in plan["reserves"].items() for seed in range(1, plan["seeds"] + 1)]  # fmt: skip
    with ProcessPoolExecutor(plan["workers"]) as pool:
        frame = pd.DataFrame(pool.map(one_day, jobs, chunksize=4))
    facts = {"tirages": plan["seeds"], "couverture": coverage(plan), "reserve": usefulness(plan, frame)}
    publish(facts)
    for text in facts["phrases"].values():
        print(text)
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
