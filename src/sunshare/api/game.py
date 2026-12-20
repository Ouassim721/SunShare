"""« Défiez l'IA » : une personne réelle pilote une maison, l'agent joue la même journée (F12 ; D9, P10).

Même maison, même météo, mêmes besoins. Le joueur choisit l'heure de ses appareils, puis décide huit
fois (toutes les 3 h) quoi faire de sa batterie. L'agent décide toutes les 15 minutes.
Le score compare ce que coûte vraiment la journée : facture + usure - énergie restant en batterie.
"""

from __future__ import annotations

from sunshare.agents.base import Action
from sunshare.api.session import Session, build
from sunshare.core.config import load_settings
from sunshare.core.engine import NeighborhoodEngine
from sunshare.core.neighborhood import build_neighborhood

SCENARIO, SEED, ROUND_STEPS = "defiez_ia", 1, 12


def pick_house() -> str:
    """Une maison intéressante à jouer : panneaux, batterie et voiture."""
    specs = build_neighborhood(load_settings("C6", SCENARIO))
    complete = [s for s in specs if s.is_household and s.pv_kwp and s.battery_kwh]
    with_car = [s for s in complete if any(a.startswith("voiture") for a in s.appliances)]
    return (with_car or complete)[0].id


class Game:
    """Une partie en cours, branchée sur la session de l'interface."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.house_id = pick_house()
        self.agent_model = build("C6", SCENARIO, "petit", {"simulation": {"seed": SEED}}).run()
        player = {"humans": {"player": self.house_id}}
        self.init = session.start("C6", SCENARIO, seed=SEED, reference="C1", overrides=player)
        session.selected = self.house_id
        self.player = self._house(session.model)
        self.twin = self._house(self.agent_model)

    def _house(self, model: NeighborhoodEngine):
        return next(h for h in model.buildings if h.id == self.house_id)

    def briefing(self) -> dict:
        """Tout ce que le joueur a le droit de savoir : les mêmes informations que l'agent."""
        model, player = self.session.model, self.player
        load, pv = model.forecaster.house(player.index, 0, model.clock.steps_per_day)
        tasks = [
            {
                "id": t.id,
                "label": t.label,
                "kw": t.power_kw,
                "steps": t.steps_needed,
                "earliest": t.earliest,
                "latest": t.deadline - t.steps_needed,
                "habit": t.habit_start,
            }
            for t in self.twin.completed
        ]
        return {
            "type": "game",
            "house": {
                "id": player.id,
                "label": player.label,
                "pv_kwp": round(player.spec.pv_kwp, 1),
                "battery_kwh": round(player.battery.capacity_kwh, 1),
                "soc": round(player.battery.soc, 2),
            },
            "tasks": tasks,
            "forecast": {"load": [round(float(x), 2) for x in load], "pv": [round(float(x), 2) for x in pv]},
            "rounds": model.total_steps // ROUND_STEPS,
        }

    def plan(self, starts: dict[str, int]) -> None:
        """Enregistre les heures choisies par le joueur (appliquées au premier pas de la journée)."""
        self.player.starts = starts

    def decide(self, action: str) -> int:
        """Décision de batterie pour les 3 prochaines heures ; renvoie le nombre de pas à jouer."""
        self.player.choice = Action(action)
        return min(ROUND_STEPS, self.session.model.total_steps - self.session.model.t)

    def result(self) -> dict:
        """Compare la journée du joueur à celle de l'agent."""
        you, agent = self._cost(self.session.model, self.player), self._cost(self.agent_model, self.twin)
        label = self.agent_model.clock.label
        return {
            "type": "game_result",
            "you": you,
            "agent": agent,
            "winner": "vous" if you["cost"] < agent["cost"] - 0.01 else "agent",
            "agent_plan": [
                {"label": t.label, "start": label(t.plan[0])} for t in self.twin.completed if t.plan
            ],
        }

    @staticmethod
    def _cost(model: NeighborhoodEngine, house) -> dict:
        """Coût complet de la journée d'une maison (DH)."""
        cfg = model.settings
        stock = house.battery.energy_kwh - cfg.battery.initial_soc * house.battery.capacity_kwh
        # Énergie restante : ce qu'elle éviterait d'acheter maintenant, moins l'usure pour la sortir.
        # (Sans l'usure, il suffirait de garder sa batterie pleine pour « gagner ».)
        worth = max(0.0, float(model.retail_by_step[model.total_steps - 1]) - cfg.battery.wear_cost)
        value = stock * worth * house.battery.one_way_efficiency
        flows = model.recorder.flows
        bought = float(flows["grid_import"][:, house.index].sum())
        return {
            "bill": round(house.ledger.bill, 2),
            "wear": round(house.battery.wear_dh, 2),
            "stock": round(value, 2),
            "cost": round(house.ledger.bill + house.battery.wear_dh - value, 2),
            "comfort_failures": house.comfort_failures,
            "sold_kwh": round(float(flows["sold"][:, house.index].sum()), 1),
            "grid_kwh": round(bought, 1),
            "co2_kg": round(bought * cfg.environment.grid_kgco2_per_kwh, 1),
        }
