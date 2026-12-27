"""SmartMeterAgent : les compteurs intelligents, témoins neutres des échanges (F10).

Résout P6 — triche : il compare l'énergie PROMISE (COMMIT) à l'énergie LIVRÉE, met à jour la
réputation du vendeur et prévient l'acheteur lésé. [Cours SMA — engagement, rupture de confiance]
"""

from __future__ import annotations

from dataclasses import dataclass

from sunshare.agents.base import StepContext, SunAgent
from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.core.seeds import rng_for
from sunshare.trust.verification import settle_payments, verify_deliveries


@dataclass(frozen=True)
class Reading:
    """Une lecture : ce qu'un vendeur avait promis à ce pas, et la part que le compteur a vue passer."""

    step: int
    seller: str
    promised_kwh: float
    ratio: float


class SmartMeterAgent(SunAgent):
    """Agent réactif de vérification : mesure, compare, signale."""

    def __init__(self, model) -> None:
        super().__init__(model, "compteur", "Compteurs intelligents")
        self.readings: list[Reading] = []  # journal du jour, lu par le détecteur d'anomalies (A19)
        self._rng = rng_for(model.settings.simulation.seed, "compteurs")

    def _read(self, ratio: float) -> float:
        """Un compteur réel se trompe un peu (réglage `meter_error`) ; il ne peut pas voir plus que 100 %."""
        error = self.model.settings.trust.meter_error
        return ratio if error == 0 else min(1.0, max(0.0, ratio * (1 + self._rng.normal(0, error))))

    def verify(self, ctx: StepContext) -> list[ACLMessage]:
        """Vérifie les engagements du pas et règle les paiements ; renvoie les signalements."""
        model = self.model
        settle_payments(model, ctx)
        messages = []
        for report in verify_deliveries(model.trades, model.cancelled_trades, model.settings.trust.tolerance):
            if not model.settings.trust.enabled:
                continue
            seen = self._read(report.ratio)
            self.readings.append(Reading(ctx.step, report.seller, report.promised, seen))
            excluded = model.trust.update(report.seller, seen, ctx.step)
            if seen < 1 - report.tolerance:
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
