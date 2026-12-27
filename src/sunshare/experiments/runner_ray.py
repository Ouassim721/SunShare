"""Lanceur d'expériences : la même campagne en séquentiel ou en parallèle avec Ray (F16).

[Cours systèmes distribués — Ray Tasks] Reprend exactement le modèle de `cours/test_ray.py` :
une fonction décorée `@ray.remote`, des appels `.remote()` qui rendent des promesses (futures), puis
`ray.get` pour rassembler les résultats. `cours/test_seq.py` est la version séquentielle.

    python -m sunshare.experiments.runner_ray       # benchmark séquentiel contre Ray
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median, quantiles
from typing import Any

import yaml

from sunshare.core.cluster import start_ray
from sunshare.core.config import CONFIG_DIR, DATA_DIR, MODELS_DIR, QUICK, RESULTS_DIR, ROOT, deep_merge
from sunshare.core.engine import simulate
from sunshare.metrics.summary import summarize

WORKERS = 4  # au-delà, le portable du projet n'avance pas plus vite et manque de mémoire (mesuré)

BATCH = 100  # simulations enregistrées ensemble : au pire, une coupure en fait perdre autant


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


def run_parallel(jobs: list[Job], workers: int = WORKERS) -> list[dict]:
    """Les mêmes simulations, réparties sur plusieurs processus par Ray (comme test_ray.py)."""
    import ray

    start_ray(workers)
    task = ray.remote(num_cpus=1)(run_job)
    futures = [task.remote(job) for job in jobs]  # ne bloque pas : Ray rend des promesses
    return ray.get(futures)  # attend et rassemble, dans l'ordre


def identity(job: Job) -> str:
    """Ce qui détermine le résultat d'une simulation, sans le nom de l'expérience qui la demande."""
    what = [job.configuration, job.scenario, job.neighborhood, job.seed, job.overrides]
    return json.dumps(what, sort_keys=True)


def fingerprint() -> str:
    """Empreinte de tout ce qui influence une simulation : moteur, réglages, modèles et données."""
    digest = hashlib.sha256()
    package = ROOT / "src" / "sunshare"
    files = [
        p for p in package.rglob("*.py") if p.relative_to(package).parts[0] not in ("api", "experiments")
    ]
    files += [
        Path(__file__),
        *(p for d in (CONFIG_DIR, MODELS_DIR, DATA_DIR / "processed") for p in d.rglob("*.*")),
    ]
    for path in sorted(set(files)):
        digest.update(str(path.relative_to(ROOT)).encode("utf-8") + path.read_bytes())
    return digest.hexdigest()[:16]


def run_resumable(jobs: list[Job], runner: Callable[[list[Job]], list[dict]] | None = None) -> list[dict]:
    """Comme `run_parallel`, mais chaque journée est simulée une seule fois et rangée dès qu'elle est finie.

    Après une coupure, relancer la même commande reprend où l'on s'est arrêté. Le fichier de reprise porte
    l'empreinte du moteur et des réglages : si l'un d'eux change, tout est recalculé.
    """
    journal = RESULTS_DIR / "raw" / "reprise" / f"{fingerprint()}.jsonl"
    journal.parent.mkdir(parents=True, exist_ok=True)
    done: dict[str, dict] = {}
    if journal.exists():
        for line in filter(None, journal.read_text(encoding="utf-8").splitlines()):
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:  # dernière ligne coupée par l'arrêt : elle sera recalculée
                continue
            done[entry["cle"]] = entry["ligne"]
        with journal.open("a", encoding="utf-8") as file:
            file.write("\n")  # sépare la suite d'une éventuelle ligne coupée
    wanted = {identity(job): job for job in jobs}
    todo = [(key, job) for key, job in wanted.items() if key not in done]
    if len(todo) < len(wanted):
        print(f"Reprise : {len(wanted) - len(todo)} simulations déjà faites, reste {len(todo)}", flush=True)
    for start in range(0, len(todo), BATCH):
        batch = todo[start : start + BATCH]
        rows = (runner or run_parallel)([job for _, job in batch])
        with journal.open("a", encoding="utf-8") as file:
            for (key, _), row in zip(batch, rows, strict=True):
                line = json.dumps({"cle": key, "ligne": row}, default=lambda x: x.item())
                file.write(line + "\n")
                done[key] = json.loads(line)["ligne"]  # même valeur, que la campagne ait été coupée ou non
        print(f"  {start + len(batch)} / {len(todo)}", flush=True)
    return [done[identity(job)] for job in jobs]


def benchmark(copies: int = 10, repeats: int | None = None, workers: tuple[int, ...] = (2, 4, 8)) -> dict:
    """Compare les deux versions sur le même travail ; vérifie que les résultats sont identiques.

    La vitesse d'un portable varie d'une minute à l'autre (chaleur, autres programmes). Chaque mesure
    Ray est donc divisée par la mesure séquentielle faite JUSTE AVANT. On répète, puis on publie la
    médiane de ces rapports et l'intervalle qui contient la moitié d'entre eux (quartiles).
    Les deux versions sont « chauffées » avant le chronomètre : modules et données déjà chargés.
    """
    import ray

    repeats = repeats or read_repeats()
    jobs = [
        Job("benchmark", "journee_ete_ensoleillee", c, seed, c)
        for seed in range(1, copies + 1)
        for c in ("C1", "C3", "C4", "C5", "C6")
    ]
    run_sequential(jobs)  # chauffe
    sequential_s: list[float] = []
    rows: list[dict[str, Any]] = []
    for count in workers:
        start = time.perf_counter()
        start_ray(count)
        ready = time.perf_counter()
        ray.get([ray.remote(num_cpus=1)(_warm).remote() for _ in range(count)])
        warm = time.perf_counter()
        run_parallel(jobs, count)  # chauffe
        parallel_s, pairs, same = [], [], True
        for _ in range(repeats):
            one, expected = _timed(run_sequential, jobs)
            many, obtained = _timed(run_parallel, jobs, count)
            sequential_s.append(one)
            parallel_s.append(many)
            pairs.append(one / many)
            same &= all(
                a["cout_total_dh_j"] == b["cout_total_dh_j"] for a, b in zip(expected, obtained, strict=True)
            )
        low, middle, high = quantiles(pairs, n=4, method="inclusive")
        rows.append(
            {
                "processus": count,
                "demarrage_s": warm - start,
                "dont_ray_init_s": ready - start,
                "calcul_s": median(parallel_s),
                "acceleration": middle,
                "acceleration_q1": low,
                "acceleration_q3": high,
                "mesures": [round(pair, 2) for pair in pairs],
                "resultats_identiques": same,
            }
        )
        ray.shutdown()
    return {
        "simulations": len(jobs),
        "repetitions": repeats,
        "processeurs_logiques": os.cpu_count(),
        "sequentiel_s": median(sequential_s),
        "ray": rows,
    }


def read_repeats() -> int:
    """Nombre de répétitions du benchmark (configs/experiments/campagne.yaml)."""
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "campagne.yaml").read_text(encoding="utf-8"))
    return plan["benchmark_repeats"]


def _timed(function: Callable[..., list[dict]], *arguments: Any) -> tuple[float, list[dict]]:
    start = time.perf_counter()
    result = function(*arguments)
    return time.perf_counter() - start, result


def _warm() -> bool:
    """Force chaque processus à charger les modules avant de chronométrer."""
    run_job(Job("chauffe", "journee_ete_ensoleillee", "C6", 0, "C6"))
    return True


def main() -> None:
    facts = benchmark(copies=1, repeats=2, workers=(2,)) if QUICK else benchmark()
    folder = RESULTS_DIR / "ray"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "benchmark.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")
    print(
        f"{facts['simulations']} simulations en séquentiel : {facts['sequentiel_s']:.1f} s "
        f"(médiane, {facts['repetitions']} répétitions)"
    )
    for row in facts["ray"]:
        print(
            f"Ray, {row['processus']} processus : {row['calcul_s']:.1f} s (x {row['acceleration']:.1f}, "
            f"de {row['acceleration_q1']:.1f} à {row['acceleration_q3']:.1f}), "
            f"démarrage {row['demarrage_s']:.1f} s, résultats identiques : {row['resultats_identiques']}"
        )


if __name__ == "__main__":
    main()
