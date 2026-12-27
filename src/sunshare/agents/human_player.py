"""HumanPlayerAgent et RivalAgent : le jeu « Défiez l'IA » (F12, A17).

Illustre P10 et D9 : on compare un humain qui décide huit fois par jour à un agent qui décide toutes les 15 minutes. Le
marché (dépôt des offres) reste automatique : personne ne peut négocier 96 fois. Le joueur pilote une maison, ou toutes les
maisons à la fois : il ressent alors la difficulté du chef central. [Cours SMA — centralisé contre distribué]
"""

from __future__ import annotations

from sunshare.agents.base import Action, Position, StepContext, StorageDecision
from sunshare.agents.house import HouseAgent
from sunshare.communication.acl import ACLMessage, Performative
from sunshare.coordination.demand_response import plan_tasks
from sunshare.coordination.reserve import hold_back
from sunshare.coordination.storage_policies import ScheduleRule

EVERY_HOME = "tous"  # valeur de `humans.player` : le chef central décide pour toutes les maisons
RULE = ScheduleRule(grid_charge=False)


def think(house: HouseAgent, ctx: StepContext, mind: str) -> StorageDecision:
    """Ce que ferait un adversaire à la place de cette maison, avec la batterie telle qu'elle est maintenant."""
    if house.battery is None:
        return StorageDecision()
    if mind == "regles":
        return RULE.decide(house, ctx)
    return hold_back(house, ctx, house.model.storage_policy.decide(house, ctx))


class HumanPlayerAgent(HouseAgent):
    """Maison du joueur : ses choix remplacent la couche cognitive de l'agent."""

    choice: Action = Action.WAIT
    adviser: str = "sunshare"  # l'adversaire dont on note l'avis à chaque pas, pour l'expliquer après le tour

    def __init__(self, model, spec, index) -> None:
        super().__init__(model, spec, index)
        self.starts: dict[str, int] = {}  # appareil -> pas de départ choisi par le joueur
        self.advice: list[StorageDecision] = []  # un avis par pas joué

    def plan_day(self) -> None:
        """Applique les heures choisies, dans les limites du confort ; sinon, l'habitude."""
        for task in self.tasks:
            if task.id in self.starts:
                first = max(task.earliest, min(self.starts[task.id], task.deadline - task.remaining))
                task.plan, task.reason = list(range(first, first + task.remaining)), "choix du joueur"
            else:
                task.plan, task.reason = task.habit_plan(self.model.t), "habitude"

    def decide_storage(self, ctx: StepContext) -> None:
        advice = think(self, ctx, self.adviser)
        if (
            advice.action is Action.CHARGE and self.pv_kwh == 0 and not advice.from_grid
        ):  # sans effet : autant le dire
            advice = StorageDecision(Action.WAIT, reason="la nuit, il n'y a pas de soleil à stocker")
        self.advice.append(advice)
        self.decision = (
            StorageDecision(self.choice, reason="choix du joueur") if self.battery else StorageDecision()
        )

    def on_flexibilite_cfp(self, message: ACLMessage) -> list[ACLMessage]:
        return [message.reply(Performative.REFUSE, {"reason": "le joueur décide lui-même"})]


class RivalAgent(HouseAgent):
    """Adversaire du joueur, dans la même maison : règles simples, ou IA isolée (A17)."""

    def __init__(self, model, spec, index, mind: str) -> None:
        super().__init__(model, spec, index)
        self.mind = mind

    def plan_day(self) -> None:
        plan_tasks(self, "habitude" if self.mind == "regles" else "isole")

    def decide_storage(self, ctx: StepContext) -> None:
        self.decision = think(self, ctx, self.mind)

    def compute_position(self, ctx: StepContext) -> None:
        super().compute_position(ctx)
        if self.mind == "isolee":  # elle n'offre rien à ses voisins et ne leur demande rien
            self.position, self.deliverable_kwh = Position(), 0.0

    def on_flexibilite_cfp(self, message: ACLMessage) -> list[ACLMessage]:
        return [message.reply(Performative.REFUSE, {"reason": "cet agent ne négocie pas"})]
