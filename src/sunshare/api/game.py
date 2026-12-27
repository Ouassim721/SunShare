"""« Défiez l'IA » : une personne réelle contre un agent, sur la même journée (F12, A17 ; D9, P10).

Même quartier, même météo, mêmes besoins. Le joueur choisit l'heure des appareils, puis décide huit fois (toutes les 3 h)
quoi faire de la batterie. L'agent décide toutes les 15 minutes. Deux rôles : une maison, ou « chef du quartier », qui
donne le même ordre à toutes les maisons. Trois adversaires : règles simples, IA isolée, SunShare.
Le score compare ce que coûte vraiment la journée : facture + usure - énergie restant en batterie.
"""

from __future__ import annotations

from collections import Counter
from statistics import median

import numpy as np

from sunshare.agents.base import Action
from sunshare.agents.human_player import EVERY_HOME, HumanPlayerAgent
from sunshare.api.session import Session, build
from sunshare.core.config import load_settings
from sunshare.core.engine import NeighborhoodEngine
from sunshare.core.neighborhood import build_neighborhood
from sunshare.metrics.economics import stored_energy_value

SCENARIO, SEED, ROUND_STEPS = "defiez_ia", 1, 12
OPPONENTS = {"regles": "Règles simples", "isolee": "IA isolée", "sunshare": "SunShare"}
ROLES = ("maison", "chef")


def pick_house() -> str:
    """Une maison intéressante à jouer : panneaux, batterie et voiture."""
    specs = build_neighborhood(load_settings("C6", SCENARIO))
    complete = [s for s in specs if s.is_household and s.pv_kwp and s.battery_kwh]
    with_car = [s for s in complete if any(a.startswith("voiture") for a in s.appliances)]
    return (with_car or complete)[0].id


