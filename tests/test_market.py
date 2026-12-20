"""Marché : enchère double, engagements, négociation bilatérale, consensus (P1)."""

from __future__ import annotations

import pytest

from sunshare.communication.acl import Performative
from sunshare.core.engine import simulate
from sunshare.market.double_auction import clear_double_auction
from sunshare.market.orders import Order


def flat_distance(a: str, b: str) -> float:
    return 1.0


def test_double_auction_matches_supply_and_demand():
    """Le prix d'équilibre est compris entre les limites des participants servis."""
    orders = [
        Order("a", "vente", 2.0, 0.20), Order("b", "vente", 1.0, 0.60),
        Order("c", "achat", 1.5, 1.00), Order("d", "achat", 2.0, 0.40),
    ]  # fmt: skip
    result = clear_double_auction(orders, 0.18, 1.5, flat_distance)
    assert 0.20 <= result.price <= 1.00
    volume = sum(t.kwh for t in result.trades)
    assert volume == pytest.approx(2.0)  # b est trop cher pour d
    assert {t.seller for t in result.trades} == {"a"}


def test_no_trade_without_agreement():
    orders = [Order("a", "vente", 1.0, 0.9), Order("b", "achat", 1.0, 0.5)]
    assert clear_double_auction(orders, 0.18, 1.5, flat_distance).trades == []


@pytest.mark.parametrize("configuration", ["C4", "C5", "C6"])
def test_prices_are_better_than_the_grid_for_both(run, configuration):
    """Tout échange se fait entre le prix de rachat et le tarif du réseau : les deux voisins y gagnent."""
    model = run(configuration, "journee_ete_ensoleillee")
    for trade in model.recorder.trades:
        if trade.kind == "p2p":
            assert trade.price <= model.retail_by_step[trade.step] + 1e-9
            assert trade.price >= model.buyback_by_step[trade.step] - 1e-9


@pytest.mark.parametrize("mechanism", ["enchere", "bilateral", "consensus"])
def test_every_market_shares_energy(mechanism):
    """Les trois marchés décentralisés produisent des échanges, tous couverts par de l'énergie réelle."""
    model = simulate("C5", "journee_ete_ensoleillee", market={"mechanism": mechanism})
    assert sum(t.kwh for t in model.recorder.trades) > 20
    sold = model.recorder.flows["sold"]
    available = model.recorder.flows["pv"] + model.recorder.flows["discharge"]
    assert (sold <= available + 1e-9).all()  # aucun échange non couvert


def test_trades_require_a_commitment():
    """Un échange n'est exécuté que si le vendeur a envoyé COMMIT."""
    model = simulate("C5", "journee_ete_ensoleillee", simulation={"seed": 2})
    commits = [m for m in model.bus.history if m.performative is Performative.COMMIT]
    assert commits and all(m.content["kwh"] > 0 for m in commits)


def test_lost_messages_never_break_the_neighbourhood():
    """Réseau dégradé : des engagements se perdent, mais l'énergie reste équilibrée (repli sûr)."""
    from sunshare.metrics.energy import conservation_error

    model = simulate("C5", "journee_ete_ensoleillee", network={"loss_probability": 0.3})
    perfect = simulate("C5", "journee_ete_ensoleillee")
    assert model.bus.stats.lost > 0
    assert conservation_error(model.recorder) < 1e-9
    assert sum(t.kwh for t in model.recorder.trades) < sum(t.kwh for t in perfect.recorder.trades)
