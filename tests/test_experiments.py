"""Campagnes et rapports : plan d'expériences, agrégation, chaîne des problèmes (§9.2)."""

from __future__ import annotations

import pytest

from sunshare.core.config import available
from sunshare.experiments.campaigns import aggregate, chain_from, read_plan
from sunshare.experiments.runner_ray import Job, benchmark, run_job, run_parallel, run_sequential


def test_plan_covers_every_objective():
    """La campagne teste chaque configuration et utilise assez de graines."""
    jobs = read_plan()
    assert {j.configuration for j in jobs} == set(available("configurations"))
    assert min(len({j.seed for j in jobs if j.experiment == e}) for e in {j.experiment for j in jobs}) >= 5


def test_same_seed_gives_same_result():
    """Reproductibilité : même graine = même météo, mêmes habitudes, mêmes décisions."""
    job = Job("essai", "journee_ete_ensoleillee", "C6", 3, "C6")
    first, second = run_job(job), run_job(job)
    assert first["cout_total_dh_j"] == second["cout_total_dh_j"]
    assert first["courbe_kw"] == second["courbe_kw"]


def test_a_finished_simulation_leaves_the_memory():
    """Mesa retenait chaque quartier simulé : une campagne remplissait la mémoire du PC."""
    import gc
    import weakref

    from sunshare.core.engine import simulate

    ghost = weakref.ref(simulate("C6", "journee_ete_ensoleillee"))
    gc.collect()
    assert ghost() is None


def test_summary_and_chain():
    """Moyenne, écart-type et lignes « avant / après » sont bien tirés des simulations."""
    jobs = [j for j in read_plan(quick=True) if j.experiment != "batteries"]
    rows = []
    for job in {(j.experiment, j.label, j.variant, j.seed): j for j in jobs}.values():
        rows.append(
            {"experience": job.experiment, "scenario": job.label, "variante": job.variant, "graine": job.seed}
        )
    assert len(rows) == len(jobs)  # aucune variante en double
    sample = run_sequential(jobs[:1] + jobs[1:2])
    _, summary, curves = aggregate(sample)
    assert summary.loc[0, "graines"] == 2 and len(next(iter(curves.values()))["C0"]) == 96
    with pytest.raises(KeyError):
        chain_from(summary)  # campagne incomplète : on refuse d'inventer les chiffres manquants


@pytest.mark.slow
def test_ray_gives_the_same_results():
    """Paralléliser ne change aucun chiffre."""
    import ray

    jobs = [Job("essai", "journee_ete_ensoleillee", c, 1, c) for c in ("C1", "C5")]
    parallel = run_parallel(jobs, workers=2)
    ray.shutdown()
    assert [r["cout_total_dh_j"] for r in parallel] == [r["cout_total_dh_j"] for r in run_sequential(jobs)]


def test_sizing_trial_counts_the_equipment():
    """Un essai de dimensionnement tourne vraiment ; plus de toits équipés = plus de soleil installé."""
    from sunshare.experiments.sizing_tune import evaluate

    plan = {
        "seasons": ["ete"],
        "seeds": 1,
        "battery_life_years": 15,
        "pv_life_years": 25,
        "pv_cost_dh_per_kwp": 10000,
    }
    few, many = evaluate(0, 0.5, plan), evaluate(60, 1.5, plan)
    assert many["puissance_pv_kwc"] > few["puissance_pv_kwc"]
    assert many["autonomie_pct"] > few["autonomie_pct"]


def test_ray_start_is_retried_once(monkeypatch):
    """Ray trop lent au premier essai : le second suffit. Une autre erreur n'est jamais masquée."""
    import ray

    from sunshare.core.cluster import start_ray

    calls = []

    def slow_then_ready(**_):
        calls.append(1)
        if len(calls) == 1:
            raise Exception("The current node timed out during startup.")

    monkeypatch.setattr(ray, "is_initialized", lambda: len(calls) >= 2)
    monkeypatch.setattr(ray, "shutdown", lambda: None)
    monkeypatch.setattr(ray, "init", slow_then_ready)
    start_ray(2)
    assert len(calls) == 2

    def broken(**_):
        raise ValueError("mauvais réglage")

    monkeypatch.setattr(ray, "is_initialized", lambda: False)
    monkeypatch.setattr(ray, "init", broken)
    with pytest.raises(ValueError):
        start_ray(2)


def test_benchmark_repeats_and_reports_the_median():
    """Le benchmark répète ses mesures et compare des résultats identiques."""
    facts = benchmark(copies=1, repeats=2, workers=(2,))
    (row,) = facts["ray"]
    assert facts["simulations"] == 5
    assert facts["repetitions"] == 2
    assert row["resultats_identiques"]
    assert len(row["mesures"]) == 2
    assert row["acceleration"] == pytest.approx(sum(row["mesures"]) / 2, abs=0.01)
    assert 0 < row["acceleration_q1"] <= row["acceleration"] <= row["acceleration_q3"]
