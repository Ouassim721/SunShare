"""Statistiques des comparaisons et robustesse aux hypothèses (A12), contre des cas connus."""

from __future__ import annotations

import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from sunshare.core.config import load_settings
from sunshare.experiments import campaigns, runner_ray
from sunshare.experiments.objectives import TESTS
from sunshare.experiments.runner_ray import Job
from sunshare.experiments.sensitivity import draw_worlds, make_jobs, read_plan, settings_of, tornado
from sunshare.experiments.statistics import (
    LOSS,
    TIE,
    WIN,
    compare,
    correct_family,
    holm,
    mean_interval,
    rules,
)


def judge(first, second, low_is_better: bool = True) -> str:
    return correct_family({"x": compare(pd.Series(first), pd.Series(second))})["x"].verdict(low_is_better)


def test_holm_matches_the_textbook():
    """Exemple classique : 0,01 ; 0,04 ; 0,03 ; 0,005 -> 0,03 ; 0,06 ; 0,06 ; 0,02."""
    assert holm([0.01, 0.04, 0.03, 0.005]) == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert holm([0.5, 0.9]) == [1.0, 1.0]


def test_bootstrap_agrees_with_theory_on_normal_data():
    """Sur 200 mesures normales, l'intervalle est celui de Student à quelques pour cent près."""
    values = np.random.default_rng(1).normal(10, 2, 200)
    low, high = mean_interval(values)
    expected = stats.t.interval(0.95, 199, values.mean(), stats.sem(values))
    assert (float(low), float(high)) == pytest.approx(expected, abs=0.03)
    table_low, _ = mean_interval(np.column_stack([values, values + 5]))
    assert table_low == pytest.approx([float(low), float(low) + 5])


def test_wilcoxon_and_effect_sizes_on_a_known_sample():
    """Cinq hausses de 1 à 5 : p exact = 2 / 2^5 ; toujours au-dessus, donc corrélation de rang = 1."""
    result = compare(pd.Series([1.0, 2, 3, 4, 5]), pd.Series(np.zeros(5)))
    assert result.p == pytest.approx(2 / 32)
    assert result.rank_effect == 1 and (result.below, result.above) == (0, 5)
    assert result.effect == pytest.approx(3 / np.std([1, 2, 3, 4, 5], ddof=1))


def test_pairing_ignores_the_order_and_the_weather():
    """Un petit écart constant est établi même noyé dans une météo très variable."""
    weather = pd.Series(np.random.default_rng(2).normal(300, 80, 30))
    noise = np.random.default_rng(3).normal(0, 1, 30)
    cheaper = (weather - 3 + noise).sample(frac=1, random_state=0)
    assert judge(cheaper, weather) == WIN
    assert judge(weather, cheaper) == LOSS
    assert judge(cheaper, weather, low_is_better=False) == LOSS
    with pytest.raises(ValueError, match="mêmes tirages"):
        compare(weather, weather.iloc[:-1])


def test_identical_results_are_a_tie():
    same = np.arange(30.0)
    assert judge(same, same) == TIE
    assert compare(pd.Series(same), pd.Series(same + 1e-12)).p == 1


def test_chance_alone_rarely_wins():
    """Sans aucun effet, la règle se trompe dans 5 % des cas au plus (à la précision de l'essai près)."""
    rng = np.random.default_rng(4)
    found = [judge(rng.normal(size=30), rng.normal(size=30)) != TIE for _ in range(300)]
    assert np.mean(found) < 0.08


def test_a_verdict_needs_the_correction():
    with pytest.raises(ValueError, match="famille"):
        compare(pd.Series([1.0, 2, 3]), pd.Series([0.0, 0, 0])).verdict()


def test_every_declared_comparison_exists_in_the_campaign():
    """Une famille ou un objectif qui cite une variante absente échoue ici, pas après la campagne."""
    known = {(j.experiment, j.label, j.variant) for j in campaigns.read_plan()}
    for family in rules()["familles"].values():
        scenarios = {s for e, s, _ in known if e == family["experience"]}
        for pair in family["paires"]:
            assert {(family["experience"], s, v) for s in scenarios for v in pair} <= known
        assert set(family["indicateurs"]) <= set(rules()["indicateurs"])
    for experience, scenario, *pair, _, _ in (t for tests in TESTS.values() for t in tests):
        assert {(experience, scenario, v) for v in pair} <= known


