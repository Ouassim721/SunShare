"""Dimensionnement du quartier avec Ray Tune (F16, SHOULD).

Question pratique : quelle batterie commune acheter, selon le nombre de toits équipés ?
Ray Tune lance un essai par couple (taille de batterie, équipement solaire) ; chaque essai simule
plusieurs journées d'été et d'hiver. Le coût inclut le prix des équipements, étalé sur leur durée de vie.

    python -m sunshare.experiments.sizing_tune
"""

from __future__ import annotations

import json
import os
import time

import numpy as np
import yaml

from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR, load_settings
from sunshare.core.engine import NeighborhoodEngine, simulate
from sunshare.metrics.summary import summarize

FOLDER = RESULTS_DIR / "sizing"
METRICS = (
    "cout_dh_j", "autonomie_pct", "autoconsommation_pct", "gini_effort", "effort_modeste_pct", "pointe_jour_kw",
    "puissance_pv_kwc",
)  # fmt: skip
SCENARIOS = {"ete": "journee_ete_ensoleillee", "hiver": "journee_hiver_nuageuse"}


def overrides_for(capacity_kwh: float, pv_rate: float) -> dict:
    """Traduit un couple (batterie, équipement) en réglages de simulation."""
    base = load_settings("C6")
    households = {}
    for category in ("modeste", "moyen", "aise"):
        probability = base.households[category].pv_probability
        households[category] = {"pv_probability": min(1.0, probability * pv_rate)}
    battery = {"enabled": capacity_kwh > 0}
    if capacity_kwh > 0:
        battery |= {"capacity_kwh": capacity_kwh, "power_kw": 0.4 * capacity_kwh}
    return {"households": households, "community_battery": battery}


def amortisation(model: NeighborhoodEngine, plan: dict) -> float:
    """Prix des panneaux et de la batterie commune, étalé sur leur durée de vie (DH par jour)."""
    cfg = model.settings
    kwh = cfg.community_battery.capacity_kwh if cfg.community_battery.enabled else 0.0
    battery = kwh * cfg.battery.pack_cost_usd_per_kwh * cfg.battery.usd_to_mad / plan["battery_life_years"]
    panels = sum(s.pv_kwp for s in model.specs) * plan["pv_cost_dh_per_kwp"] / plan["pv_life_years"]
    return (battery + panels) / 365


def evaluate(capacity_kwh: float, pv_rate: float, plan: dict) -> dict[str, float]:
    """Moyenne des indicateurs sur les saisons et les graines."""
    results = []
    for season in plan["seasons"]:
        for seed in range(1, plan["seeds"] + 1):
            overrides = overrides_for(capacity_kwh, pv_rate) | {"simulation": {"seed": seed}}
            model = simulate("C6", SCENARIOS[season], **overrides)
            row = summarize(model)
            # Coût complet : énergie achetée + équipements + usure des batteries des maisons (celle de la
            # batterie commune est déjà comptée dans son amortissement).
            homes = sum(b.battery.wear_dh for b in model.buildings if b.battery) / model.recorder.days
            row["cout_dh_j"] = row["cout_reseau_dh_j"] + amortisation(model, plan) + homes
            row["puissance_pv_kwc"] = sum(s.pv_kwp for s in model.specs)
            results.append(row)
    return {name: float(np.mean([r[name] for r in results])) for name in METRICS}


def main() -> None:
    os.environ.setdefault("RAY_AIR_NEW_OUTPUT", "0")
    from ray import tune

    from sunshare.core.cluster import start_ray
    from sunshare.experiments.runner_ray import WORKERS

    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "dimensionnement.yaml").read_text(encoding="utf-8"))
    if QUICK:
        plan |= {"seeds": 1, "community_battery_kwh": [30, 60], "pv_rate": [1.0]}
    start_ray(WORKERS)

    def trial(config: dict) -> None:
        tune.report(evaluate(config["kwh"], config["pv"], plan))

    start = time.perf_counter()
    tuner = tune.Tuner(
        trial,
        param_space={
            "kwh": tune.grid_search(plan["community_battery_kwh"]),
            "pv": tune.grid_search(plan["pv_rate"]),
        },
        tune_config=tune.TuneConfig(metric="cout_dh_j", mode="min"),
        run_config=tune.RunConfig(
            storage_path=str((RESULTS_DIR / "raw").resolve()), name="sizing", verbose=0
        ),
    )
    grid = tuner.fit()
    if grid.errors:
        raise RuntimeError(f"{len(grid.errors)} essais ont échoué ; premier : {grid.errors[0]}")
    rows = [
        {"kwh": r.config["kwh"], "pv": r.config["pv"], **{k: round(r.metrics[k], 4) for k in METRICS}}
        for r in grid
    ]
    best = grid.get_best_result()
    FOLDER.mkdir(parents=True, exist_ok=True)
    facts = {
        "essais": rows,
        "meilleur_cout": best.config,
        "graines": plan["seeds"],
        "duree_s": round(time.perf_counter() - start, 1),
    }
    (FOLDER / "sizing.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
    print(f"{len(rows)} essais en {facts['duree_s']} s ; coût minimal : {best.config}")


if __name__ == "__main__":
    main()
