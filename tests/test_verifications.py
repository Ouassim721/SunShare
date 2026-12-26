"""Vérifications du rapport : pannes d'agents, politiques d'essai et mensonges sur le prix (P1, P3, P7, P8)."""

from __future__ import annotations

import numpy as np
import pytest

from sunshare.core.engine import simulate
from sunshare.experiments.verifications import Trial, measure, play, profit, read_plan
from sunshare.learning.rl.policy import LearnedPolicy
from sunshare.market.double_auction import clear_double_auction
from sunshare.market.orders import Order
from sunshare.metrics.summary import summarize

DAY = "journee_ete_ensoleillee"


def test_without_failure_the_trial_is_the_usual_simulation():
    """Le banc d'essai ne change rien par lui-même, même en reposant la politique du dépôt."""
    usual = summarize(simulate("C6", DAY))["cout_total_dh_j"]
    policy = LearnedPolicy("B3")
    assert measure(Trial({}, "C6", DAY))["cout_total_dh_j"] == usual
    assert measure(Trial({}, "C6", DAY, table=(policy.policy, policy.known)))["cout_total_dh_j"] == usual


def test_a_dead_market_stops_trading_but_not_the_services():
    """Carnet muet : plus aucun échange marchand après la panne, et tous les usages sont rendus."""
    alone = {"takeover": {"enabled": False}}
    model = play(Trial({}, "C6", DAY, alone, dead={"agent": "marche", "hour": 12}))
    failure = model.clock.slot_of_hour(12)
    late = [m for m in model.bus.history if m.sender == "marche" and m.step >= failure]
    assert not late
    assert (
        np.isnan(model.recorder.price[failure:]).all() and not np.isnan(model.recorder.price[:failure]).all()
    )
    assert summarize(model)["confort_respecte_pct"] == 100


def test_vital_loads_do_not_need_the_market():
    dead = {"agent": "marche", "hour": 7}
    assert measure(Trial({}, "C6", "blackout_soir", dead=dead))["vital_servi_pct"] == pytest.approx(100)


def test_profit_uses_the_true_limit_price():
    """Un vendeur qui triche sur son prix est jugé sur sa vraie limite, pas sur celle qu'il annonce."""
    truth = [Order("a", "vente", 1.0, 0.2), Order("b", "achat", 1.0, 1.0)]
    honest = clear_double_auction(truth, 0.18, 1.07)
    assert profit("a", truth, truth, honest) == pytest.approx(0.6 - 0.2)
    assert profit("b", truth, truth, honest) == pytest.approx(1.0 - 0.6)
    fake = [Order("a", "vente", 1.0, 0.4), truth[1]]
    assert profit("a", fake, truth, clear_double_auction(fake, 0.18, 1.07)) == pytest.approx(0.7 - 0.2)


def test_the_plan_uses_enough_draws():
    plan = read_plan()
    assert plan["seeds"] >= 10 and min(plan[p]["seeds"] for p in ("hiver", "prix_batterie")) >= 5
