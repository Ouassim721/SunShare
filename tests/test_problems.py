"""La chaîne des problèmes : chaque problème apparaît, puis sa solution l'améliore (P1 à P10)."""

from __future__ import annotations

import pytest

from sunshare.core.engine import simulate
from sunshare.metrics.summary import summarize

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
