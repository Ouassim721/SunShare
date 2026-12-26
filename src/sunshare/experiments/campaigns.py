"""Campagnes : configurations x scénarios x graines (§9.2). Régénère tous les tableaux de résultats.

    python -m sunshare.experiments.campaigns [--quick]

Sorties (experiments/results/campaign/) :
- runs.csv     : une ligne par simulation, tous les indicateurs ;
- summary.csv  : moyenne, écart-type et intervalle de confiance à 95 % (_bas, _haut) par variante ;
- courbes.json : journée moyenne du transformateur (« le canard ») ;
- chaine.json  : la chaîne des problèmes P1 à P10, avant et après chaque solution (lue par l'interface).
Aucun chiffre des rapports n'est saisi à la main : tout vient de ces fichiers.
"""

from __future__ import annotations

import argparse
import json
import time

import numpy as np
import pandas as pd
import yaml

from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR, deep_merge
from sunshare.experiments.runner_ray import Job, run_resumable
from sunshare.experiments.statistics import mean_interval

FOLDER = RESULTS_DIR / "campaign"
KEYS = ["experience", "scenario", "variante"]


def read_plan(quick: bool = False) -> list[Job]:
    """Déplie configs/experiments/campagne.yaml en une liste de simulations."""
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "campagne.yaml").read_text(encoding="utf-8"))
    jobs = []
    for name, spec in plan["experiments"].items():
        seeds = 2 if quick else spec.get("seeds", plan["seeds"])
        for scenario in spec["scenarios"]:
            for season in spec.get("seasons", [None]):
                for variant, settings in spec["variants"].items():
                    overrides = {k: v for k, v in settings.items() if k != "configuration"}
                    if "days" in spec:
                        days = min(spec["days"], 2) if quick else spec["days"]
                        overrides = deep_merge(overrides, {"simulation": {"days": days}})
                    label = scenario
                    if season:
                        overrides = deep_merge(overrides, {"weather": {"season": season}})
                        label = f"{scenario} ({season})"
                    first = spec.get("first_seed", 1)  # graines à part pour RÉGLER, jamais pour comparer
                    for seed in range(first, first + seeds):
                        job = Job(name, scenario, variant, seed, settings["configuration"], overrides)
                        job.label = label
                        jobs.append(job)
    # Les simulations de plusieurs jours d'abord : Ray répartit mieux le travail quand les petites finissent.
    return sorted(jobs, key=lambda job: job.experiment != "batteries")


def run_once_each(jobs: list[Job]) -> list[dict]:
    """Les expériences partagent des journées (C6 en été, par exemple) : simulées une fois, nommées plusieurs."""
    labels = (
        {"experience": j.experiment, "scenario": j.label or j.scenario, "variante": j.variant} for j in jobs
    )
    return [row | label for row, label in zip(run_resumable(jobs), labels, strict=True)]


def aggregate(rows: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Moyenne et écart-type de chaque indicateur ; courbes journalières moyennes."""
    curves: dict[str, dict[str, list[float]]] = {}
    frame = pd.DataFrame(rows)
    for (experience, scenario, variant), group in frame.groupby(KEYS, sort=False):
        mean = np.mean(np.stack(group["courbe_kw"].to_list()), axis=0)
        curves.setdefault(f"{experience}/{scenario}", {})[variant] = [round(float(x), 2) for x in mean]
    frame = frame.drop(columns="courbe_kw")
    numeric = [c for c in frame.columns if c not in (*KEYS, "graine")]
    grouped = frame.groupby(KEYS, sort=False)[numeric]
    summary = grouped.mean().join(grouped.std(ddof=1).add_suffix("_std"))
    bounds = {name: mean_interval(group.to_numpy(float)) for name, group in grouped}
    for k, suffix in enumerate(("_bas", "_haut")):
        table = pd.DataFrame.from_dict(
            {name: b[k] for name, b in bounds.items()}, orient="index", columns=numeric
        )
        table.index = pd.MultiIndex.from_tuples(table.index, names=KEYS)
        summary = summary.join(table.add_suffix(suffix))
    summary.insert(0, "graines", frame.groupby(KEYS, sort=False).size())
    return frame, summary.reset_index(), curves


def chain_from(summary: pd.DataFrame) -> list[dict]:
    """Avant et après de chaque problème, lus dans la campagne (moyenne ± écart-type)."""
    from sunshare.api.results import CHAIN

    sources = {  # problème -> (expérience, scénario, variante sans la solution, variante avec)
        "P1": ("configurations", "journee_ete_ensoleillee", "C1", "C6"),
        "P2": ("configurations", "journee_ete_ensoleillee", "C1", "C6"),
        "P3": ("effet_rebond", "effet_rebond_22h", "C4", "C6"),
        "P4": ("solidarite", "quartier_inegal", "Sans solidarité", "Les trois (C6)"),
        "P5": ("previsions", "donnees_privees", "Centralisé (C3)", "Fédérée"),
        "P6": ("triche", "tricheurs", "Sans réputation", "Avec réputation"),
        "P7": ("batteries", "usure_batteries (ete)", "B0 immédiate", "B3 Q-Learning"),
        "P8": ("blackout", "blackout_soir", "C3, serveur en panne", "C6, serveur en panne"),
        "P9": ("marches", "journee_ete_ensoleillee", "Contract Net bilatéral", "Enchère double"),
        "P10": ("humains", "adhesion_humaine", "Humains 0 %", "Agents"),
    }
    table = summary.set_index(KEYS)
    rows = []
    for problem in CHAIN:
        experience, scenario, before, after = sources[problem.code]
        off, on = table.loc[(experience, scenario, before)], table.loc[(experience, scenario, after)]
        row = {
            k: getattr(problem, k)
            for k in ("code", "problem", "solution", "creates", "key", "indicator", "unit")
        }
        rows.append(
            row
            | {
                "before": round(float(off[problem.key]), 3), "before_std": round(float(off[problem.key + "_std"]), 3),
                "after": round(float(on[problem.key]), 3), "after_std": round(float(on[problem.key + "_std"]), 3),
                "before_name": before, "after_name": after, "seeds": int(off["graines"]),
            }
        )  # fmt: skip
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Campagne d'expériences SunShare")
    parser.add_argument("--quick", action="store_true", help="2 graines seulement (vérification)")
    args = parser.parse_args()
    jobs = read_plan(args.quick or QUICK)
    start = time.perf_counter()
    print(f"{len(jobs)} simulations avec Ray...", flush=True)
    rows = run_once_each(jobs)
    frame, summary, curves = aggregate(rows)
    FOLDER.mkdir(parents=True, exist_ok=True)
    frame.round(4).to_csv(FOLDER / "runs.csv", index=False)
    summary.round(4).to_csv(FOLDER / "summary.csv", index=False)
    (FOLDER / "courbes.json").write_text(json.dumps(curves, ensure_ascii=False), encoding="utf-8")
    chain = json.dumps(chain_from(summary), ensure_ascii=False, indent=1)
    (FOLDER / "chaine.json").write_text(chain, encoding="utf-8")
    print(f"Terminé en {time.perf_counter() - start:.0f} s : {FOLDER}")


if __name__ == "__main__":
    main()
