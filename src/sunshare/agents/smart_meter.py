"""SmartMeterAgent : les compteurs intelligents, témoins neutres des échanges (F10).

Résout P6 — triche : il compare l'énergie PROMISE (COMMIT) à l'énergie LIVRÉE, met à jour la
réputation du vendeur et prévient l'acheteur lésé. [Cours SMA — engagement, rupture de confiance]
"""

from __future__ import annotations

from sunshare.agents.base import StepContext, SunAgent
from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.trust.verification import settle_payments, verify_deliveries


class SmartMeterAgent(SunAgent):
    """Agent réactif de vérification : mesure, compare, signale."""

    def __init__(self, model) -> None:
        super().__init__(model, "compteur", "Compteurs intelligents")

    def verify(self, ctx: StepContext) -> list[ACLMessage]:
        """Vérifie les engagements du pas et règle les paiements ; renvoie les signalements."""
        model = self.model
        settle_payments(model, ctx)
        messages = []
        for report in verify_deliveries(model.trades, model.cancelled_trades, model.settings.trust.tolerance):
            if not model.settings.trust.enabled:
                continue
            excluded = model.trust.update(report.seller, report.ratio, ctx.step)
            if not report.honest:
                content = {"vendeur": report.seller, "promis": report.promised, "livre": report.delivered}
                for buyer in report.buyers:
                    messages.append(self.message(Performative.FAILURE, buyer, Ontology.TRUST, content))
            if excluded:
                name = model.label_of(report.seller)
                model.events.add(
                    ctx.step,
                    "tricheur",
                    f"{name} est écartée du marché : réputation trop basse",
                    report.seller,
                )
        return messages
