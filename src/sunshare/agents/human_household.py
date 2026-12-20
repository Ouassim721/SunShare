"""HumanHouseholdAgent : foyer géré par ses habitants, sans agent logiciel (F12).

Mesure P10 — comportement humain : les habitants suivent parfois les recommandations (taux
d'adhésion), avec du retard, et il leur arrive d'oublier.
[Cours SMA — agent RÉACTIF] Des habitudes, pas d'anticipation ni d'apprentissage.
"""

from __future__ import annotations

from sunshare.agents.base import Action, StepContext, StorageDecision
from sunshare.agents.house import HouseAgent
from sunshare.communication.acl import ACLMessage, Performative
from sunshare.coordination.demand_response import expected_cost
from sunshare.core.seeds import rng_for
from sunshare.market.orders import Order


class HumanHouseholdAgent(HouseAgent):
    """Habitant simulé. Chaque jour, il suit ou non l'application, usage par usage."""

    follows_market = False  # a-t-il accepté l'application de partage aujourd'hui ?

    def start_day(self, day: int) -> None:
        cfg = self.model.settings.humans
        # Le tirage est comparé au taux d'adhésion : monter le taux ajoute des adhérents, sans
        # changer les autres habitants (comparaison équitable entre 0, 30, 60 et 100 %).
        self._rng = rng_for(self.model.settings.simulation.seed, "humain", self.id, day)
        self.follows_market = self._rng.random() < cfg.adhesion
        super().start_day(day)

    def plan_day(self) -> None:
        """Habitudes d'abord ; recommandation suivie avec retard ; oublis possibles."""
        cfg, now = self.model.settings.humans, self.model.t
        for task in self.tasks:
            draws = self._rng.random(3)
            if draws[0] < cfg.adhesion:
                advised = task.cheapest_plan(expected_cost(self, task.power_kw), now)
                delay = min(cfg.reaction_delay_steps, max(0, task.deadline - 1 - advised[-1]))
                task.plan, task.reason = [s + delay for s in advised], "conseil suivi"
            else:
                task.plan, task.reason = task.habit_plan(now), "habitude"
            if draws[1] < cfg.forget_probability:  # oubli : l'appareil démarre 2 à 6 h plus tard
                late = int((2 + 4 * draws[2]) / self.model.ctx.dt_h)
                task.plan, task.reason = [s + late for s in task.plan], "oublié puis relancé"

    def decide_storage(self, ctx: StepContext) -> None:
        """Sans adhésion, la batterie suit la règle d'usine (B0) : surplus -> charge, manque -> décharge."""
        if self.follows_market:
            super().decide_storage(ctx)
        elif self.battery is None:
            self.decision = StorageDecision()
        else:
            action = Action.CHARGE if self.pv_kwh > self.load_kwh else Action.DISCHARGE
            self.decision = StorageDecision(action, reason="réglage d'usine")

    def make_orders(self, ctx: StepContext) -> list[Order]:
        """Personne ne dépose d'offre à la main toutes les 15 minutes."""
        return super().make_orders(ctx) if self.follows_market else []

    def on_flexibilite_cfp(self, message: ACLMessage) -> list[ACLMessage]:
        if not self.follows_market:
            return [message.reply(Performative.REFUSE, {"reason": "notification ignorée"})]
        return super().on_flexibilite_cfp(message)
