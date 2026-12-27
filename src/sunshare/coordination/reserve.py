"""Réserve d'une maison : garder de quoi passer ses propres heures chères (A18 ; P2, P7).

La politique de batterie dit « vends » ou « utilise » sans regarder la prévision. Ici, la maison vérifie qu'il lui en
restera assez pour ses heures les plus chères. Combien garder ? Ce que dit la prévision, ou le haut de sa fourchette à
90 % : la réserve grandit alors avec l'incertitude. [Cours SMA — agent cognitif : croyances incertaines]
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from sunshare.agents.base import Action, StepContext, StorageDecision
from sunshare.market.orders import EPSILON

if TYPE_CHECKING:
    from sunshare.agents.house import HouseAgent


def reserved_kwh(house: HouseAgent, ctx: StepContext, action: Action) -> float:
    """Énergie à garder pour les heures plus chères à venir, jusqu'au prochain soleil.

    Vendre rapporte moins que d'éviter un achat au même tarif : avant une vente, on garde aussi les heures AU MÊME prix.
    """
    model, battery = house.model, house.battery
    horizon = min(model.clock.steps_per_day, model.total_steps - ctx.step)
    load, pv = model.forecaster.house(house.index, ctx.step, horizon)
    need = (load + model.planned_flex_kw(house, ctx.step, horizon) - pv) * ctx.dt_h
    sunny = np.flatnonzero(need[1:] < -0.05)
    end = int(sunny[0]) + 1 if len(sunny) else horizon
    prices = model.retail_by_step[ctx.step : ctx.step + end]
    dear = np.flatnonzero(prices[1:] > prices[0] + EPSILON if action is Action.DISCHARGE else prices[1:] >= prices[0] - EPSILON) + 1  # fmt: skip
    if not len(dear):
        return 0.0
    kept = float(np.clip(need[dear], 0, battery.power_kw * ctx.dt_h).sum())
    if model.settings.storage.reserve == "fourchette":
        kept += model.forecaster.margin_kwh(house.index, ctx.step, int(np.ceil(len(dear) * ctx.dt_h)))
    return kept


def hold_back(house: HouseAgent, ctx: StepContext, decision: StorageDecision) -> StorageDecision:
    """Limite une vente ou une décharge pour ne pas entamer la réserve (sans effet avec le réglage « aucune »)."""
    if house.model.settings.storage.reserve == "aucune" or decision.action not in (
        Action.SELL,
        Action.DISCHARGE,
    ):
        return decision
    stored = house.battery.max_discharge(ctx.dt_h * 1000)  # toute l'énergie utile, sans limite de puissance
    free = min(decision.limit_kwh, stored - reserved_kwh(house, ctx, decision.action))
    if decision.action is Action.SELL:  # mes propres besoins de maintenant passent avant la vente
        free = max(free, house.load_kwh - house.pv_kwh)
    if free <= EPSILON:
        return StorageDecision(Action.WAIT, reason="je garde ma batterie pour des heures plus chères")
    return StorageDecision(decision.action, free, decision.from_grid, decision.reason)
