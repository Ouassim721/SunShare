"""GridAgent : le réseau national vu par le quartier (P8).

[Cours SMA — agent réactif] Il annonce simplement sa disponibilité ; c'est son absence qui oblige le
quartier à devenir autonome.
"""

from __future__ import annotations

from sunshare.agents.base import SunAgent
from sunshare.communication.acl import BROADCAST, ACLMessage, Ontology, Performative


class GridAgent(SunAgent):
    """Informe les agents d'une coupure ou d'un retour du courant."""

    def announce(self, available: bool) -> ACLMessage:
        content = {"disponible": available}
        return self.message(Performative.INFORM, BROADCAST, Ontology.ISLANDING, content, "etat-reseau")
