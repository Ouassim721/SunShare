"""ConsumerAgent : foyer ou service sans panneaux ni batterie (F4).

Profite de P1 (il achète le soleil des voisins moins cher qu'au réseau) et subit P4 (sans solidarité,
il gagne moins que les foyers équipés). [Cours SMA — agent cognitif léger]
"""

from __future__ import annotations

from sunshare.agents.base import StepContext, StorageDecision
from sunshare.agents.house import HouseAgent
from sunshare.market.orders import EPSILON, Order


class ConsumerAgent(HouseAgent):
    """Acheteur seulement : il formule des offres d'achat et décale ses appareils."""

    def decide_storage(self, ctx: StepContext) -> None:
        self.decision = StorageDecision(reason="pas de batterie")

    def make_orders(self, ctx: StepContext) -> list[Order]:
        if self.position.deficit <= EPSILON:
            return []
        discount = self.model.settings.market.bid_discount * self.spec.patience
        return [Order(self.id, "achat", self.position.deficit, ctx.retail * (1 - discount), "charge")]
