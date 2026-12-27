"""ServiceAgent : un programme commun du quartier (carnet d'ordres, agent transformateur, guichet).

Un service peut tomber en panne. Il peut aussi être relancé chez une maison élue : voir coordination/election.py
(point fragile F4). [Cours SMA — tolérance aux pannes]
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sunshare.agents.base import EnergyAgent, SunAgent
from sunshare.communication.acl import ACLMessage, Ontology, Performative

if TYPE_CHECKING:
    from sunshare.core.engine import NeighborhoodEngine


class ServiceAgent(SunAgent):
    """Service commun : une adresse, un hôte éventuel, un mandat."""

    def __init__(
        self,
        model: NeighborhoodEngine,
        role: str,
        label: str,
        house: EnergyAgent | None = None,
        term: int = 0,
    ) -> None:
        if house:  # l'adresse change à chaque mandat : un ancien hôte réélu ne se confond pas avec le nouveau
            super().__init__(model, f"{role}-{term}-{house.id}", f"{label} ({house.label})")
        else:
            super().__init__(model, role, label)
        self.role, self.house, self.term = role, house, term
        self.alive = True
        self.rival: str | None = None  # ancien hôte à prévenir, au cas où il fonctionnerait encore

    def fail(self, step: int) -> None:
        """Panne : il ne reçoit et n'envoie plus rien. Personne n'est prévenu."""
        self._stop()
        if self.house:
            self.house.watches[self.role].unfit = True
        self.model.events.add(step, "info", f"{self.label} : en panne")

    def _stop(self) -> None:
        self.alive = False
        self.model.bus.handlers.pop(self.id, None)

    def send(self, message: ACLMessage) -> None:
        if self.alive:
            super().send(message)

    def open(self, model: NeighborhoodEngine) -> None:
        """Premier geste d'un nouvel hôte (rien par défaut)."""

    # --- Relève -------------------------------------------------------------------------------------

    def on_releve_query_if(self, message: ACLMessage) -> list[ACLMessage]:
        """« Es-tu là ? » Oui."""
        content = {"role": self.role, "host": self.id, "term": self.term}
        return [message.reply(Performative.INFORM, content)]

    def warn_rival(self) -> None:
        """Un mot par pas à l'ancien hôte, jusqu'à ce qu'il réponde : jamais deux services durablement."""
        if self.alive and self.rival:
            content = {"role": self.role, "host": self.id, "term": self.term, "new": True}
            self.send(
                self.message(
                    Performative.INFORM, self.rival, Ontology.TAKEOVER, content, f"releve-{self.role}"
                )
            )

    def on_releve_inform(self, message: ACLMessage) -> list[ACLMessage]:
        """Un mandat plus récent que le mien existe : je préviens que j'ai compris, puis je me retire."""
        if message.content["term"] <= self.term:
            return []
        self.send(message.reply(Performative.AGREE, {"role": self.role, "term": self.term, "ack": True}))
        self._stop()
        return []

    def on_releve_agree(self, message: ACLMessage) -> None:
        if message.sender == self.rival:
            self.rival = None
