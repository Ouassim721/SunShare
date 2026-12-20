"""Enregistreur : garde la trace de chaque pas pour les indicateurs, les graphiques et l'interface.

Tout est stocké en kWh par pas et par bâtiment ; les modules voisins (energy, grid, fairness...) en
tirent les indicateurs du §9.1.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from typing import TYPE_CHECKING

import numpy as np

from sunshare.agents.base import Flows

if TYPE_CHECKING:
    from sunshare.agents.base import StepContext
    from sunshare.core.engine import NeighborhoodEngine

FLOW_NAMES = tuple(f.name for f in fields(Flows))


@dataclass(frozen=True)
class TradeRecord:
    """Un échange exécuté (version légère pour l'historique)."""

    step: int
    seller: str
    buyer: str
    kwh: float
    price: float
    kind: str


class Recorder:
    """Séries temporelles de la simulation."""

    def __init__(self, model: NeighborhoodEngine) -> None:
        self.model = model
        steps, agents = model.total_steps, len(model.trading_agents)
        self.flows = {name: np.zeros((steps, agents)) for name in FLOW_NAMES}
        self.soc = np.full((steps, agents), np.nan)
        self.transformer_kw = np.zeros(steps)
        self.price = np.full(steps, np.nan)
        self.sold_share = np.zeros(steps)  # part de l'offre vendue, part de la demande servie
        self.bought_share = np.zeros(steps)
        self.messages = np.zeros(steps)
        self.vital_need = np.zeros(steps)
        self.vital_missing = np.zeros(steps)
        self.essential_missing = np.zeros(steps)
        self.comfort_missing = np.zeros(steps)
        self.island = np.zeros(steps, dtype=bool)
        self.trades: list[TradeRecord] = []
        self._messages_before = 0

    def record(self, ctx: StepContext) -> None:
        """Photographie le quartier à la fin du pas."""
        model, t = self.model, ctx.step
        for i, agent in enumerate(model.trading_agents):
            for name in FLOW_NAMES:
                self.flows[name][t, i] = getattr(agent.flows, name)
            if agent.battery:
                self.soc[t, i] = agent.battery.soc
        self.transformer_kw[t] = model.transformer.load_kw
        if model.clearing.price is not None:
            self.price[t] = model.clearing.price
        market, volume = model.clearing, sum(x.kwh for x in model.clearing.trades)
        no_seller = float(market.demand_kwh > 0)  # rien à vendre : un vendeur aurait trouvé preneur
        self.sold_share[t] = volume / market.supply_kwh if market.supply_kwh > 1e-6 else no_seller
        self.bought_share[t] = volume / market.demand_kwh if market.demand_kwh > 1e-6 else 0.0
        self.messages[t] = model.bus.stats.total - self._messages_before
        self._messages_before = model.bus.stats.total
        if not ctx.grid_available:
            self.island[t] = True
            states = [a.island for a in model.trading_agents]
            self.vital_need[t] = sum(s.demand["vital"] for s in states)
            self.vital_missing[t] = sum(s.missing["vital"] for s in states)
            self.essential_missing[t] = sum(s.missing["essentiel"] for s in states)
            self.comfort_missing[t] = sum(s.missing["confort"] for s in states)
        for trade in model.trades:
            if trade.delivered_kwh > 1e-6:
                self.trades.append(
                    TradeRecord(t, trade.seller, trade.buyer, trade.delivered_kwh, trade.price, trade.kind)
                )

    @property
    def days(self) -> float:
        """Durée simulée, en jours."""
        return max(self.model.t / self.model.clock.steps_per_day, 1e-9)

    def per_day(self, flow: str) -> float:
        """Énergie moyenne par jour d'un flux du quartier (kWh/j)."""
        return self.total(flow) / self.days

    def total(self, name: str) -> float:
        """Somme d'un flux sur toute la simulation et tout le quartier (kWh)."""
        return float(self.flows[name].sum())
