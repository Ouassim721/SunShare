"""Batterie communautaire solidaire : midi pour tous, le soir pour ceux qui en ont besoin (P4).

Les dons non utilisés à midi (les foyers prioritaires consomment peu à cette heure) sont stockés
gratuitement, puis restitués le soir, les foyers prioritaires d'abord, au prix social.
"""

from __future__ import annotations

from sunshare.agents.community_battery import CommunityBatteryAgent


def battery_support_kwh(battery: CommunityBatteryAgent) -> float:
    """Énergie (kWh) que la batterie peut consacrer aux foyers prioritaires pendant ce pas."""
    return battery.position.battery_offer


def learn_priority_need(battery: CommunityBatteryAgent, need_kwh: float) -> None:
    """Met à jour le besoin moyen des foyers prioritaires (moyenne mobile), pour bien réserver."""
    battery.priority_need_kwh += 0.1 * (need_kwh - battery.priority_need_kwh)
