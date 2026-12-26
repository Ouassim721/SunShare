"""Messages FIPA-ACL échangés par les agents (F13).

[Cours SMA — actes de langage] Un message ne transporte pas seulement une donnée : son
PERFORMATIF exprime l'INTENTION de l'émetteur (« je propose », « j'accepte », « je m'engage »).
Un agent n'agit jamais directement sur un autre agent : il lui envoie un message.
"""

from __future__ import annotations

import itertools
import json
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Performative(StrEnum):
    """Actes de langage utilisés dans SunShare (norme FIPA-ACL, plus COMMIT vu en cours)."""

    CFP = "CFP"  # appel à propositions (Contract Net)
    PROPOSE = "PROPOSE"  # offre chiffrée
    ACCEPT_PROPOSAL = "ACCEPT_PROPOSAL"
    REJECT_PROPOSAL = "REJECT_PROPOSAL"
    REQUEST = "REQUEST"  # demande d'action
    AGREE = "AGREE"
    REFUSE = "REFUSE"
    INFORM = "INFORM"  # l'émetteur croit que c'est vrai et le fait savoir
    QUERY_IF = "QUERY_IF"
    CANCEL = "CANCEL"
    FAILURE = "FAILURE"  # engagement non tenu
    COMMIT = "COMMIT"  # engagement ferme : le rompre coûte de la réputation (P6)


class Ontology(StrEnum):
    """Vocabulaire partagé : de quoi parle le message ?"""

    MARKET = "marche"
    FLEXIBILITY = "flexibilite"
    SOLIDARITY = "solidarite"
    ISLANDING = "ilotage"
    TRUST = "confiance"
    TAKEOVER = "releve"  # élection d'un remplaçant quand un service commun tombe
    RAW_DATA = "donnees-brutes"  # courbes de charge : compté par l'indicateur de vie privée (P5)
    FEDERATED = "apprentissage-federe"


# Adresse spéciale : tous les agents inscrits sauf l'émetteur.
BROADCAST = "*"

_message_ids = itertools.count(1)


@dataclass
class ACLMessage:
    """Structure d'un message : les champs du langage de communication vus en cours."""

    performative: Performative
    sender: str
    receiver: str
    content: dict[str, Any]
    ontology: Ontology
    conversation_id: str
    reply_with: str = ""
    in_reply_to: str = ""
    signature: str = ""
    step: int = 0  # pas de simulation, ajouté par le bus

    def __post_init__(self) -> None:
        if not self.reply_with:
            self.reply_with = f"m{next(_message_ids)}"

    def reply(self, performative: Performative, content: dict[str, Any] | None = None) -> ACLMessage:
        """Prépare la réponse : mêmes conversation et ontologie, émetteur et récepteur échangés."""
        return ACLMessage(
            performative=performative,
            sender=self.receiver,
            receiver=self.sender,
            content=content or {},
            ontology=self.ontology,
            conversation_id=self.conversation_id,
            in_reply_to=self.reply_with,
        )

    def signed_text(self) -> str:
        """Texte couvert par la signature HMAC : qui dit quoi à qui."""
        body = json.dumps(self.content, sort_keys=True, default=float)
        return "|".join([self.performative, self.sender, self.receiver, self.conversation_id, body])

    def to_dict(self) -> dict[str, Any]:
        """Version JSON, utilisée par XMPP et par l'inspecteur de messages de l'interface."""
        return {
            "performative": str(self.performative),
            "sender": self.sender,
            "receiver": self.receiver,
            "content": self.content,
            "ontology": str(self.ontology),
            "conversation_id": self.conversation_id,
            "reply_with": self.reply_with,
            "in_reply_to": self.in_reply_to,
            "signature": self.signature,
            "step": self.step,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ACLMessage:
        """Reconstruit un message reçu par XMPP."""
        values = dict(data)
        values["performative"] = Performative(values["performative"])
        values["ontology"] = Ontology(values["ontology"])
        return cls(**values)


@dataclass
class MessageStats:
    """Compteurs de communication : mesure de P9 (coût) et de P5 (données brutes sorties)."""

    total: int = 0
    lost: int = 0  # jamais arrivés, même après relance
    resent: int = 0  # relances, en plus du total
    acknowledged: int = 0  # accusés de réception envoyés, en plus du total
    duplicates: int = 0  # reçus deux fois, traités une seule
    rejected: int = 0  # signature invalide
    by_performative: dict[str, int] = field(default_factory=dict)
    by_ontology: dict[str, int] = field(default_factory=dict)
    raw_values: int = 0  # nombre de valeurs brutes (courbes) sorties des maisons

    def count(self, message: ACLMessage) -> None:
        self.total += 1
        name, topic = str(message.performative), str(message.ontology)
        self.by_performative[name] = self.by_performative.get(name, 0) + 1
        self.by_ontology[topic] = self.by_ontology.get(topic, 0) + 1
        if message.ontology is Ontology.RAW_DATA:
            self.raw_values += int(message.content.get("values", 1))
