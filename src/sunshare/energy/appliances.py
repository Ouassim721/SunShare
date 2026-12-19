"""Appareils flexibles : des usages que l'on peut DÉCALER sans gêner l'habitant (F3, F7).

Résout P2 (déplacer des usages du soir vers midi) et sert à résoudre P3 (étaler les recharges).
Chaque usage a une fenêtre autorisée (confort) : « eau chaude à 19 h », « voiture prête à 7 h ».
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from sunshare.core.config import Settings
from sunshare.core.neighborhood import BuildingSpec
from sunshare.core.seeds import rng_for

APPLIANCE_LABELS = {
    "chauffe_eau_soir": "chauffe-eau (soir)",
    "chauffe_eau_matin": "chauffe-eau (matin)",
    "lave_linge": "lave-linge",
    "voiture": "recharge de la voiture",
    "voiture_jour": "recharge de la voiture",
    "pompe_citerne": "remplissage de la citerne",
}


@dataclass
class FlexibleTask:
    """Un usage à réaliser une fois, entre `earliest` et `deadline` (pas absolus, fin exclue)."""

    id: str
    building: str
    appliance: str
    power_kw: float
    steps_needed: int
    earliest: int
    deadline: int
    habit_start: int  # moment où un habitant le lancerait de lui-même
    interruptible: bool
    plan: list[int] = field(default_factory=list)  # pas choisis pour fonctionner
    done_steps: int = 0
    reason: str = "habitude"

    @property
    def label(self) -> str:
        return APPLIANCE_LABELS[self.appliance]

    @property
    def remaining(self) -> int:
        """Nombre de pas de fonctionnement encore nécessaires."""
        return self.steps_needed - self.done_steps

    @property
    def finished(self) -> bool:
        return self.remaining <= 0

    def habit_plan(self, not_before: int = 0) -> list[int]:
        """Pas consécutifs à partir de l'heure habituelle (ou de maintenant s'il est trop tard)."""
        start = min(max(self.habit_start, self.earliest), self.deadline - self.remaining)
        start = max(start, not_before)
        return list(range(start, start + self.remaining))

    def cheapest_plan(self, cost: np.ndarray, not_before: int = 0) -> list[int]:
        """Pas les moins chers dans la fenêtre ; à égalité, le plus tôt.

        `cost[s]` est le coût estimé au pas absolu s. Un appareil non interruptible (lave-linge)
        doit tourner d'une traite : on cherche le meilleur bloc contigu.
        """
        start, need = max(self.earliest, not_before), self.remaining
        end = min(self.deadline, len(cost))
        if end - start < need:  # plus assez de temps : on démarre tout de suite
            return list(range(start, start + need))
        window = cost[start:end]
        if self.interruptible:
            chosen = np.argsort(window, kind="stable")[:need]
            return sorted(int(start + i) for i in chosen)
        blocks = np.convolve(window, np.ones(need), mode="valid")
        best = start + int(np.argmin(np.round(blocks, 9)))
        return list(range(best, best + need))


def daily_tasks(settings: Settings, spec: BuildingSpec, day: int) -> list[FlexibleTask]:
    """Usages flexibles d'un bâtiment pour une journée SunShare (7 h à 7 h)."""
    rng = rng_for(settings.simulation.seed, "appareils", spec.id, day)
    steps, start_hour = settings.steps_per_day, settings.simulation.day_start_hour
    origin = day * steps
    jitter_steps = settings.appliances.habit_jitter_minutes / settings.simulation.step_minutes

    def slot(hour: float) -> int:
        return origin + round(((hour - start_hour) % 24) / settings.dt_h)

    tasks = []
    for name in spec.appliances:
        wash_today = rng.random() < settings.appliances.washer_probability
        if name == "lave_linge" and not wash_today:
            continue
        cfg = getattr(settings.appliances, name)
        needed = cfg.steps
        if name.startswith("voiture"):  # l'énergie à recharger dépend du trajet du jour
            needed = int(np.clip(round(cfg.steps * rng.uniform(0.7, 1.3)), 4, 16))
        earliest = slot(cfg.earliest)
        # Une échéance à 7 h désigne la FIN de la journée SunShare.
        deadline = origin + steps if cfg.deadline == start_hour else slot(cfg.deadline)
        habit = slot(cfg.habit_start) + round(rng.uniform(-1, 1) * jitter_steps)
        tasks.append(
            FlexibleTask(
                id=f"{spec.id}/{name}/{day}",
                building=spec.id,
                appliance=name,
                power_kw=cfg.power_kw,
                steps_needed=needed,
                earliest=earliest,
                deadline=deadline,
                habit_start=int(np.clip(habit, earliest, deadline - needed)),
                interruptible=cfg.interruptible,
            )
        )
    return tasks
