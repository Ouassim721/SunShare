"""Prévision conforme et réserve de batterie (A18)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from sunshare.agents.base import Action, StorageDecision
from sunshare.coordination.reserve import hold_back, reserved_kwh
from sunshare.core.config import RESULTS_DIR, load_settings
from sunshare.core.engine import NeighborhoodEngine, simulate
from sunshare.experiments.uncertainty import sentences
from sunshare.learning.forecasting.conformal import load_margins, width
from sunshare.metrics.summary import summarize


def test_the_conformal_width_covers_what_it_promises():
    """Sur des erreurs échangeables, la couverture moyenne atteint la promesse, quelle que soit la loi."""
    rng = np.random.default_rng(1)
    covered = [np.mean(rng.exponential(1, 200) <= width(rng.exponential(1, 60), 0.9)) for _ in range(400)]
    assert 0.89 <= np.mean(covered) <= 0.93


def test_too_few_examples_give_the_widest_band():
    assert width(np.array([1.0, 5.0, 2.0]), 0.9) == 5.0


def test_margins_grow_with_the_horizon_and_stay_at_home():
    known = load_margins(["maison_01", "ecole_01"], "federe")
    assert (known >= 0).all() and known[0, 11] > known[0, 0]
    assert not load_margins(["ecole_01"], "local").any()  # l'IA isolée n'emprunte pas la marge des voisins


def evening(rule: str) -> tuple:
    model = NeighborhoodEngine(
        load_settings("C6", "journee_hiver_nuageuse", overrides={"storage": {"reserve": rule}})
    )
    while model.clock.hour(model.t) != 18:
        model.step()
    house = next(h for h in model.buildings if h.battery and h.battery.max_discharge(1000) > 1)
    return model, house


def test_more_uncertainty_means_a_larger_reserve():
    kept = {}
    for rule in ("prevision", "fourchette"):
        model, house = evening(rule)
        kept[rule] = reserved_kwh(house, model.ctx, Action.SELL)
    assert kept["fourchette"] > kept["prevision"] > 0


def test_the_reserve_never_blocks_the_needs_of_the_moment():
    model, house = evening("fourchette")
    house.load_kwh, house.pv_kwh = 0.5, 0.0
    decision = hold_back(house, model.ctx, StorageDecision(Action.SELL))
    assert decision.action is Action.SELL and decision.limit_kwh >= 0.5
    charge = StorageDecision(Action.CHARGE)
    assert hold_back(house, model.ctx, charge) is charge


def test_the_reserve_lowers_the_winter_peak_without_extra_cost():
    seeds = range(1, 6)
    runs = {
        rule: [
            summarize(simulate("C6", "journee_hiver_nuageuse", storage={"reserve": rule}, simulation={"seed": s}))
            for s in seeds
        ]
        for rule in ("aucune", "fourchette")
    }  # fmt: skip
    peak, cost = ({r: np.mean([x[k] for x in v]) for r, v in runs.items()} for k in ("pointe_soir_kw", "cout_total_dh_j"))  # fmt: skip
    assert peak["fourchette"] < peak["aucune"]
    assert cost["fourchette"] == pytest.approx(cost["aucune"], rel=0.01)


def test_published_sentences_follow_the_numbers():
    facts = json.loads((RESULTS_DIR / "uncertainty" / "incertitude.json").read_text(encoding="utf-8"))
    assert facts["phrases"] == sentences(facts)
