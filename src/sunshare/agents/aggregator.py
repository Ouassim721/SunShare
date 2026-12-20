"""AggregatorAgent : le chef central de la configuration C3 (M1).

[Cours Architectures — client-serveur] Il reçoit les données brutes de toutes les maisons, optimise,
puis leur envoie des consignes. C'est la référence d'efficacité de SunShare, et la démonstration de
ses deux défauts : la vie privée (P5) et le point unique de défaillance (P8) : « 1 panne = tout
s'arrête » (tableau comparatif du cours).
"""

from __future__ import annotations

from sunshare.agents.base import Action, StepContext, StorageDecision, SunAgent
from sunshare.communication.acl import Ontology, Performative
from sunshare.market.centralized_lp import CentralPlan, solve_day
from sunshare.market.double_auction import pair_neighbours
from sunshare.market.orders import EPSILON, Clearing


class AggregatorAgent(SunAgent):
    """Serveur central : collecte, optimise, commande."""

    def __init__(self, model) -> None:
        super().__init__(model, "agregateur", "Agrégateur central")
        self.alive = True
        self.day_start = 0
        self.plan = CentralPlan(success=False)

    def start_day(self, day: int) -> None:
        """Collecte les courbes de chacun, résout la journée et impose les créneaux."""
        model, steps = self.model, self.model.clock.steps_per_day
        self.day_start = day * steps
        if not self.alive:
            return
        for house in model.buildings:  # chaque maison livre sa vie privée : charge et soleil sur 24 h
            content = {
                "values": 2 * steps + 3 * len(house.tasks),
                "quoi": "courbes de charge et de production",
            }
            model.bus.send(house.message(Performative.INFORM, self.id, Ontology.RAW_DATA, content))
        model.bus.drain()
        window = slice(self.day_start, self.day_start + steps)
        tasks = [t for h in model.buildings for t in h.tasks if not t.finished]
        cfg, dt = model.settings, model.settings.dt_h
        self.plan = solve_day(
            self.day_start,
            model.base_kw[:, window].sum(axis=0) * dt,
            model.pv_kw[:, window].sum(axis=0) * dt,
            model.retail_by_step[window],
            model.buyback_by_step[window],
            {a.id: a.battery for a in model.energy_agents.values() if a.battery},
            tasks,
            capacity_kwh=cfg.transformer.capacity_kw * dt,
            export_share=cfg.tariff.export_cap_share,
            overload_penalty=cfg.aggregator.overload_penalty,
            dt_h=dt,
            floors={a.id: a.soc_floor for a in model.energy_agents.values() if a.battery},
        )
        for task in tasks:
            if task.id in self.plan.task_plans:
                task.plan = self.plan.task_plans[task.id]
                task.reason = "décidé par l'agrégateur"

    def decide(self, agent, ctx: StepContext) -> StorageDecision:
        """Consigne de batterie pour ce pas (joue le rôle d'une politique de stockage)."""
        if not self.alive or not self.plan.success or agent.id not in self.plan.charge_kwh:
            return self.fallback(agent)
        slot = ctx.step - self.day_start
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
            model.bus.send(house.message(Performative.INFORM, self.id, Ontology.RAW_DATA, content))
            model.bus.send(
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
        for house in self.model.buildings:
            for task in house.tasks:
                if not task.finished:
                    task.plan, task.reason = task.habit_plan(step), "habitude (serveur en panne)"