def test_shared_days_are_simulated_once(monkeypatch, tmp_path):
    """Deux expériences qui demandent la même journée reçoivent la même ligne, chacune à son nom."""
    asked = []

    def fake(jobs):
        asked.extend(jobs)
        return [
            {"experience": "?", "scenario": "?", "variante": "?", "graine": j.seed, "cout": j.seed}
            for j in jobs
        ]

    monkeypatch.setattr(runner_ray, "run_parallel", fake)
    monkeypatch.setattr(runner_ray, "RESULTS_DIR", tmp_path)
    jobs = [Job("a", "s", "C6", 1, "C6"), Job("b", "s", "nous", 1, "C6"), Job("b", "s", "nous", 2, "C6")]
    rows = campaigns.run_once_each(jobs)
    assert len(asked) == 2
    assert [(r["experience"], r["variante"], r["cout"]) for r in rows] == [
        ("a", "C6", 1),
        ("b", "nous", 1),
        ("b", "nous", 2),
    ]


def test_an_interrupted_campaign_resumes(monkeypatch, tmp_path):
    """Coupure au deuxième lot : le premier n'est pas refait, et une ligne tronquée est recalculée."""
    monkeypatch.setattr(runner_ray, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(runner_ray, "BATCH", 2)
    jobs, asked = [Job("a", "s", "C6", seed, "C6") for seed in range(5)], []

    def runner(batch):
        if len(asked) == 2:
            raise MemoryError
        asked.extend(j.seed for j in batch)
        return [{"graine": j.seed, "x": float("nan") if j.seed == 0 else j.seed / 3} for j in batch]

    with pytest.raises(MemoryError):
        runner_ray.run_resumable(jobs, runner)
    (journal,) = tmp_path.rglob("*.jsonl")
    journal.write_text(journal.read_text(encoding="utf-8") + '{"cle": "cou', encoding="utf-8")
    asked.append(None)  # la « mémoire » est revenue
    rows = runner_ray.run_resumable(jobs, runner)
    assert asked == [0, 1, None, 2, 3, 4]
    assert np.isnan(rows[0]["x"]) and [r["x"] for r in rows[1:]] == [s / 3 for s in range(1, 5)]


def test_worlds_cover_every_range_evenly():
    """Hypercube latin : chaque tranche de chaque plage sert exactement une fois."""
    plan = read_plan()
    worlds = draw_worlds(plan)
    assert len(worlds) == plan["mondes"] >= 200
    for name, rule in plan["hypotheses"].items():
        low, high = rule["plage"]
        slices = np.floor((worlds[name] - low) / (high - low) * len(worlds)).astype(int)
        assert sorted(slices) == list(range(len(worlds)))
        assert rule["raison"]


def test_every_world_is_a_valid_configuration():
    """Les réglages extrêmes sont acceptés, et chaque hypothèse change vraiment quelque chose."""
    plan, base = read_plan(), load_settings().model_dump()
    for bound in (0, 1):
        world = pd.Series({n: rule["plage"][bound] for n, rule in plan["hypotheses"].items()})
        settings = load_settings("C6", overrides=settings_of(world, plan, base))
        assert all(0 <= h.pv_probability <= 1 for h in settings.households.values())
    usual = load_settings("C6").model_dump()
    for name, rule in plan["hypotheses"].items():
        changed = [
            load_settings("C6", overrides=settings_of(pd.Series({name: b}), plan, base)).model_dump() != usual
            for b in rule["plage"]
        ]
        assert any(changed), name
    jobs = make_jobs(plan, draw_worlds(plan).head(2))
    assert len(jobs) == 2 * 2 * 4
    used = {j.seed for j in campaigns.read_plan()}
    assert used.isdisjoint(range(plan["first_seed"], plan["first_seed"] + plan["mondes"]))


def test_the_tornado_finds_the_hypothesis_that_matters():
    """Écart fabriqué : une hypothèse le fait changer de signe, les autres ne jouent pas."""
    plan = read_plan()
    worlds = draw_worlds(plan)
    low, high = plan["hypotheses"]["consommation"]["plage"]
    scaled = 2 * (worlds["consommation"].to_numpy() - low) / (high - low) - 1
    gap = 1 + 5 * scaled + np.random.default_rng(5).normal(0, 0.5, len(worlds))
    result = tornado(worlds, gap, plan)
    first = result["lignes"][0]
    assert first["hypothese"] == "consommation" and first["fait_basculer"]
    assert (first["ecart_bas"], first["ecart_haut"]) == pytest.approx((-4, 6), abs=0.3)
    assert result["part_expliquee"] > 0.95
    assert sum(line["fait_basculer"] for line in result["lignes"]) == 1


def test_the_quick_run_never_touches_the_published_results():
    code = "from sunshare.core.config import RESULTS_DIR; print(RESULTS_DIR.name)"
    for flag, folder in (("1", "rapide"), ("", "results")):
        env = {**os.environ, "SUNSHARE_RAPIDE": flag}
        done = subprocess.run(
            [sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True
        )
        assert done.stdout.strip() == folder
