"""Lanceur d'expériences : la même campagne en séquentiel ou en parallèle avec Ray (F16).

[Cours systèmes distribués — Ray Tasks] Reprend exactement le modèle de `cours/test_ray.py` :
une fonction décorée `@ray.remote`, des appels `.remote()` qui rendent des promesses (futures), puis
`ray.get` pour rassembler les résultats. `cours/test_seq.py` est la version séquentielle.

    python -m sunshare.experiments.runner_ray       # benchmark séquentiel contre Ray
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

from sunshare.core.config import RESULTS_DIR, deep_merge
from sunshare.core.engine import simulate
from sunshare.metrics.summary import summarize

WORKERS = 8  # on laisse des cœurs libres : la machine reste utilisable pendant la campagne


@dataclass
class Job:
    """Une simulation à faire : quoi, où, avec quelle graine."""

    experiment: str
    scenario: str
    variant: str
    seed: int
    configuration: str
    overrides: dict[str, Any] = field(default_factory=dict)
    neighborhood: str = "petit"
    label: str = ""  # nom affiché du scénario (avec la saison si besoin)


def run_job(job: Job) -> dict[str, Any]:
    """Simule et renvoie une ligne de résultats, avec la courbe moyenne du transformateur."""
    overrides = deep_merge(job.overrides, {"simulation": {"seed": job.seed}})
    model = simulate(job.configuration, job.scenario, job.neighborhood, **overrides)
    row = {
        "experience": job.experiment,
        "scenario": job.scenario,
        "variante": job.variant,
        "graine": job.seed,
    }
    day = model.clock.steps_per_day
    curve = model.recorder.transformer_kw[: model.total_steps // day * day].reshape(-1, day).mean(axis=0)
    detection = [s - first_cheat_step(model) for s in model.trust.first_exclusion.values()]
    return row | summarize(model) | {
        "detection_pas": max(detection) if detection else float("nan"),
        "tricheurs_exclus": len(set(model.trust.first_exclusion) & set(model.cheaters)),
        "innocents_exclus": len(set(model.trust.first_exclusion) - set(model.cheaters)),
        "courbe_kw": [round(float(x), 3) for x in curve],
    }  # fmt: skip


def first_cheat_step(model) -> int:
    """Premier pas où un tricheur a pu tricher."""
    return model.clock.slot_of_hour(model.settings.cheaters.start_hour)


def run_sequential(jobs: list[Job]) -> list[dict]:
    """Une simulation après l'autre (comme test_seq.py)."""
    return [run_job(job) for job in jobs]


def start_ray(workers: int = WORKERS) -> None:
    import ray

    if not ray.is_initialized():
        ray.init(num_cpus=workers, include_dashboard=False, log_to_driver=False, logging_level="ERROR")


def run_parallel(jobs: list[Job], workers: int = WORKERS) -> list[dict]:
    """Les mêmes simulations, réparties sur plusieurs processus par Ray (comme test_ray.py)."""
    import ray

    start_ray(workers)
    task = ray.remote(num_cpus=1)(run_job)
    futures = [task.remote(job) for job in jobs]  # ne bloque pas : Ray rend des promesses
    return ray.get(futures)  # attend et rassemble, dans l'ordre


def benchmark(copies: int = 10) -> dict:
    """Compare les deux versions sur le même travail ; vérifie que les résultats sont identiques."""
    import ray

    jobs = [
        Job("benchmark", "journee_ete_ensoleillee", c, seed, c)
        for seed in range(1, copies + 1)
        for c in ("C1", "C3", "C4", "C5", "C6")
    ]
    start = time.perf_counter()
    sequential = run_sequential(jobs)
    facts: dict[str, Any] = {"simulations": len(jobs), "sequentiel_s": time.perf_counter() - start, "ray": []}
    for workers in (2, 4, 8):
        start = time.perf_counter()
        start_ray(workers)
        ready = time.perf_counter()
        ray.get([ray.remote(num_cpus=1)(_warm).remote() for _ in range(workers)])  # chargement des modules
        warm = time.perf_counter()
        parallel = run_parallel(jobs, workers)
        done = time.perf_counter()
        same = all(
            a["cout_total_dh_j"] == b["cout_total_dh_j"] for a, b in zip(sequential, parallel, strict=True)
        )
        facts["ray"].append(
            {
                "processus": workers,
                "demarrage_s": warm - start,
                "dont_ray_init_s": ready - start,
                "calcul_s": done - warm,
                "acceleration": facts["sequentiel_s"] / (done - warm),
                "resultats_identiques": same,
            }
        )
        ray.shutdown()
    folder = RESULTS_DIR / "ray"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "benchmark.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")
    return facts


def _warm() -> bool:
    """Force chaque processus à charger les modules avant de chronométrer."""
    run_job(Job("chauffe", "journee_ete_ensoleillee", "C6", 0, "C6"))
    return True


def main() -> None:
    facts = benchmark()
    print(f"{facts['simulations']} simulations en séquentiel : {facts['sequentiel_s']:.1f} s")
    for row in facts["ray"]:
        print(
            f"Ray, {row['processus']} processus : {row['calcul_s']:.1f} s (x {row['acceleration']:.1f}), "
            f"démarrage {row['demarrage_s']:.1f} s, résultats identiques : {row['resultats_identiques']}"
        )


if __name__ == "__main__":
    main()
