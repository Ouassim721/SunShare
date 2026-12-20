"""Prix social : une part du surplus est réservée aux foyers prioritaires à prix réduit (P4).

Le producteur touche moins qu'au marché, mais plus que le rachat réglementé : l'incitation à
installer des panneaux est préservée (compromis mesuré par l'indicateur « gain des producteurs »).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sunshare.agents.house import HouseAgent


def social_kwh(house: HouseAgent, quota: float) -> float:
    """Énergie (kWh) qu'un producteur réserve au prix social : un quota de son surplus."""
    return quota * house.position.surplus