class Game:
    """Une partie en cours, branchée sur la session de l'interface."""

    def __init__(self, session: Session, opponent: str = "sunshare", role: str = "maison") -> None:
        if opponent not in OPPONENTS or role not in ROLES:
            raise ValueError("adversaire ou rôle inconnu")
        self.session, self.opponent, self.role = session, opponent, role
        self.house_id = pick_house() if role == "maison" else None
        target = self.house_id or EVERY_HOME
        rival = {} if opponent == "sunshare" else {"humans": {"player": target, "mind": opponent}}
        self.agent_model = build("C6", SCENARIO, "petit", {"simulation": {"seed": SEED}, **rival})
        self.agent_costs: list[float] = []  # coût de l'adversaire à la fin de chaque tour
        while self.agent_model.t < self.agent_model.total_steps:
            for _ in range(ROUND_STEPS):
                self.agent_model.step()
            self.agent_costs.append(self._score(self.agent_model)["cost"])
        self.init = session.start("C6", SCENARIO, seed=SEED, reference="C1", overrides={"humans": {"player": target}})  # fmt: skip
        session.selected = self.house_id
        self.players = [h for h in session.model.buildings if isinstance(h, HumanPlayerAgent)]
        for player in self.players:
            player.adviser = opponent
        self.owners = [p for p in self.players if p.battery]
        self.twins = [self._house(self.agent_model, p.id) for p in self.players]

    @staticmethod
    def _house(model: NeighborhoodEngine, name: str):
        return next(h for h in model.buildings if h.id == name)

    # --- Avant la journée ---------------------------------------------------------------------------------

    def _groups(self) -> dict[str, list]:
        """Appareils à placer : un par un pour une maison, par famille (« recharge de la voiture ») pour le chef."""
        groups: dict[str, list] = {}
        for task in (t for twin in self.twins for t in twin.completed):
            groups.setdefault(task.id if self.house_id else task.label, []).append(task)
        return groups

    def briefing(self) -> dict:
        """Tout ce que le joueur a le droit de savoir : les mêmes informations que l'agent."""
        model = self.session.model
        everyone = self.players if self.house_id else model.buildings
        forecasts = [model.forecaster.house(h.index, 0, model.clock.steps_per_day) for h in everyone]
        load, pv = (np.sum([f[k] for f in forecasts], axis=0) for k in (0, 1))
        capacity = sum(p.battery.capacity_kwh for p in self.owners)
        tasks = [
            {
                "id": name, "label": group[0].label, "count": len(group),
                "kw": round(sum(t.power_kw for t in group), 1), "steps": round(median(t.steps_needed for t in group)),
                "earliest": min(t.earliest for t in group), "latest": max(t.deadline - t.steps_needed for t in group),
                "habit": round(median(t.habit_start for t in group)),
            }
            for name, group in self._groups().items()
        ]  # fmt: skip
        return {
            "type": "game",
            "role": self.role,
            "opponent": self.opponent,
            "opponents": [{"id": k, "label": v} for k, v in OPPONENTS.items()],
            "house": {
                "id": self.house_id,
                "label": self.players[0].label if self.house_id else "Les maisons du quartier",
                "count": len(self.players),
                "pv_kwp": round(sum(p.spec.pv_kwp for p in self.players), 1),
                "battery_kwh": round(capacity, 1),
                "soc": round(self._soc(), 2),
            },
            "tasks": tasks,
            "forecast": {"load": [round(float(x), 2) for x in load], "pv": [round(float(x), 2) for x in pv]},
            "rounds": model.total_steps // ROUND_STEPS,
        }

    def _soc(self) -> float:
        return sum(p.battery.energy_kwh for p in self.owners) / sum(
            p.battery.capacity_kwh for p in self.owners
        )

    def plan(self, starts: dict[str, int], spreads: dict[str, int] | None = None) -> None:
        """Enregistre les heures choisies (appliquées au premier pas de la journée).

        `spreads` (chef) : durée, en pas, sur laquelle les départs d'une famille d'appareils sont étalés.
        """
        chosen: dict[str, int] = {}
        for name, group in self._groups().items():
            if name in starts:
                gap = (spreads or {}).get(name, 0) / max(len(group) - 1, 1)
                chosen |= {task.id: round(starts[name] + k * gap) for k, task in enumerate(group)}
        for player in self.players:
            player.starts = chosen

    # --- Pendant la journée -------------------------------------------------------------------------------

    def decide(self, action: str) -> int:
        """Décision de batterie pour les 3 prochaines heures ; renvoie le nombre de pas à jouer."""
        for player in self.players:
            player.choice = Action(action)
        return min(ROUND_STEPS, self.session.model.total_steps - self.session.model.t)

    def turn(self) -> dict:
        """Après un tour : ce que l'adversaire aurait fait à la place du joueur, avec SES batteries, et pourquoi."""
        model = self.session.model
        played = (model.t - 1) // ROUND_STEPS
        advice = [d for p in self.owners for d in p.advice[played * ROUND_STEPS :]]
        counts = Counter(d.action for d in advice)
        main, share = counts.most_common(1)[0]
        reasons = Counter(d.reason for d in advice if d.action is main)
        choice = self.players[0].choice
        return {
            "type": "game_turn",
            "round": played + 1,
            "choice": str(choice),
            "advice": str(main),
            "advice_pct": round(100 * share / len(advice)),
            "agreement_pct": round(100 * counts[choice] / len(advice)),
            "reason": reasons.most_common(1)[0][0],
            "you": self._score(model)["cost"],
            "agent": self.agent_costs[played],
            "soc": round(self._soc(), 2),
            "price": round(model.last_price, 2),
        }

    # --- Résultat -------------------------------------------------------------------------------------------

    def result(self) -> dict:
        """Compare la journée du joueur à celle de l'agent."""
        you, agent = self._score(self.session.model), self._score(self.agent_model)
        label = self.agent_model.clock.label
        return {
            "type": "game_result",
            "role": self.role,
            "opponent": self.opponent,
            "opponent_label": OPPONENTS[self.opponent],
            "you": you,
            "agent": agent,
            "winner": "vous" if you["cost"] < agent["cost"] - 0.01 else "agent",
            "agent_plan": [
                {"label": group[0].label, "start": label(round(median(t.plan[0] for t in group)) % self.agent_model.total_steps)}
                for group in self._groups().values()
            ],
        }  # fmt: skip

    def _score(self, model: NeighborhoodEngine) -> dict:
        return (
            self._cost(model, self._house(model, self.house_id))
            if self.house_id
            else self._street_cost(model)
        )

    @staticmethod
    def _cost(model: NeighborhoodEngine, house) -> dict:
        """Coût complet de la journée d'une maison (DH)."""
        cfg = model.settings
        value = stored_energy_value(model, house.battery)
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

    @staticmethod
    def _street_cost(model: NeighborhoodEngine) -> dict:
        """Coût du quartier entier. Une surcharge du transformateur se paie : même pénalité que pour l'IA centralisée."""
        cfg, agents = model.settings, model.trading_agents
        flows, power = model.recorder.flows, np.abs(model.recorder.transformer_kw[: model.t])
        wear = sum(a.battery.wear_dh for a in agents if a.battery)
        stock = sum(stored_energy_value(model, a.battery) for a in agents if a.battery)
        bill = sum(a.ledger.grid_cost - a.ledger.export_income for a in agents)
        overload = float(np.clip(power - model.transformer.capacity_kw, 0, None).sum()) * model.clock.dt_h
        penalty = overload * cfg.aggregator.overload_penalty
        bought = float(flows["grid_import"].sum())
        return {
            "bill": round(bill, 2),
            "wear": round(wear, 2),
            "stock": round(stock, 2),
            "penalty": round(penalty, 2),
            "peak_kw": round(float(power.max()), 1),
            "cost": round(bill + wear - stock + penalty, 2),
            "comfort_failures": sum(h.comfort_failures for h in model.buildings),
            "sold_kwh": round(float(flows["sold"].sum()), 1),
            "grid_kwh": round(bought, 1),
            "co2_kg": round(bought * cfg.environment.grid_kgco2_per_kwh, 1),
        }
