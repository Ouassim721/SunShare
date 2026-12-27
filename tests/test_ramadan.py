"""Scénario Ramadan : habitudes décalées, énergie inchangée, heure GMT (A20)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from sunshare.core.config import RESULTS_DIR, load_settings
from sunshare.core.engine import NeighborhoodEngine, simulate
from sunshare.experiments.ramadan import forecast_error, sentences
from sunshare.metrics.summary import summarize

FIRST_DAY = {"loads": {"fasting": {"known": False}}}


def model(scenario: str, overrides: dict | None = None) -> NeighborhoodEngine:
    return NeighborhoodEngine(load_settings("C6", scenario, overrides=overrides))


def homes(m: NeighborhoodEngine) -> np.ndarray:
    return m.history_kw[[h.index for h in m.buildings if h.spec.is_household]]


def hours(m: NeighborhoodEngine, start: float, end: float) -> slice:
    return slice(m.clock.slot_of_hour(start), m.clock.slot_of_hour(end))


def test_meals_move_but_energy_does_not():
    usual, fasting = model("journee_de_mars"), model("ramadan")
    # L'horloge décale un peu la climatisation (0,1 %) ; les repas, eux, gardent leur énergie.
    assert homes(fasting).sum() == pytest.approx(homes(usual).sum(), rel=0.005)
    assert (homes(fasting) >= 0).all()
    day = [homes(m)[:, -96:].sum(axis=0) for m in (usual, fasting)]
    lunch, dawn = hours(usual, 12, 15), hours(usual, 3.5, 5.5)
    assert day[1][lunch].sum() < 0.85 * day[0][lunch].sum()
    assert day[1][dawn].sum() > 1.5 * day[0][dawn].sum()


def test_the_sun_comes_one_hour_earlier_on_the_clock():
    usual, fasting = (m.weather.sun_elevation[96:192].argmax() for m in (model("journee_de_mars"), model("ramadan")))  # fmt: skip
    assert usual - fasting == 4
    sunset = np.flatnonzero(model("ramadan").weather.sun_elevation[100:192] < 0)[0] / 4 + 8
    assert 18 <= sunset <= 19  # la rupture du jeûne supposée dans le scénario


def test_the_first_day_surprises_the_forecast():
    errors = {
        name: np.mean([forecast_error(model("ramadan", extra | {"simulation": {"seed": s}})) for s in range(1, 6)])
        for name, extra in (("premier", FIRST_DAY), ("installe", {}))
    }  # fmt: skip
    assert errors["premier"] > errors["installe"]


def test_comfort_is_kept():
    assert summarize(simulate("C6", "ramadan"))["confort_respecte_pct"] == 100


def test_published_sentences_follow_the_numbers():
    facts = json.loads((RESULTS_DIR / "ramadan" / "ramadan.json").read_text(encoding="utf-8"))
    assert facts["phrases"] == sentences(facts)
