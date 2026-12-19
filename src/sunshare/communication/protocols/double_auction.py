"""Protocole de l'enchère double (M2) en trois phases de messages (P1).

    maisons  --PROPOSE(quantité, prix limite)-->  carnet d'ordres
    carnet   --ACCEPT_PROPOSAL / REJECT_PROPOSAL-->  maisons
    vendeur  --COMMIT(échange)-->  acheteur          (engagement vérifié par le compteur)

Chaque phase se termine par `bus.drain()` : délai borné, jamais de blocage. Un COMMIT perdu annule
simplement l'échange : les deux maisons se rabattent sur le réseau (repli sûr, §12.2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sunshare.communication.acl import Ontology, Performative
from sunshare.market.orders import Clearing

if TYPE_CHECKING:
    from sunshare.agents.base import StepContext
    from sunshare.core.engine import NeighborhoodEngine


def run_double_auction(model: NeighborhoodEngine, ctx: StepContext) -> Clearing:
    """Joue une séance de marché complète et renvoie son résultat."""
    model.market.board.clear()
    for agent in model.trading_agents:
        for order in agent.make_orders(ctx):
            content = {
                "side": order.side,
                "kwh": order.kwh,
                "price": order.limit_price,
                "purpose": order.purpose,
            }
            model.bus.send(agent.message(Performative.PROPOSE, "marche", Ontology.MARKET, content))
    model.bus.drain()
    result, answers = model.market.clear(ctx)
    model.bus.send_all(answers)
    model.bus.drain()  # les vendeurs répondent par COMMIT (ou CANCEL)
    return result
