"""La chaîne des problèmes : chaque problème apparaît, puis sa solution l'améliore (P1 à P10)."""

from __future__ import annotations

import numpy as np
import pytest

from sunshare.coordination.charging_slots import smooth_slot
from sunshare.coordination.demand_response import equal_slots
from sunshare.core.config import load_settings
from sunshare.core.engine import simulate
from sunshare.energy.appliances import FlexibleTask
from sunshare.metrics.summary import summarize
from sunshare.solidarity.targeting import request_kwh, request_weight, share_by_weight

SUMMER, REBOUND = "journee_ete_ensoleillee", "effet_rebond_22h"


def test_p1_sharing_reduces_waste(metrics):
    """D1 : le partage augmente l'autoconsommation locale et réduit les pertes."""
    today, shared = metrics("C1", SUMMER), metrics("C5", SUMMER)
    assert today["energie_perdue_pct"] > 30  # le problème est bien visible
    assert shared["autoconsommation_pct"] > today["autoconsommation_pct"] + 30
    assert shared["energie_perdue_kwh"] < 0.1 * today["energie_perdue_kwh"]


def test_p2_evening_peak_is_flattened(metrics):
    """D2 : batteries et décalage aplatissent la pointe du soir."""
    assert metrics("C5", SUMMER)["pointe_soir_kw"] < 0.5 * metrics("C1", SUMMER)["pointe_soir_kw"]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_p3_rebound_appears_then_disappears(metrics, seed):
    """D3 : le signal de prix naïf (C4) surcharge le transformateur ; la coordination (C5, C6) non."""
    assert metrics("C4", REBOUND, seed)["surcharge_h"] > 0
    for configuration in ("C5", "C6"):
        assert metrics(configuration, REBOUND, seed)["surcharge_h"] == 0
        assert metrics(configuration, REBOUND, seed)["charge_max_pct"] <= 100


def test_p4_solidarity_reduces_inequality(metrics):
    """D4 : l'effort des foyers modestes baisse, sans ruiner les producteurs."""
    without = summarize(simulate("C6", "quartier_inegal", solidarity={"mechanism": "aucun"}))
    with_help = metrics("C6", "quartier_inegal")
    assert with_help["gini_effort"] < without["gini_effort"]
    assert with_help["effort_modeste_pct"] < 0.7 * without["effort_modeste_pct"]
    producers_before = metrics("C1", "quartier_inegal")["facture_producteurs_dh_j"]
    assert with_help["facture_producteurs_dh_j"] < 0.3 * producers_before


def test_p5_no_raw_data_leaves_the_houses(metrics):
    """D5 : l'agrégateur collecte des courbes brutes ; le quartier P2P, aucune."""
    assert metrics("C3", SUMMER)["donnees_brutes_ko"] > 0
    assert metrics("C6", SUMMER)["donnees_brutes_ko"] == 0


def test_p6_reputation_stops_cheaters(run, metrics):
    """D6 : sans confiance les tricheurs gagnent ; avec réputation ils sont écartés et perdent."""
    naive = summarize(simulate("C6", "tricheurs", trust={"enabled": False}))
    safe, model = metrics("C6", "tricheurs"), run("C6", "tricheurs")
    assert naive["pertes_triche_dh_j"] > 10
    assert safe["pertes_triche_dh_j"] < 0.1 * naive["pertes_triche_dh_j"]
    assert set(model.trust.first_exclusion) == set(model.cheaters)  # tous détectés, aucun innocent


def test_p8_vital_loads_survive_the_blackout(metrics):
    """D8 : en P2P le vital tient ; en centralisé il s'effondre si le serveur tombe aussi."""
    assert metrics("C6", "blackout_soir")["vital_servi_pct"] == pytest.approx(100, abs=0.5)
    assert metrics("C3", "blackout_soir")["vital_servi_pct"] == pytest.approx(100, abs=0.5)
    down = summarize(simulate("C3", "blackout_soir", blackout={"aggregator_fails": True}))
    assert down["vital_servi_pct"] < 30
    assert metrics("C1", "blackout_soir")["vital_servi_pct"] < 10


def test_p8_vital_is_served_first(run):
    """En îlot, aucun confort n'est servi tant qu'un besoin vital manque."""
    rec = run("C6", "blackout_soir").recorder
    assert (rec.vital_missing[rec.island] < 1e-6).all()
    assert rec.comfort_missing[rec.island].sum() > 0  # on a bien renoncé à du confort


