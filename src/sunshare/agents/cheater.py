"""CheaterAgent : maison malveillante (F10).

Crée P6 — triche :
(a) « non_livraison » : promet plus d'énergie qu'elle n'en a, encaisse et ne livre pas ;
(b) « faux_surplus »  : annonce un énorme surplus pour faire chuter le prix, puis se rétracte.
[Cours SMA — rupture d'engagement et perte de confiance]
"""

from __future__ import annotations

from sunshare.agents.base import StepContext
from sunshare.agents.house import HouseAgent
from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.core.clock import in_window


class CheaterAgent(HouseAgent):
    """Agent cognitif malveillant : il connaît les règles et cherche à les détourner."""

    def __init__(self, model, spec, index, kind: str) -> None:
        super().__init__(model, spec, index)
        self.cheat_kind = kind

    def compute_position(self, ctx: StepContext) -> None:
        super().compute_position(ctx)
        cfg = self.model.settings.cheaters
        day_start = self.model.settings.simulation.day_start_hour
        if in_window(ctx.hour, [cfg.start_hour, day_start]):
            factor = 3.0 if self.cheat_kind == "faux_surplus" else 1.0
            self.position.phantom = factor * cfg.phantom_kw * ctx.dt_h

    def selling_price(self, ctx: StepContext) -> float:
        """Casse les prix pour être sûr d'être choisi."""
        return ctx.buyback if self.position.phantom > 0 else super().selling_price(ctx)

    def on_marche_accept_proposal(self, message: ACLMessage) -> list[ACLMessage]:
        bluffing = self.cheat_kind == "faux_surplus" and self.position.phantom > 0
        if not bluffing or "trades" not in message.content:
            return super().on_marche_accept_proposal(message)  # s'engage... sans intention de livrer
        return [  # le prix a déjà chuté : il se rétracte
            self.message(Performative.CANCEL, buyer, Ontology.MARKET, {"trade": number})
            for number, buyer, _ in message.content["trades"]
        ]
