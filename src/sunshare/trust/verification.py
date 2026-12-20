"""Vérification des engagements et paiements (P6).

Sans défense, l'acheteur paie ce qui était PROMIS. Avec les compteurs, il ne paie que ce qui est
LIVRÉ, et le vendeur défaillant verse une pénalité.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from sunshare.market.orders import Trade

if TYPE_CHECKING:
    from sunshare.agents.base import StepContext
    from sunshare.core.engine import NeighborhoodEngine


@dataclass
class DeliveryReport:
    """Bilan d'un vendeur sur un pas : promis, livré, et à qui."""

    seller: str
    promised: float = 0.0
    delivered: float = 0.0
    buyers: list[str] = field(default_factory=list)
    tolerance: float = 0.02

    @property
    def ratio(self) -> float:
        return self.delivered / self.promised if self.promised > 0 else 1.0

    @property
    def honest(self) -> bool:
        return self.ratio >= 1 - self.tolerance


def verify_deliveries(trades: list[Trade], cancelled: list[Trade], tolerance: float) -> list[DeliveryReport]:
    """Regroupe les échanges par vendeur. Une rétractation compte comme une non-livraison."""
    reports: dict[str, DeliveryReport] = {}
    for trade in [*trades, *cancelled]:
        report = reports.setdefault(trade.seller, DeliveryReport(trade.seller, tolerance=tolerance))
        report.promised += trade.kwh
        report.delivered += trade.delivered_kwh
        report.buyers.append(trade.buyer)
    return list(reports.values())


def settle_payments(model: NeighborhoodEngine, ctx: StepContext) -> None:
    """Règle les échanges du pas dans les comptes des deux parties (DH)."""
    protected = model.settings.trust.enabled
    for trade in model.trades:
        seller, buyer = model.energy_agents[trade.seller], model.energy_agents[trade.buyer]
        missing = trade.kwh - trade.delivered_kwh
        if missing < 1e-9:
            missing = 0.0
        paid_kwh = trade.delivered_kwh if protected else trade.kwh
        amount = paid_kwh * trade.price
        buyer.ledger.purchase_cost += amount
        seller.ledger.sale_income += amount
        if missing and not protected:
            buyer.ledger.cheat_loss += missing * trade.price  # payé pour rien
        elif missing:
            penalty = model.settings.trust.penalty_factor * missing * ctx.retail
            seller.ledger.penalties += penalty
            buyer.ledger.penalties -= penalty  # la pénalité dédommage l'acheteur