def test_p9_communication_is_measured(metrics):
    assert metrics("C1", SUMMER)["messages"] == 0
    assert metrics("C5", SUMMER)["messages"] > 1000


def test_p10_comfort_and_adhesion(metrics):
    """D9 : plus l'adhésion monte, plus la facture baisse ; les agents respectent le confort."""
    bills = [
        summarize(simulate("H", "adhesion_humaine", humans={"adhesion": a}))["facture_moyenne_dh_j"]
        for a in (0.0, 0.3, 0.6)
    ]
    assert bills[0] > bills[1] > bills[2] > metrics("C5", "adhesion_humaine")["facture_moyenne_dh_j"]
    assert metrics("C5", "adhesion_humaine")["confort_respecte_pct"] == 100


def test_smoothing_spreads_the_night_at_no_cost():
    """A14 : la pointe ne se déplace plus à 22 h, et les foyers ne paient pas plus cher."""
    without = summarize(simulate("C6", "journee_ete_ensoleillee", flexibility={"smoothing_dh_per_kwh": None}))
    smooth = summarize(simulate("C6", "journee_ete_ensoleillee"))
    c5 = summarize(simulate("C5", "journee_ete_ensoleillee"))
    assert smooth["pointe_jour_kw"] < 0.7 * without["pointe_jour_kw"]
    assert smooth["pointe_jour_kw"] <= c5["pointe_jour_kw"]
    assert smooth["cout_total_dh_j"] <= 1.02 * without["cout_total_dh_j"]
    assert smooth["confort_respecte_pct"] == 100


def test_equal_slots_only_offers_hours_of_the_same_price():
    task = FlexibleTask("t", "m", "voiture", 3.7, 2, 0, 6, 0, True, plan=[1, 2])
    cost = np.array([1.0, 0.2, 0.8, 0.8, 0.805, 1.2])
    assert equal_slots(task, cost, 0.01) == ([1], [2, 3, 4])
    assert equal_slots(task, np.array([1.0, 0.2, 0.8, 0.9, 1.0, 1.2]), 0.01) is None  # aucun choix


def test_smooth_slot_keeps_a_wash_in_one_piece():
    load = np.array([5.0, 1.0, 9.0, 2.0, 2.0, 3.0])
    assert smooth_slot(load, 2, [0, 1, 2, 3, 4, 5], interruptible=False) == [3, 4]
    assert smooth_slot(load, 2, [0, 1, 2, 3, 4, 5], interruptible=True) == [1, 3]
    assert smooth_slot(load, 2, [0, 2, 4], interruptible=False) is None  # jamais deux pas qui se suivent


def test_help_follows_the_real_effort():
    """P4 : plus l'effort est grand et le revenu petit, plus le poids est grand ; jamais plus que le besoin."""
    settings = load_settings("C6")
    assert request_weight(4.0, "modeste", settings) > request_weight(4.0, "moyen", settings)
    assert request_weight(4.0, "modeste", settings) > request_weight(2.0, "modeste", settings)
    shares = share_by_weight(3.0, {"a": 1.0, "b": 5.0}, {"a": 10.0, "b": 1.0})
    assert shares == pytest.approx({"a": 1.0, "b": 2.0})
    assert sum(share_by_weight(9.0, {"a": 1.0, "b": 5.0}, {"a": 1.0, "b": 1.0}).values()) == pytest.approx(
        6.0
    )


def test_income_and_bill_stay_at_home():
    """Le guichet reçoit un pourcentage arrondi et une tranche, jamais un revenu ni une facture."""
    model = simulate("C6", "quartier_inegal")
    asks = [m for m in model.bus.history if m.receiver == "solidarite" and m.performative == "REQUEST"]
    assert asks and all(set(m.content) == {"kwh", "effort_pct", "tranche"} for m in asks)


def test_own_battery_comes_before_help():
    """L'aide coûte moins cher que l'usure : sans cette règle, elle récompenserait la passivité."""
    model = simulate("C6", "journee_ete_ensoleillee")
    house = next(h for h in model.buildings if h.battery and h.spec.is_household)
    house.load_kwh, house.pv_kwh, house.position.deficit = 0.2, 0.0, 0.2
    house.battery.energy_kwh = house.battery.capacity_kwh
    assert request_kwh(house, 0.25) == 0
    house.battery.energy_kwh = house.battery.min_soc * house.battery.capacity_kwh
    assert request_kwh(house, 0.25) == pytest.approx(0.2)
