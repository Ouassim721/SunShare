"""Politiques de batterie B0, B1 et B2 (F6). La politique apprise B3 est dans `learning/rl/policy.py`.

Résout P2 — pointe du soir : l'énergie de midi est restituée le soir.
Chaque politique répond à la même question : charger, décharger, vendre ou attendre ?
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

import numpy as np

from sunshare.agents.base import Action, StepContext, StorageDecision
from sunshare.market.orders import EPSILON

if TYPE_CHECKING:
    from sunshare.agents.house import HouseAgent


class StoragePolicy(Protocol):
    """Interface d'une politique : état de la maison -> action (une politique pi(s) du cours MDP)."""

    def decide(self, house: HouseAgent, ctx: StepContext) -> StorageDecision: ...


class SimpleRule:
    """B0 — Règle simple : charger s'il y a du surplus, décharger s'il en manque."""

    def decide(self, house: HouseAgent, ctx: StepContext) -> StorageDecision:
        if house.pv_kwh > house.load_kwh:
            return StorageDecision(Action.CHARGE, reason="il y a du soleil en trop")
        return StorageDecision(Action.DISCHARGE, reason="je consomme plus que je ne produis")


class ScheduleRule:
    """B1 — Règle horaire : décharger aux heures de pointe, recharger quand le tarif est bas.

    Avec `grid_charge`, toutes les batteries se rechargent à 22 h pile : c'est l'un des deux moteurs
    de l'effet rebond (P3). On s'arrête à moitié pour garder de la place pour le soleil.
    """

    GRID_TARGET_SOC = 0.5

    def __init__(self, grid_charge: bool) -> None:
        self.grid_charge = grid_charge

    def decide(self, house: HouseAgent, ctx: StepContext) -> StorageDecision:
        battery = house.battery
        if ctx.period == "pointe":
            return StorageDecision(Action.SELL, reason="c'est l'heure de pointe")
        if house.pv_kwh > house.load_kwh:
            return StorageDecision(Action.CHARGE, reason="il y a du soleil en trop")
        if self.grid_charge and ctx.period == "creuse" and battery.soc < self.GRID_TARGET_SOC:
            room = (self.GRID_TARGET_SOC - battery.soc) * battery.capacity_kwh / battery.one_way_efficiency
            return StorageDecision(Action.CHARGE, room, from_grid=True, reason="le tarif est réduit")
        return StorageDecision(Action.WAIT, reason="j'attends la pointe du soir")


class PredictiveRule:
    """B2 — Prédictive : réserve l'énergie stockée aux heures les plus chères à venir (F8).

    Avec les prévisions, la maison estime ses besoins jusqu'au prochain soleil, les classe du plus
    cher au moins cher, et leur attribue l'énergie disponible. Si maintenant fait partie des heures
    servies, elle décharge. S'il reste de l'énergie à la pointe, elle la vend à ses voisins.
    """

    def decide(self, house: HouseAgent, ctx: StepContext) -> StorageDecision:
        model, battery = house.model, house.battery
        if house.pv_kwh > house.load_kwh + EPSILON:
            return StorageDecision(Action.CHARGE, reason="je garde mon soleil pour ce soir")
        stored = battery.max_discharge(ctx.dt_h * 1000)  # toute l'énergie utile, sans limite de puissance
        if stored <= EPSILON:
            return StorageDecision(Action.WAIT, reason="batterie vide")

        horizon = min(model.clock.steps_per_day, model.total_steps - ctx.step)
        load, pv = model.forecaster.house(house.index, ctx.step, horizon)
        load = load + model.planned_flex_kw(house, ctx.step, horizon)
        need = (load - pv) * ctx.dt_h
        need[0] = house.load_kwh - house.pv_kwh  # maintenant, on mesure au lieu de prévoir
        sunny = np.flatnonzero(need < -0.05)
        if len(sunny):
            need = need[: sunny[0]]  # au-delà, la batterie se rechargera
        need = np.clip(need, 0, battery.power_kw * ctx.dt_h)
        prices = model.retail_by_step[ctx.step : ctx.step + len(need)]
        # Besoins strictement prioritaires sur « maintenant » : ceux qui évitent un prix plus élevé.
        reserved = float(need[1:][prices[1:] > prices[0] + 1e-9].sum())
        available_now = stored - reserved
        if available_now <= EPSILON:
            return StorageDecision(Action.WAIT, reason="je réserve ma batterie aux heures plus chères")
        wear = model.settings.battery.wear_cost
        if prices[0] <= wear:
            return StorageDecision(Action.WAIT, reason="le prix ne couvre pas l'usure")
        if ctx.period == "pointe" and stored > float(need.sum()) + EPSILON:
            spare = stored - float(need[1:].sum())
            return StorageDecision(Action.SELL, spare, reason="il me reste de l'énergie pour mes voisins")
        return StorageDecision(
            Action.DISCHARGE, available_now, reason="c'est l'une des heures les plus chères"
        )


def make_storage_policy(name: str, grid_charge: bool) -> StoragePolicy:
    """Fabrique la politique demandée par la configuration."""
    if name == "B1":
        return ScheduleRule(grid_charge)
    if name == "B2":
        return PredictiveRule()
    if name in ("B3", "B3-PD"):
        from sunshare.learning.rl.policy import LearnedPolicy

        return LearnedPolicy(name) if LearnedPolicy.available(name) else PredictiveRule()
    return SimpleRule()  # B0 ou « aucune » ; « centralise » passe par l'agrégateur (voir le moteur)
