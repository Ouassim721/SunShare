"""MarketAgent : le carnet d'ordres, tableau noir du quartier (P1).

[Cours SMA — interaction indirecte, blackboard] Les maisons y déposent leurs ordres ; il calcule le
prix d'équilibre et prévient les gagnants. Il ne connaît ni les appareils ni les habitudes des
foyers : seulement une quantité et un prix limite par pas.
"""

from __future__ import annotations

from sunshare.agents.base import StepContext, SunAgent
from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.market.double_auction import clear_double_auction
from sunshare.market.orders import Clearing, Order


class MarketAgent(SunAgent):
    """Commissaire-priseur minimal de l'enchère double (M2)."""

    def __init__(self, model) -> None:
        super().__init__(model, "marche", "Carnet d'ordres")
        self.board: list[Order] = []  # le tableau noir du pas courant
        self.alive = True

    def fail(self, step: int) -> None:
        """Le carnet tombe : il ne reçoit et n'envoie plus rien. Personne n'est prévenu, personne ne le relaie."""
        self.alive = False
        self.model.bus.handlers.pop(self.id, None)
        self.model.events.add(step, "info", "Le carnet d'ordres est en panne : plus d'échanges marchands")

    def send(self, message: ACLMessage) -> None:
        if self.alive:
            super().send(message)

    def on_marche_propose(self, message: ACLMessage) -> list[ACLMessage]:
        """Inscrit un ordre au tableau, sauf si le vendeur est exclu pour triche (P6)."""
        data = message.content
        if data["side"] == "vente" and not self.model.trust.is_trusted(message.sender, message.step):
            return [message.reply(Performative.REFUSE, {"reason": "réputation insuffisante"})]
        self.board.append(Order(message.sender, data["side"], data["kwh"], data["price"], data["purpose"]))
        return []

    def clear(self, ctx: StepContext) -> tuple[Clearing, list[ACLMessage]]:
        """Calcule le prix d'équilibre et prépare les réponses aux participants."""
        ceiling = ctx.retail + ctx.congestion_fee
        result = clear_double_auction(self.board, ctx.buyback, ceiling, self.model.distance)
        by_seller: dict[str, list] = {}
        winners = set()
        for trade in result.trades:
            self.model.open_trades[trade.id] = trade
            by_seller.setdefault(trade.seller, []).append((trade.id, trade.buyer, trade.kwh))
            winners |= {trade.seller, trade.buyer}
        answers = [
            self.message(
                Performative.ACCEPT_PROPOSAL, seller, Ontology.MARKET, {"price": result.price, "trades": t}
            )
            for seller, t in by_seller.items()
        ]
        losers = {o.agent for o in self.board} - winners
        answers += [
            self.message(Performative.REJECT_PROPOSAL, agent, Ontology.MARKET, {"price": result.price})
            for agent in sorted(losers)
        ]
        return result, answers
