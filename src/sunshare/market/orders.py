"""Objets de base du marché : ordre, échange et résultat d'une séance (P1)."""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field

EPSILON = 1e-6  # en dessous d'un millionième de kWh, on considère la quantité nulle

_trade_ids = itertools.count(1)


@dataclass
class Order:
    """Offre (vente) ou demande (achat) déposée par un agent pour le pas courant."""

    agent: str
    side: str  # vente | achat
    kwh: float
    limit_price: float  # prix minimal accepté (vente) ou maximal (achat), en DH/kWh
    purpose: str = "surplus"  # surplus | batterie (vente) ; charge | stockage (achat)


@dataclass
class Trade:
    """Échange entre deux agents. Il devient un ENGAGEMENT quand le vendeur envoie COMMIT."""

    seller: str
    buyer: str
    kwh: float  # quantité promise
    price: float  # DH/kWh
    kind: str = "p2p"  # p2p | don | social | batterie_solidaire | ilot
    id: int = field(default_factory=lambda: next(_trade_ids))
    committed: bool = False
    delivered_kwh: float = 0.0  # mesuré par le compteur après exécution

    @property
    def solidarity(self) -> bool:
        """Échange solidaire (affiché en violet) plutôt que marchand (vert)."""
        return self.kind in ("don", "social", "batterie_solidaire")


@dataclass
class Clearing:
    """Résultat d'une séance de marché."""

    price: float | None = None  # prix d'équilibre ; None si rien ne s'échange
    trades: list[Trade] = field(default_factory=list)
    supply_kwh: float = 0.0
    demand_kwh: float = 0.0

    @property
    def traded_kwh(self) -> float:
        return sum(t.kwh for t in self.trades)

    def plus(self, other: Clearing) -> Clearing:
        """Réunit deux séances du même pas ; le prix est la moyenne pondérée par l'énergie échangée."""
        if other.price is None or self.price is None:
            price = self.price if other.price is None else other.price
        else:
            mine, theirs = max(self.traded_kwh, EPSILON), max(other.traded_kwh, EPSILON)
            price = (self.price * mine + other.price * theirs) / (mine + theirs)
        supply, demand = self.supply_kwh + other.supply_kwh, self.demand_kwh + other.demand_kwh
        return Clearing(price, self.trades + other.trades, supply, demand)
