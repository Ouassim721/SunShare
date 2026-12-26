"""AggregatorAgent : le chef central des configurations C3 et C3R (M1).

[Cours Architectures — client-serveur] Il reçoit les données brutes de toutes les maisons, optimise,
puis leur envoie des consignes. Deux versions (ADR-018) :
- C3, limite théorique : il connaît la journée à venir ; un seul plan suffit ;
- C3R, concurrent réaliste : il prévoit, replanifie chaque heure et corrige à chaque quart d'heure.
Les deux montrent les deux défauts d'un chef unique : la vie privée (P5) et le point unique de défaillance (P8) : « 1 panne = tout
s'arrête » (tableau comparatif du cours).
"""

from __future__ import annotations

import numpy as np

from sunshare.agents.base import Action, StepContext, StorageDecision, SunAgent
from sunshare.communication.acl import Ontology, Performative
from sunshare.energy.appliances import FlexibleTask
from sunshare.market.centralized_lp import CentralPlan, solve_day
from sunshare.market.double_auction import pair_neighbours
from sunshare.market.orders import EPSILON, Clearing


class AggregatorAgent(SunAgent):
    """Serveur central : collecte, optimise, commande."""

    def __init__(self, model) -> None:
        super().__init__(model, "agregateur", "Agrégateur central")
        self.alive = True
        self.day_start = 0  # premier pas de la journée
        self.plan_start = 0  # premier pas du plan en vigueur
        self.plan = CentralPlan(success=False)
        self.final_kwh: dict[str, float] = {}  # énergie à rendre dans chaque batterie en fin de journée

    @property
    def replans(self) -> bool:
        """IA centralisée réaliste (C3R) : elle prévoit, mesure et corrige. C3, lui, connaît la journée."""
        return self.model.settings.aggregator.replan_every_h is not None

    def start_day(self, day: int) -> None:
        """Collecte les données de chacun, résout la journée et impose les créneaux."""
        model, steps = self.model, self.model.clock.steps_per_day
        self.day_start = day * steps
        if not self.alive:
            self._back_to_habits(self.day_start)
            return
        # Chaque maison livre sa vie privée. C3 reçoit les courbes de la journée À VENIR (irréaliste) ;
        # C3R n'a que les usages prévus, et la télémesure envoyée à chaque pas (voir `dispatch`).
        curves, what = (
            (0, "usages prévus") if self.replans else (2 * steps, "courbes de charge et de production")
        )
        for house in model.buildings:
            content = {"values": curves + 3 * len(house.tasks), "quoi": what}
            house.send(house.message(Performative.INFORM, self.id, Ontology.RAW_DATA, content))
        model.bus.drain()
        self.final_kwh = {a.id: a.battery.energy_kwh for a in model.energy_agents.values() if a.battery}
        self._optimize(self.day_start)

    def replan(self, ctx: StepContext) -> None:
        """C3R, toutes les `replan_every_h` heures : nouvelles prévisions, nouveau plan complet."""
        if not (self.alive and self.replans):
            return
        every = max(1, round(self.model.settings.aggregator.replan_every_h / ctx.dt_h))
        if (ctx.step - self.day_start) % every == 0:
            self._optimize(ctx.step)

    def correct(self, ctx: StepContext) -> None:
        """C3R, à chaque pas : la télémesure remplace la prévision du quart d'heure en cours.

        Les créneaux des appareils ne bougent pas ; seules les consignes de batterie sont recalculées.
        """
        if self.alive and self.replans:
            self._optimize(ctx.step, measured=True)

    def _optimize(self, start: int, measured: bool = False) -> None:
        """Planifie du pas `start` à la fin de la journée, avec ce que le serveur sait à cet instant."""
        model, cfg, dt = self.model, self.model.settings, self.model.settings.dt_h
        end = self.day_start + model.clock.steps_per_day
        window, count = slice(start, end), end - start
        load = np.stack([model.forecaster.load(i, start, count) for i in range(len(model.buildings))]).sum(
            axis=0
        )
        pv = model.forecaster.pv_forecast_kw[:, window].sum(axis=0)
        pending = [t for h in model.buildings for t in h.tasks if not t.finished]
        if measured:
            load[0] = sum(h.base_kwh for h in model.buildings) / dt
            pv[0] = sum(h.pv_kwh for h in model.buildings) / dt
        free = [] if measured else [t for t in pending if self._can_move(t, start)]
        fixed = [t for t in pending if t not in free]
        for task in fixed:
            for step in task.plan:
                if start <= step < end:
                    load[step - start] += task.power_kw
        plan = solve_day(
            start,
            load * dt,
            pv * dt,
            model.retail_by_step[window],
            model.buyback_by_step[window],
            {a.id: a.battery for a in model.energy_agents.values() if a.battery},
            free,
            capacity_kwh=cfg.transformer.capacity_kw * dt,
            export_share=cfg.tariff.export_cap_share,
            overload_penalty=cfg.aggregator.overload_penalty,
            dt_h=dt,
            floors={a.id: a.soc_floor for a in model.energy_agents.values() if a.battery},
            final_kwh=self.final_kwh,
            export_limit_kwh=self._export_left(pv * dt) if start > self.day_start else None,
        )
        if not plan.success and self.plan.success:
            return  # problème sans solution : on garde le plan précédent
        self.plan, self.plan_start = plan, start
        for task in free:
            if task.id in plan.task_plans:
                task.plan = plan.task_plans[task.id]
                task.reason = "décidé par l'agrégateur"

    @staticmethod
    def _can_move(task: FlexibleTask, start: int) -> bool:
        """Un lavage commencé va au bout, et un appareil sans marge doit tourner maintenant."""
        if task.done_steps > 0 and not task.interruptible:
            return False
        if task.deadline - max(start, task.earliest) > task.remaining:
            return True
        task.plan = list(range(max(start, task.earliest), task.deadline))
        return False

    def _export_left(self, pv_kwh: np.ndarray) -> float:
        """Injection encore permise d'ici la fin de la journée (loi 82-21), vu ce qui a déjà été injecté."""
        grid = self.model.grid
        produced = sum(grid.produced_kwh.values()) + float(pv_kwh.sum())
        return max(0.0, grid.tariff.export_cap_share * produced - sum(grid.exported_kwh.values()))

    def decide(self, agent, ctx: StepContext) -> StorageDecision:
        """Consigne de batterie pour ce pas (joue le rôle d'une politique de stockage)."""
        if not self.alive or not self.plan.success or agent.id not in self.plan.charge_kwh:
            return self.fallback(agent)
        slot = ctx.step - self.plan_start
        charge, discharge = self.plan.charge_kwh[agent.id][slot], self.plan.discharge_kwh[agent.id][slot]
        if charge > EPSILON:
            return StorageDecision(Action.CHARGE, float(charge), from_grid=True, reason="consigne centrale")
        if discharge > EPSILON:
            return StorageDecision(Action.SELL, float(discharge), reason="consigne centrale")
        return StorageDecision(Action.WAIT, reason="consigne centrale")

    @staticmethod
    def fallback(agent) -> StorageDecision:
        """Serveur en panne : chacun se replie sur la règle la plus simple, sans partage."""
        action = Action.CHARGE if agent.pv_kwh > agent.load_kwh else Action.DISCHARGE
        return StorageDecision(action, reason="serveur central injoignable : repli chacun pour soi")

    def dispatch(self, ctx: StepContext) -> Clearing:
        """Met en commun surplus et besoins du pas, au prix médian entre rachat et tarif."""
        model = self.model
        if not self.alive:
            return Clearing()
        for house in model.buildings:  # télémesure en continu : charge, soleil, batterie, appareils
            content = {"values": 4, "quoi": "télémesure"}
            house.send(house.message(Performative.INFORM, self.id, Ontology.RAW_DATA, content))
            self.send(
                self.message(Performative.REQUEST, house.id, Ontology.MARKET, {"consigne": "appliquer"})
            )
        model.bus.drain()
        offers, needs = {}, {}
        for agent in model.trading_agents:
            offers[agent.id] = agent.position.surplus + agent.position.battery_offer
            needs[agent.id] = agent.position.deficit + agent.position.storage_wish
        supply, demand = sum(offers.values()), sum(needs.values())
        if min(supply, demand) <= EPSILON:
            return Clearing(supply_kwh=supply, demand_kwh=demand)
        served = min(1.0, demand / supply), min(1.0, supply / demand)
        price = (ctx.retail + ctx.buyback) / 2
        trades = pair_neighbours(
            {a: q * served[0] for a, q in offers.items() if q > EPSILON},
            {a: q * served[1] for a, q in needs.items() if q > EPSILON},
            price,
            model.distance,
        )
        for trade in trades:
            trade.committed = True  # pas de négociation : le serveur impose
            model.open_trades[trade.id] = trade
        return Clearing(price, trades, supply, demand)

    def fail(self, step: int) -> None:
        """Le serveur tombe : les appareils reprennent leurs habitudes, plus personne ne coordonne."""
        self.alive = False
        self.model.events.add(step, "blackout", "Le serveur central est en panne : plus aucune coordination")
        self._back_to_habits(step)

    def _back_to_habits(self, step: int) -> None:
        for house in self.model.buildings:
            for task in house.tasks:
                if not task.finished:
                    task.plan, task.reason = task.habit_plan(step), "habitude (serveur en panne)"
