"""Robustesse aux hypothèses : la conclusion survit-elle si nos valeurs [HYP] sont fausses ? (A12)

    python -m sunshare.experiments.sensitivity    ->  experiments/results/sensitivity/

Méthode : on tire des « mondes » par hypercube latin (chaque plage est découpée en autant de tranches que
de mondes, et chaque tranche sert une fois), puis chaque concurrent vit les mêmes journées dans chaque monde.

1. Dans quel pourcentage de ces mondes SunShare bat-il chaque concurrent ?
2. Quelles hypothèses font bouger l'écart ? Régression linéaire de l'écart sur les hypothèses : pour chacune,
   l'écart prévu en bas et en haut de sa plage, les autres restant au milieu (diagramme en tornade).

Limite : les tables de batterie (C2I, C6) ont été apprises dans le monde par défaut et ne sont pas
réentraînées. C'est un désavantage pour elles quand le prix des batteries ou les tarifs changent beaucoup.
"""

from __future__ import annotations

import json
import time
from copy import deepcopy
from typing import Any

import numpy as np
import pandas as pd
import yaml
from scipy.stats import qmc

from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR, deep_merge, load_settings
from sunshare.core.seeds import rng_for
from sunshare.experiments.runner_ray import Job, run_resumable
from sunshare.experiments.statistics import mean_interval, rules

FOLDER = RESULTS_DIR / "sensitivity"
QUICK_WORLDS = 40  # assez pour que la régression ait plus de mondes que d'hypothèses


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "sensibilite.yaml").read_text(encoding="utf-8"))
    if QUICK:
        plan |= {"mondes": QUICK_WORLDS, "scenarios": plan["scenarios"][:1]}
    return plan


def draw_worlds(plan: dict[str, Any]) -> pd.DataFrame:
    """Une ligne par monde, une colonne par hypothèse, dans l'unité de sa plage."""
    names = list(plan["hypotheses"])
    sampler = qmc.LatinHypercube(d=len(names), rng=rng_for(0, "sensibilite"))
    low, high = zip(*(plan["hypotheses"][n]["plage"] for n in names), strict=True)
    return pd.DataFrame(qmc.scale(sampler.random(plan["mondes"]), low, high), columns=names)


def settings_of(world: pd.Series, plan: dict[str, Any], base: dict[str, Any]) -> dict[str, Any]:
    """Traduit un monde en réglages de simulation."""
    overrides: dict[str, Any] = {}
    for name, value in world.items():
        rule = plan["hypotheses"][name]
        for path in rule["chemins"]:
            for keys in _expand(path.split("."), base):
                current = _read(base, keys)
                new = {"valeur": value, "facteur": current * value, "ajout": current + value}[rule["mode"]]
                new = min(new, rule.get("max", np.inf))
                overrides = deep_merge(
                    overrides, _nest(keys, round(new) if rule.get("entier") else float(new))
                )
    return overrides


def _expand(keys: list[str], base: dict[str, Any]) -> list[list[str]]:
    """Remplace `*` par chaque clé présente à cet endroit."""
    if "*" not in keys:
        return [keys]
    place = keys.index("*")
    return [[*keys[:place], key, *keys[place + 1 :]] for key in _read(base, keys[:place])]


def _read(tree: dict[str, Any], keys: list[str]) -> Any:
    for key in keys:
        tree = tree[key]
    return tree


def _nest(keys: list[str], value: Any) -> dict[str, Any]:
    for key in reversed(keys):
        value = {key: value}
    return value


def make_jobs(plan: dict[str, Any], worlds: pd.DataFrame) -> list[Job]:
    """Chaque configuration vit chaque monde ; même graine pour toutes dans un monde donné."""
    base = load_settings().model_dump()
    jobs = []
    for number, (_, world) in enumerate(worlds.iterrows()):
        overrides = settings_of(world, plan, base)
        for scenario in plan["scenarios"]:
            for code in (plan["reference"], *plan["concurrents"]):
                seed = plan["first_seed"] + number
                jobs.append(Job("sensibilite", scenario, code, seed, code, deepcopy(overrides)))
    return jobs


