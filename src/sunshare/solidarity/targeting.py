"""Qui aider, et combien ? L'aide suit l'effort réel, pas une liste fixe (P4, ADR-021).

L'effort est la part du revenu dépensée en électricité. Chaque foyer le calcule CHEZ LUI, à partir de la tranche
de revenu qu'il a déclarée, et n'envoie que ce pourcentage arrondi : ni sa facture, ni son revenu.

Quatre règles publiques, identiques pour tous [Cours SMA — négociation coopérative] :
- au-dessus du seuil d'effort, un foyer peut demander ; en dessous, il contribue ;
- chacun utilise d'abord sa propre batterie : sinon l'aide, moins chère que l'usure, récompenserait la passivité ;
- le poids d'une demande est l'effort dépassé, divisé par la tranche de revenu : 1 DH soulage plus un petit budget ;
- la batterie commune sert d'abord les foyers modestes : les autres n'y ont droit que pour une part de leur besoin.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sunshare.market.orders import EPSILON

if TYPE_CHECKING:
    from sunshare.agents.house import HouseAgent
    from sunshare.core.config import Settings


def needs_help(house: HouseAgent) -> bool:
    """Ce foyer a-t-il droit à l'aide en ce moment ?"""
    threshold = house.model.settings.solidarity.effort_threshold_pct
    if threshold is None:  # version 1 : liste fixe
        return house.spec.priority
    return house.spec.is_household and house.effort_pct() > threshold


def request_kwh(house: HouseAgent, dt_h: float) -> float:
    """Énergie demandée au guichet : le besoin que la batterie du foyer ne peut pas couvrir elle-même."""
    need = house.position.deficit
    if house.model.settings.solidarity.effort_threshold_pct is None or not house.battery:
        return need
    spare = house.battery.max_discharge(dt_h, house.soc_floor) - (house.load_kwh - house.pv_kwh - need)
    return max(0.0, need - max(0.0, spare))


def request_weight(effort_pct: float, income: str, settings: Settings) -> float:
    """Poids d'une demande : effort au-delà du seuil, rapporté à la tranche de revenu."""
    threshold = settings.solidarity.effort_threshold_pct
    if threshold is None:
        return 1.0
    brackets = settings.households
    relative_income = brackets[income].monthly_income_dh / brackets["modeste"].monthly_income_dh
    return max(EPSILON, effort_pct - threshold) / relative_income


def share_by_weight(kwh: float, needs: dict[str, float], weights: dict[str, float]) -> dict[str, float]:
    """Partage au prorata de besoin x poids, sans jamais donner plus que le besoin."""
    shares, left = {}, kwh
    waiting = {b: need for b, need in needs.items() if need > EPSILON}
    while waiting and left > EPSILON:
        total = sum(need * weights[b] for b, need in waiting.items())
        wanted = {b: left * need * weights[b] / total for b, need in waiting.items()}
        full = [b for b in waiting if wanted[b] >= waiting[b] - EPSILON]
        if not full:
            return shares | wanted
        for b in full:  # servis en entier : ce qui dépasse est repartagé entre les autres
            shares[b] = waiting.pop(b)
            left -= shares[b]
    return shares
