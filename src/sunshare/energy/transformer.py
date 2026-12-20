"""Transformateur du quartier : la contrainte physique au cœur de P3 (effet rebond).

Objet physique : il mesure. L'AGENT qui négocie est dans `agents/transformer_agent.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Transformer:
    """Transformateur : puissance échangée avec le réseau national, en kW."""

    capacity_kw: float
    history_kw: list[float] = field(default_factory=list)  # > 0 : le quartier importe ; < 0 : il exporte

    def record(self, net_kw: float) -> None:
        self.history_kw.append(net_kw)

    @property
    def load_kw(self) -> float:
        return self.history_kw[-1] if self.history_kw else 0.0

    @property
    def ratio(self) -> float:
        """Taux de charge (1 = pleine capacité), dans un sens ou dans l'autre."""
        return abs(self.load_kw) / self.capacity_kw

    @property
    def overloaded(self) -> bool:
        return self.ratio > 1.0 + 1e-9
