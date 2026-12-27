"""Tricheurs malins, détecteur d'anomalies et surveillance du marché (A19)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from sunshare.agents.smart_meter import Reading
from sunshare.core.config import RESULTS_DIR
from sunshare.core.engine import simulate
from sunshare.experiments.cheating import sentences
from sunshare.market.orders import Trade
from sunshare.market.watch import concentration, market_shares
from sunshare.metrics.summary import summarize
from sunshare.trust.anomaly import AnomalyDetector, describe_day, roc


def cheat(*kinds: str, count: int = 2, **options):
    return simulate("C6", "tricheurs", cheaters={"count": count, "kinds": list(kinds)} | options)


def ratios(model) -> dict[str, list[float]]:
    seen: dict[str, list[float]] = {}
    for r in model.meter.readings:
        seen.setdefault(r.seller, []).append(r.ratio)
    return seen


def test_a_discreet_cheater_stays_just_under_the_tolerance():
    model = cheat("discrete")
    seen = ratios(model)
    for cheater in model.cheaters:
        assert min(seen[cheater]) == pytest.approx(1 - model.settings.cheaters.withheld_share)
    assert not model.trust.first_exclusion
    assert all(min(r) == 1 for name, r in seen.items() if name not in model.cheaters)


def test_two_accomplices_take_turns_and_are_never_excluded():
    model = cheat("a_deux")
    assert not set(model.trust.first_exclusion) & set(model.cheaters)
    guilty = [
        {r.step for r in model.meter.readings if r.seller == c and r.ratio < 0.9} for c in model.cheaters
    ]
    assert all(guilty) and not guilty[0] & guilty[1]  # les deux trichent, jamais en même temps
    assert summarize(model)["cout_total_dh_j"] > summarize(cheat("a_deux", count=0))["cout_total_dh_j"]


def test_an_occasional_cheater_is_honest_most_of_the_time():
    model = simulate(
        "C6", "tricheurs", cheaters={"count": 2, "kinds": ["intermittente"]}, trust={"enabled": False}
    )
    model_all = simulate(
        "C6", "tricheurs", cheaters={"count": 2, "kinds": ["non_livraison"]}, trust={"enabled": False}
    )
    losses = [summarize(m)["pertes_triche_dh_j"] for m in (model, model_all)]
    assert 0 < losses[0] < 0.6 * losses[1]


def test_another_draw_picks_other_houses():
    chosen = {tuple(sorted(cheat("discrete", draw=d).cheaters)) for d in (0, 1, 2, 3)}
    assert len(chosen) > 1


def test_meters_and_incidents_are_exact_by_default():
    assert all(min(r) == 1 for r in ratios(cheat("discrete", count=0)).values())
    noisy = simulate("C6", "tricheurs", cheaters={"count": 0}, trust={"incident_probability": 0.1})
    lowest = min(min(r) for r in ratios(noisy).values())
    assert 0.29 <= lowest < 1


def test_the_detector_sees_a_small_constant_shortfall():
    rng = np.random.default_rng(0)

    def day(shift: float) -> np.ndarray:
        seen = np.clip(1 - shift + rng.normal(0, 0.01, 60), 0, 1)
        return describe_day([Reading(i, "a", 1.0, r) for i, r in enumerate(seen)], 0.02)

    ordinary = np.stack([day(0.0) for _ in range(300)])
    detector = AnomalyDetector().fit(ordinary[:150]).calibrate(ordinary[150:], 0.02)
    cheats = np.stack([day(0.03) for _ in range(40)])
    assert detector.accuses(cheats).mean() > 0.9
    assert detector.accuses(np.stack([day(0.0) for _ in range(100)])).mean() < 0.1


def test_roc_area_on_known_cases():
    guilty = np.array([True, True, False, False])
    assert roc(np.array([4, 3, 2, 1.0]), guilty)[2] == 1
    assert roc(np.array([1, 2, 3, 4.0]), guilty)[2] == 0
    assert roc(np.ones(4), guilty)[2] == 0.5


def test_market_shares_ignore_gifts():
    trades = [Trade("a", "x", 3, 0.5), Trade("b", "x", 1, 0.5), Trade("c", "y", 9, 0.0, kind="don")]
    assert market_shares(trades) == {"a": 0.75, "b": 0.25}
    assert market_shares(trades, "buyer") == {"x": 1.0}
    assert concentration({"a": 0.75, "b": 0.25}) == pytest.approx(0.625)
    assert market_shares([]) == {}


def test_published_sentences_follow_the_numbers():
    facts = json.loads((RESULTS_DIR / "cheating" / "triche.json").read_text(encoding="utf-8"))
    assert facts["phrases"] == sentences(facts)
    assert all(x["pertes_dh_j"] == 0 for x in facts["couts"] if x["protege"])
