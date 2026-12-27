"""B3 — Politique apprise, utilisée par les maisons pendant la simulation (F6, P7).

La table est apprise AVANT (python -m sunshare.learning.rl.train) et chargée ici : la maison lit son
état, puis l'action recommandée. Aucun calcul lourd : une simple lecture de table.
"""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

import numpy as np

from sunshare.agents.base import Action, StepContext, StorageDecision
from sunshare.core.config import MODELS_DIR
from sunshare.learning.rl.mdp import ACTIONS, price_level, soc_level, sun_level

if TYPE_CHECKING:
    from sunshare.agents.house import HouseAgent

FILES = {"B3": "battery_policy_q_learning.npz", "B3-PD": "battery_policy_dp.npz"}
REASONS = {
    Action.CHARGE: "ma politique apprise conseille de garder ce soleil",
    Action.DISCHARGE: "ma politique apprise conseille d'utiliser la batterie maintenant",
    Action.SELL: "ma politique apprise conseille de vendre à ce prix",
    Action.WAIT: "ma politique apprise conseille d'attendre une heure plus chère",
}


@lru_cache(maxsize=4)
def load_table(name: str) -> tuple[np.ndarray, np.ndarray]:
    """(politique, états rencontrés pendant l'apprentissage)."""
    with np.load(MODELS_DIR / FILES[name]) as data:
        return data["policy"], data["known"]


class LearnedPolicy:
    """Politique pi(s) tabulaire, issue du Q-Learning (B3) ou de la programmation dynamique (B3-PD)."""

    def __init__(self, name: str = "B3") -> None:
        self.policy, self.known = load_table(name)

    @classmethod
    def available(cls, name: str = "B3") -> bool:
        return (MODELS_DIR / FILES[name]).exists()

    def decide(self, house: HouseAgent, ctx: StepContext) -> StorageDecision:
        """Lit l'état (S), renvoie l'action (A) de la table."""
        battery, levels = house.battery, self.policy.shape[0]
        sun = house.pv_kwh / ctx.dt_h / house.spec.pv_kwp if house.spec.pv_kwp > 0 else 0.0
        state = (
            int(soc_level(battery.soc, levels)),
            int(ctx.hour),
            int(sun_level(sun)),
            int(price_level(house.model.last_price)),
        )
        if self.policy.ndim > len(state):  # table d'essai qui lit aussi le bulletin météo (ADR-020)
            outlook = house.model.forecaster.outlook_kwh_per_kwp[ctx.step]
            state = (*state, int(np.searchsorted(house.model.settings.rl.outlook_edges, outlook)))
        if not self.known[state]:  # état jamais rencontré : règle simple, sans risque
            action = Action.CHARGE if house.pv_kwh > house.load_kwh else Action.DISCHARGE
            return StorageDecision(action, reason="situation nouvelle : règle simple")
        action = ACTIONS[int(self.policy[state])]
        return StorageDecision(action, reason=REASONS[action])
