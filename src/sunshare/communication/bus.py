"""Transport des messages : une interface, deux implémentations (F13).

- `LocalBus` (ici) : en mémoire, rapide et déterministe ; utilisé pour les campagnes Ray.
- `SpadeBus` (spade_bus.py) : vrais agents SPADE sur XMPP ; utilisé pour la démonstration.

La LOGIQUE des agents est identique : chacun fournit une fonction `receive(message)`, qui réagit et répond.
Seul le facteur change.

[Cours SMA — synchronisation] Une négociation se déroule par phases : on envoie, puis on attend que
le réseau soit calme (`drain`) avec un délai borné. Un message perdu ne bloque donc jamais le
quartier : l'agent sans réponse applique son comportement de repli.

[Cours Architectures — tolérance aux pannes] Avant ce repli, le transport essaie de réparer (P9, A21) :
le destinataire accuse réception ; sans accusé, l'émetteur renvoie, un nombre borné de fois. L'accusé
peut se perdre lui aussi : le même message arrive alors deux fois, et le second est ignoré. L'agent, lui,
ne voit rien : la relance est l'affaire du transport, pas de la négociation.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from collections.abc import Callable

from sunshare.communication.acl import BROADCAST, ACLMessage, MessageStats
from sunshare.communication.network import ImperfectNetwork
from sunshare.trust.signatures import KeyRing

Handler = Callable[[ACLMessage], None]


class MessageBus(ABC):
    """Interface commune des transports."""

    def __init__(self, network: ImperfectNetwork, keys: KeyRing | None = None, history: int = 4000) -> None:
        self.network = network
        self.keys = keys  # si présent, toute signature est vérifiée à la réception (P6)
        self.handlers: dict[str, Handler] = {}
        self.stats = MessageStats()
        self.history: deque[ACLMessage] = deque(maxlen=history)  # pour l'inspecteur de messages
        self.step = 0
        self._received: set[tuple[str, str]] = set()  # messages déjà traités, pour ignorer les doublons

    def register(self, agent_id: str, handler: Handler) -> None:
        """Inscrit un agent à l'annuaire."""
        self.handlers[agent_id] = handler

    def unfold(self, message: ACLMessage) -> list[ACLMessage]:
        """Un message par destinataire : `*` désigne tous les agents inscrits sauf l'émetteur."""
        if message.receiver != BROADCAST:
            return [message]
        return [
            ACLMessage(
                message.performative, message.sender, receiver, message.content,
                message.ontology, message.conversation_id,
            )
            for receiver in self.handlers
            if receiver != message.sender
        ]  # fmt: skip

    def send(self, message: ACLMessage) -> None:
        """Expédie un message déjà signé par son émetteur (voir `SunAgent.send`).

        Le bus ne signe jamais : il ne sait pas qui l'appelle, il validerait donc une usurpation.
        """
        message.step = self.step
        self.stats.count(message)
        self.history.append(message)
        arrived = False
        for attempt in range(1 + self.network.retries):
            self.stats.resent += attempt > 0
            if self.network.delivers():
                arrived = True
                self._transport(message)
                if not self.network.retries:
                    break
                self.stats.acknowledged += 1
                if self.network.delivers():  # l'accusé est arrivé : inutile de renvoyer
                    break
        self.stats.lost += not arrived

    def dispatch(self, message: ACLMessage) -> None:
        """Remet le message à son destinataire, si la signature est bien celle de l'émetteur annoncé."""
        handler = self.handlers.get(message.receiver)
        if handler is None:
            return
        if self.keys and not self.keys.verify(message):
            self.stats.rejected += 1  # usurpation détectée : le message est ignoré
            return
        key = (message.sender, message.reply_with)
        if key in self._received:
            self.stats.duplicates += 1  # l'accusé s'était perdu : ce message a déjà été traité
            return
        self._received.add(key)
        handler(message)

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
