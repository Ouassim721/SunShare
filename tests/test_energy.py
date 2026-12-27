"""Physique : conservation de l'énergie, batteries, transformateur, plafond d'injection."""

from __future__ import annotations

import numpy as np
import pytest

from sunshare.core.config import load_settings
from sunshare.energy.battery import Battery
from sunshare.metrics.energy import conservation_error

CONFIGURATIONS = ["C0", "C1", "C2", "C2I", "C3", "C3R", "C4", "C5", "C6", "H"]


@pytest.mark.parametrize(
    "scenario", ["journee_ete_ensoleillee", "journee_hiver_nuageuse", "blackout_soir", "tricheurs"]
)
@pytest.mark.parametrize("configuration", CONFIGURATIONS)
def test_energy_is_conserved(run, configuration, scenario):
    """Production + import + décharge = consommation + charge + export + pertes, à chaque pas et partout."""
    model = run(configuration, scenario)
    assert conservation_error(model.recorder) < 1e-9
    for flow in model.recorder.flows.values():
        assert flow.min() >= -1e-9  # aucun flux négatif


def test_street_exchanges_balance(run):
    """Ce que les voisins vendent est exactement ce que les voisins achètent."""
    flows = run("C5", "journee_ete_ensoleillee").recorder.flows
    np.testing.assert_allclose(flows["sold"].sum(axis=1), flows["bought"].sum(axis=1), atol=1e-9)


def test_battery_respects_limits_and_losses():
    """Une batterie ne dépasse ni sa capacité, ni sa puissance, et rend moins qu'elle ne reçoit."""
    battery = Battery.create(load_settings("C2", "journee_ete_ensoleillee").battery, 10.0)
    start, received = battery.energy_kwh, 0.0
    while battery.max_charge(0.25) > 1e-6:
        amount = battery.max_charge(0.25)
        assert amount <= battery.power_kw * 0.25 + 1e-9
        battery.charge(amount)
        received += amount
    assert battery.soc <= 1.0 + 1e-9
    given = 0.0
    while battery.max_discharge(0.25) > 1e-6:
        amount = battery.max_discharge(0.25)
        battery.discharge(amount)
        given += amount
    usable = battery.min_soc * battery.capacity_kwh
    assert battery.energy_kwh == pytest.approx(usable, abs=1e-4)
    assert given < received + (start - usable)  # rendement < 1
    assert battery.wear_dh == pytest.approx(given * battery.wear_cost, rel=1e-6)


def test_export_cap_is_respected(run):
    """Loi 82-21 : l'injection ne dépasse jamais 20 % de la production de chaque maison."""
    model = run("C1", "journee_ete_ensoleillee")
    flows, cap = model.recorder.flows, model.settings.tariff.export_cap_share
    assert np.all(flows["grid_export"].sum(axis=0) <= cap * flows["pv"].sum(axis=0) + 1e-6)


def test_same_seed_same_day(run):
    """Même graine = même météo et mêmes habitudes : les configurations sont comparables."""
    a, b = run("C1", "journee_ete_ensoleillee"), run("C5", "journee_ete_ensoleillee")
    np.testing.assert_array_equal(a.pv_kw, b.pv_kw)
    np.testing.assert_array_equal(a.base_kw, b.base_kw)


def test_simulation_is_reproducible(run):
    from sunshare.core.engine import simulate

    again = simulate("C5", "journee_ete_ensoleillee", simulation={"seed": 1})
    reference = run("C5", "journee_ete_ensoleillee")
    np.testing.assert_allclose(again.recorder.transformer_kw, reference.recorder.transformer_kw)
