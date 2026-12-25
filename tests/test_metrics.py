"""Indicateurs : tout est par jour, et l'énergie restée en batterie est comptée d'une seule façon."""

from __future__ import annotations

import pytest

from sunshare.api.game import Game
from sunshare.core.config import load_settings
from sunshare.core.engine import NeighborhoodEngine, simulate
from sunshare.metrics.economics import stored_energy_value
from sunshare.metrics.summary import summarize


def test_counts_and_missing_energy_are_per_day():
    model = simulate(
        "C1", "blackout_soir", simulation={"days": 3}, humans={"enabled": True, "forget_probability": 0.9}
    )
    model.bus.stats.lost, model.bus.stats.rejected = 30, 6
    result, rec = summarize(model), model.recorder
    assert result["messages_perdus"] == pytest.approx(10)
    assert result["messages_rejetes"] == pytest.approx(2)
    for name, series in (
        ("vital_non_servi_kwh", rec.vital_missing),
        ("essentiel_non_servi_kwh", rec.essential_missing),
        ("confort_non_servi_kwh", rec.comfort_missing),
    ):
        assert result[name] == pytest.approx(series.sum() / 3) and result[name] > 0
    failures = sum(house.comfort_failures for house in model.buildings)
    assert failures > 0
    assert result["usages_rates"] == pytest.approx(failures / 3)
    assert result["blackout_h"] == pytest.approx(6)  # durée de la panne, pas une moyenne


@pytest.mark.parametrize("configuration", ["C2", "C3", "C5", "C6"])
def test_energy_received_at_the_start_is_not_a_gain(configuration):
    """La réserve de départ de la batterie commune (30 %) n'est pas une économie réalisée."""
    model = NeighborhoodEngine(load_settings(configuration))
    batteries = [a.battery for a in model.trading_agents if a.battery]
    assert batteries
    assert all(stored_energy_value(model, b) == 0 for b in batteries)


def test_total_cost_uses_the_value_of_stored_energy(run):
    """Coût total = réseau + usure - énergie en réserve, qui vaut moins que son prix d'achat."""
    model = run("C6", "journee_ete_ensoleillee")
    result = summarize(model)
    batteries = [a.battery for a in model.trading_agents if a.battery]
    value = sum(stored_energy_value(model, b) for b in batteries)
    assert result["cout_total_dh_j"] == pytest.approx(
        result["cout_reseau_dh_j"] + result["usure_dh_j"] - value
    )
    gained = [b for b in batteries if b.energy_kwh > b.start_kwh]
    price = model.retail_by_step[-1]
    for battery in gained:
        kwh = battery.energy_kwh - battery.start_kwh
        assert 0 < stored_energy_value(model, battery) < kwh * (price - battery.wear_cost)


def test_the_game_counts_like_the_indicators(run):
    model = run("C6", "defiez_ia")
    house = next(h for h in model.buildings if h.battery)
    assert Game._cost(model, house)["stock"] == round(stored_energy_value(model, house.battery), 2)
