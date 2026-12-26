"""Ablation : quelle brique apporte quoi ? Valeur de Shapley exacte de cinq briques (A9).

    python -m sunshare.experiments.ablation    ->  experiments/results/ablation/

Résout un besoin de preuve : « SunShare gagne » ne dit pas GRÂCE À QUOI. Retirer une brique à la fois ne
suffit pas : deux briques peuvent se remplacer l'une l'autre, ou n'avoir d'effet qu'ensemble.
[Théorie des jeux coopératifs — valeur de Shapley] On simule les 2^5 = 32 équipes de briques. La part de
chacune est ce qu'elle ajoute en moyenne, sur tous les ordres d'arrivée possibles. Les parts se somment
exactement à l'écart entre « aucune brique » (C2) et « toutes » (C6).

Le calcul se fait tirage par tirage : chaque part a donc son intervalle de confiance (statistics.py).
"""

from __future__ import annotations

import json
import time
from itertools import combinations
from math import factorial
from typing import Any

import numpy as np
import pandas as pd
import yaml

from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR, deep_merge
from sunshare.experiments.runner_ray import Job, run_resumable
from sunshare.experiments.statistics import compare, correct_family

FOLDER = RESULTS_DIR / "ablation"
NONE = "aucune"


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "ablation.yaml").read_text(encoding="utf-8"))
    if QUICK:
        plan |= {"seeds": 2, "scenarios": plan["scenarios"][:1]}
    return plan


def teams(bricks: list[str]) -> list[frozenset[str]]:
    """Toutes les équipes possibles, de la vide à la complète."""
    return [frozenset(c) for size in range(len(bricks) + 1) for c in combinations(bricks, size)]


def team_name(team: frozenset[str], bricks: list[str]) -> str:
    return "+".join(b for b in bricks if b in team) or NONE


def make_jobs(plan: dict[str, Any]) -> list[Job]:
    """Une équipe = SunShare complet, dont on éteint les briques absentes."""
    bricks = list(plan["briques"])
    jobs = []
    for scenario in plan["scenarios"]:
        for team in teams(bricks):
            overrides: dict[str, Any] = {}
            for brick in bricks:
                if brick not in team:
                    overrides = deep_merge(overrides, plan["briques"][brick]["eteinte"])
            for seed in range(1, plan["seeds"] + 1):
                name = team_name(team, bricks)
                jobs.append(Job("ablation", scenario, name, seed, plan["configuration"], overrides))
    return jobs


def shapley(value: dict[frozenset[str], np.ndarray], bricks: list[str]) -> dict[str, np.ndarray]:
    """Valeur de Shapley : contribution moyenne sur tous les ordres d'arrivée.

    Une équipe S de s briques précède la brique i dans s! (n - s - 1)! ordres sur n!.
    """
    n = len(bricks)
    parts = {}
    for brick in bricks:
        others = [b for b in bricks if b != brick]
        parts[brick] = sum(
            factorial(len(team)) * factorial(n - len(team) - 1) / factorial(n) * (value[team | {brick}] - value[team])
            for team in teams(others)
        )  # fmt: skip
    return parts


def analyse(runs: pd.DataFrame, plan: dict[str, Any]) -> dict[str, Any]:
    """Part de chaque brique, par scénario et par indicateur ; les tests sont corrigés ensemble (Holm)."""
    bricks, results, tests = list(plan["briques"]), [], {}
    for scenario in plan["scenarios"]:
        for key, facts in plan["indicateurs"].items():
            wide = runs[runs.scenario == scenario].pivot(index="graine", columns="variante", values=key)
            value = {team: wide[team_name(team, bricks)].to_numpy(float) for team in teams(bricks)}
            parts = shapley(value, bricks)
            everyone = frozenset(bricks)
            for brick, part in parts.items():
                zero = pd.Series(0.0, index=wide.index)
                tests[scenario, key, brick] = compare(pd.Series(part, index=wide.index), zero)
            results.append({
                "scenario": scenario, "indicateur": key, "nom": facts["nom"], "unite": facts["unite"], "digits": facts["digits"],
                "sans": round(float(value[frozenset()].mean()), 4), "avec": round(float(value[everyone].mean()), 4),
                # ce que l'on perd à retirer une seule brique du système complet, pour comparaison
                "retrait": {b: round(float((value[everyone - {b}] - value[everyone]).mean()), 4) for b in bricks},
            })  # fmt: skip
    corrected = correct_family({"|".join(k): c for k, c in tests.items()})
    for line in results:
        line["parts"] = []
        for brick in bricks:
            c = corrected["|".join((line["scenario"], line["indicateur"], brick))]
            verdict = {"gagne": "utile", "perd": "nuisible", "égalité": "sans effet établi"}[c.verdict()]
            line["parts"].append({
                "brique": brick, "nom": plan["briques"][brick]["nom"], "part": round(c.mean, 4),
                "intervalle": [round(c.low, 4), round(c.high, 4)], "p_holm": round(c.p_holm, 6), "verdict": verdict,
            })  # fmt: skip
    return {"tirages": plan["seeds"], "lignes": results}


def main() -> None:
    plan = read_plan()
    jobs = make_jobs(plan)
    start = time.perf_counter()
    print(f"{len(jobs)} simulations avec Ray...", flush=True)
    columns = ["scenario", "variante", "graine", *plan["indicateurs"]]
    runs = pd.DataFrame([{c: row[c] for c in columns} for row in run_resumable(jobs)])
    # Des équipes différentes partagent parfois une journée déjà simulée : le nom vient de la demande.
    runs["variante"] = [job.variant for job in jobs]
    FOLDER.mkdir(parents=True, exist_ok=True)
    runs.round(4).to_csv(FOLDER / "runs.csv", index=False)
    facts = analyse(runs, plan)
    (FOLDER / "ablation.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
    for line in facts["lignes"]:
        shown = ", ".join(f"{p['brique']} {p['part']:+.2f} ({p['verdict']})" for p in line["parts"])
        print(f"{line['scenario'][:13]} {line['nom']} : {line['sans']:.1f} -> {line['avec']:.1f} | {shown}")
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