def tornado(worlds: pd.DataFrame, gap: np.ndarray, plan: dict[str, Any]) -> dict[str, Any]:
    """Écart prévu aux deux bouts de chaque plage, avec l'intervalle de l'amplitude (bootstrap des mondes)."""
    low, high = (np.array([plan["hypotheses"][n]["plage"][k] for n in worlds]) for k in (0, 1))
    scaled = 2 * (worlds.to_numpy() - low) / (high - low) - 1  # -1 en bas de la plage, +1 en haut
    design = np.column_stack([np.ones(len(scaled)), scaled])

    def fit(rows: np.ndarray) -> np.ndarray:
        return np.linalg.lstsq(design[rows], gap[rows], rcond=None)[0]

    everything = np.arange(len(gap))
    slopes = fit(everything)
    residual = gap - design @ slopes
    rng = rng_for(0, "tornade")
    draws = np.stack(
        [fit(rng.integers(0, len(gap), len(gap))) for _ in range(rules()["reechantillonnages"] // 10)]
    )
    tail = 100 * (1 - rules()["confiance"]) / 2
    bounds = np.percentile(2 * draws, [tail, 100 - tail], axis=0)
    lines = []
    for k, name in enumerate(worlds, start=1):
        at_low, at_high = slopes[0] - slopes[k], slopes[0] + slopes[k]
        sure = not bounds[0, k] <= 0 <= bounds[1, k]
        lines.append({
            "hypothese": name, "nom": plan["hypotheses"][name]["nom"], "plage": plan["hypotheses"][name]["plage"],
            "mode": plan["hypotheses"][name]["mode"], "ecart_bas": round(at_low, 3), "ecart_haut": round(at_high, 3),
            "amplitude": round(2 * slopes[k], 3), "intervalle": [round(float(b), 3) for b in bounds[:, k]],
            "effet_etabli": sure, "fait_basculer": bool(sure and at_low * at_high < 0),
        })  # fmt: skip
    lines.sort(key=lambda line: -abs(line["amplitude"]))
    explained = 1 - residual.var() / gap.var() if gap.var() > 0 else 0.0
    return {
        "ecart_au_milieu": round(float(slopes[0]), 3),
        "part_expliquee": round(float(explained), 3),
        "lignes": lines,
    }


def analyse(runs: pd.DataFrame, worlds: pd.DataFrame, plan: dict[str, Any]) -> dict[str, Any]:
    """Part de mondes gagnés et tornade, pour chaque scénario, concurrent et indicateur."""
    duels = []
    for scenario in plan["scenarios"]:
        for key in plan["indicateurs"]:
            wide = runs[runs.scenario == scenario].pivot(index="graine", columns="variante", values=key)
            for rival in plan["concurrents"]:
                gap = (wide[plan["reference"]] - wide[rival]).to_numpy(float)
                won = gap < 0  # les trois indicateurs sont meilleurs quand ils sont petits
                (low, high), (won_low, won_high) = mean_interval(gap), mean_interval(100 * won)
                duels.append({
                    "scenario": scenario, "indicateur": key, "contre": rival, "mondes": len(gap),
                    "gagnes_pct": round(100 * float(won.mean()), 1),
                    "gagnes_intervalle": [round(float(won_low), 1), round(float(won_high), 1)],
                    "ecart_moyen": round(float(gap.mean()), 3),
                    "ecart_intervalle": [round(float(low), 3), round(float(high), 3)],
                    "tornade": tornado(worlds, gap, plan),
                })  # fmt: skip
    return {"mondes": len(worlds), "reference": plan["reference"], "duels": duels}


def main() -> None:
    plan = read_plan()
    worlds = draw_worlds(plan)
    jobs = make_jobs(plan, worlds)
    start = time.perf_counter()
    print(f"{len(worlds)} mondes, {len(jobs)} simulations avec Ray...", flush=True)
    columns = ["scenario", "variante", "graine", *plan["indicateurs"]]
    runs = pd.DataFrame([{c: row[c] for c in columns} for row in run_resumable(jobs)])
    FOLDER.mkdir(parents=True, exist_ok=True)
    worlds.round(5).to_csv(FOLDER / "mondes.csv", index_label="monde")
    runs.round(4).to_csv(FOLDER / "runs.csv", index=False)
    facts = analyse(runs, worlds, plan)
    (FOLDER / "sensibilite.json").write_text(
        json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    for duel in facts["duels"]:
        if duel["indicateur"] == "cout_total_dh_j":
            print(
                f"{duel['scenario']} : moins cher que {duel['contre']} dans {duel['gagnes_pct']} % des mondes"
            )
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
