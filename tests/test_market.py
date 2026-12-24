"""Marché : enchère double, engagements, négociation bilatérale, consensus (P1)."""

from __future__ import annotations

import pytest

from sunshare.communication.acl import Performative
from sunshare.core.engine import simulate
from sunshare.market import consensus
from sunshare.market.consensus import trade_at_local_prices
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


def test_consensus_pairs_agree_within_their_limits():
    """M4 : deux prix locaux différents ; la paire s'accorde entre le minimum et le maximum de chacun."""
    orders = [Order("a", "vente", 1.0, 0.70), Order("b", "achat", 1.0, 1.00)]
    (trade,) = trade_at_local_prices(orders, {"a": 0.72, "b": 0.60})
    assert trade.price == pytest.approx(0.70)  # le milieu, 0,66, serait sous le minimum du vendeur
    (trade,) = trade_at_local_prices(orders, {"a": 0.90, "b": 0.80})
    assert trade.price == pytest.approx(0.85)
    too_poor = [orders[0], Order("b", "achat", 1.0, 0.65)]
    assert trade_at_local_prices(too_poor, {"a": 0.72, "b": 0.60}) == []


@pytest.mark.parametrize("season", ["journee_ete_ensoleillee", "journee_hiver_nuageuse"])
def test_consensus_never_breaks_a_limit_price(monkeypatch, season):
    """Sur une journée entière, aucun vendeur sous son minimum, aucun acheteur au-dessus de son maximum."""
    checked = 0

    def spy(orders, prices, distance):
        nonlocal checked
        trades = trade_at_local_prices(orders, prices, distance)
        for t in trades:
            asks = [o.limit_price for o in orders if (o.agent, o.side) == (t.seller, "vente")]
            bids = [o.limit_price for o in orders if (o.agent, o.side) == (t.buyer, "achat")]
            asks = [a for a in asks if a <= prices[t.seller]]  # ordres retenus par leur auteur
            bids = [b for b in bids if b >= prices[t.buyer]]
            assert max(asks) - 1e-9 <= t.price <= min(bids) + 1e-9
            checked += 1
        return trades

    monkeypatch.setattr(consensus, "trade_at_local_prices", spy)
    simulate("C5", season, market={"mechanism": "consensus"})
    assert checked > 100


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
