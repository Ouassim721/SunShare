"""Transport des messages : une interface, deux implémentations (F13).

- `LocalBus` (ici) : en mémoire, rapide et déterministe ; utilisé pour les campagnes Ray.
- `SpadeBus` (spade_bus.py) : vrais agents SPADE sur XMPP ; utilisé pour la démonstration.

La LOGIQUE des agents est identique : chacun fournit une fonction `handle(message) -> réponses`.
Seul le facteur change.

[Cours SMA — synchronisation] Une négociation se déroule par phases : on envoie, puis on attend que
le réseau soit calme (`drain`) avec un délai borné. Un message perdu ne bloque donc jamais le
quartier : l'agent sans réponse applique son comportement de repli.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from collections.abc import Callable, Iterable

from sunshare.communication.acl import BROADCAST, ACLMessage, MessageStats
from sunshare.communication.network import ImperfectNetwork
from sunshare.trust.signatures import KeyRing

Handler = Callable[[ACLMessage], list[ACLMessage]]


class MessageBus(ABC):
    """Interface commune des transports."""

    def __init__(self, network: ImperfectNetwork, keys: KeyRing | None = None, history: int = 4000) -> None:
        self.network = network
        self.keys = keys  # si présent, tout message est signé puis vérifié (P6)
        self.handlers: dict[str, Handler] = {}
        self.stats = MessageStats()
        self.history: deque[ACLMessage] = deque(maxlen=history)  # pour l'inspecteur de messages
        self.step = 0

    def register(self, agent_id: str, handler: Handler) -> None:
        """Inscrit un agent à l'annuaire."""
        self.handlers[agent_id] = handler

    def send(self, message: ACLMessage) -> None:
        """Signe puis expédie un message ; `*` l'envoie à tous les autres agents."""
        if message.receiver == BROADCAST:
            for receiver in self.handlers:
                if receiver != message.sender:
                    copy = ACLMessage(
                        message.performative, message.sender, receiver, message.content,
                        message.ontology, message.conversation_id,
                    )  # fmt: skip
                    self.send(copy)
            return
        message.step = self.step
        if self.keys and not message.signature:
            message.signature = self.keys.sign(message)
        self.stats.count(message)
        self.history.append(message)
        if not self.network.delivers():
            self.stats.lost += 1
            return
        self._transport(message)

    def send_all(self, messages: Iterable[ACLMessage]) -> None:
        for message in messages:
            self.send(message)

    def dispatch(self, message: ACLMessage) -> None:
        """Remet le message à son destinataire et expédie ses réponses."""
        handler = self.handlers.get(message.receiver)
        if handler is None:
            return
        if self.keys and not self.keys.verify(message):
            self.stats.rejected += 1  # usurpation détectée : le message est ignoré
            return
        self.send_all(handler(message))

    @abstractmethod
    def _transport(self, message: ACLMessage) -> None:
        """Achemine réellement le message."""

    @abstractmethod
    def drain(self) -> None:
        """Attend que tous les messages en vol aient été traités (délai borné)."""

    def close(self) -> None:  # noqa: B027 (facultatif : rien à fermer en mémoire)
        """Libère les ressources du transport."""


class LocalBus(MessageBus):
    """Transport en mémoire : une simple file d'attente, traitée dans l'ordre d'arrivée."""

    def __init__(self, network: ImperfectNetwork, keys: KeyRing | None = None, history: int = 4000) -> None:
        super().__init__(network, keys, history)
        self._queue: deque[ACLMessage] = deque()

    def _transport(self, message: ACLMessage) -> None:
        self._queue.append(message)

    def drain(self) -> None:
        while self._queue:
            self.dispatch(self._queue.popleft())
