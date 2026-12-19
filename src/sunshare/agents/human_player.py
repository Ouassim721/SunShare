"""HumanPlayerAgent : une maison pilotée en direct par une personne réelle (F12, « Défiez l'IA »).

Illustre P10 et D9 : on compare un humain qui décide huit fois par jour à un agent qui décide toutes
les 15 minutes. Le marché (dépôt des offres) reste automatique : personne ne peut négocier 96 fois.
"""

from __future__ import annotations

from sunshare.agents.base import Action, StepContext, StorageDecision
from sunshare.agents.house import HouseAgent
from sunshare.communication.acl import ACLMessage, Performative


class HumanPlayerAgent(HouseAgent):
    """Maison du joueur : ses choix remplacent la couche cognitive de l'agent."""

    choice: Action = Action.WAIT

    def __init__(self, model, spec, index) -> None:
        super().__init__(model, spec, index)
        self.starts: dict[str, int] = {}  # appareil -> pas de départ choisi par le joueur

    def plan_day(self) -> None:
        """Applique les heures choisies, dans les limites du confort ; sinon, l'habitude."""
        for task in self.tasks:
            if task.id in self.starts:
                first = max(task.earliest, min(self.starts[task.id], task.deadline - task.remaining))
                task.plan, task.reason = list(range(first, first + task.remaining)), "choix du joueur"
            else:
                task.plan, task.reason = task.habit_plan(self.model.t), "habitude"

    def decide_storage(self, ctx: StepContext) -> None:
        self.decision = (
            StorageDecision(self.choice, reason="choix du joueur") if self.battery else StorageDecision()
        )

    def on_flexibilite_cfp(self, message: ACLMessage) -> list[ACLMessage]:
        return [message.reply(Performative.REFUSE, {"reason": "le joueur décide lui-même"})]
