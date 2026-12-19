"""Journal des événements marquants d'une simulation (surcharge, tricheur exclu, blackout...).

Sert à l'interface (bandeau d'alertes sobre) et aux rapports : un événement est une phrase courte.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Event:
    """Un fait marquant, daté en pas de simulation."""

    step: int
    kind: str  # surcharge | flexibilite | tricheur | blackout | solidarite | info
    text: str
    building: str | None = None


@dataclass
class EventLog:
    """Liste ordonnée d'événements."""

    events: list[Event] = field(default_factory=list)

    def add(self, step: int, kind: str, text: str, building: str | None = None) -> None:
        self.events.append(Event(step, kind, text, building))

    def since(self, step: int) -> list[dict]:
        """Événements survenus à partir du pas donné, prêts pour le JSON."""
        return [asdict(e) for e in self.events if e.step >= step]
