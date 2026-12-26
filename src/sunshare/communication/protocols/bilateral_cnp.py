"""Négociation bilatérale (M3) : le Contract Net Protocol entre voisins (P1).

[Cours SMA — négociation un-à-plusieurs, ici sous la forme d'un Contract Net] Aucun carnet commun : chaque maison en manque interroge ses
voisins les plus proches.

    acheteur --CFP(quantité, prix max)--> voisins
    voisin   --PROPOSE(quantité, prix) / REFUSE--> acheteur
    acheteur --ACCEPT_PROPOSAL / REJECT_PROPOSAL--> voisin
    vendeur  --COMMIT / FAILURE--> acheteur

Plus décentralisé que l'enchère, mais plus bavard (P9) : le rapport compare les deux.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sunshare.communication.acl import Ontology, Performative
from sunshare.market.orders import EPSILON, Clearing

if TYPE_CHECKING:
    from sunshare.agents.base import EnergyAgent, StepContext
    from sunshare.core.engine import NeighborhoodEngine


def run_bilateral_negotiation(
    model: NeighborhoodEngine, ctx: StepContext, agents: list[EnergyAgent] | None = None
) -> Clearing:
    """Joue quelques tours de négociation ; le prix affiché est la moyenne pondérée des accords.

    `agents` : les seuls participants, par exemple ceux que le carnet d'ordres en panne a laissés sans réponse.
    """
    cfg, agents = model.settings.market, model.trading_agents if agents is None else agents
    wanted, limits = {}, {}
    for agent in agents:
        orders = agent.make_orders(ctx)
        sales = [o for o in orders if o.side == "vente"]
        purchases = [o for o in orders if o.side == "achat"]
        agent.on_sale_kwh = sum(o.kwh for o in sales)
        agent.ask_price = min((o.limit_price for o in sales), default=0.0)
        wanted[agent.id] = sum(o.kwh for o in purchases)
        limits[agent.id] = max((o.limit_price for o in purchases), default=0.0)
    supply, demand = sum(a.on_sale_kwh for a in agents), sum(wanted.values())
    before = set(model.open_trades)

    def missing(buyer: EnergyAgent) -> float:
        """Besoin restant = besoin initial - engagements déjà reçus."""
        return wanted[buyer.id] - sum(t.kwh for t in buyer.commitments.values() if t.kind == "p2p")

    for round_number in range(cfg.bilateral_rounds):
        buyers = [a for a in agents if missing(a) > EPSILON]
        for buyer in buyers:
            buyer.proposals.clear()
            others = [a for a in agents if a is not buyer and model.trust.is_trusted(a.id, ctx.step)]
            others.sort(key=lambda a, me=buyer.id: model.distance(me, a.id))
            start = round_number * cfg.neighbours  # tour suivant : voisins un peu plus éloignés
            for neighbour in others[start : start + cfg.neighbours]:
                content = {"kwh": missing(buyer), "max_price": limits[buyer.id]}
                topic = f"cnp-{buyer.id}"
                buyer.send(buyer.message(Performative.CFP, neighbour.id, Ontology.MARKET, content, topic))
        model.bus.drain()
        for buyer in buyers:
            needed = missing(buyer)
            for offer in sorted(buyer.proposals, key=lambda m: m.content["price"]):  # le moins cher d'abord
                if needed <= EPSILON:
                    buyer.send(offer.reply(Performative.REJECT_PROPOSAL))
                    continue
                kwh = min(needed, offer.content["kwh"])
                content = {"kwh": kwh, "price": offer.content["price"]}
                buyer.send(offer.reply(Performative.ACCEPT_PROPOSAL, content))
                needed -= kwh
        model.bus.drain()

    trades = [t for number, t in model.open_trades.items() if number not in before]
    volume = sum(t.kwh for t in trades)
    price = sum(t.kwh * t.price for t in trades) / volume if volume > EPSILON else None
    return Clearing(price, trades, supply, demand)
