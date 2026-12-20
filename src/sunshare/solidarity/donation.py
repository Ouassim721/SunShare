"""Don solaire : les maisons volontaires donnent une part de leur surplus (P4).

[Cours SMA — négociation COOPÉRATIVE] Contrairement au marché, l'objectif est commun : que personne
ne soit laissé de côté. Le don est volontaire (préférence de l'habitant), jamais imposé (§11.2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sunshare.agents.house import HouseAgent


def donation_kwh(house: HouseAgent, share: float) -> float:
    """Énergie offerte (kWh) par une maison volontaire : une part de son surplus solaire."""
    return share * house.position.surplus if house.spec.donor else 0.0
