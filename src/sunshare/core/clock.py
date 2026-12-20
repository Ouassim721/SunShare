"""Horloge de la simulation : conversion entre pas de temps et heures de la journée.

Une « journée » SunShare va de 7 h à 7 h le lendemain : elle contient ainsi en un seul bloc le
soleil de midi, la pointe du soir ET la recharge de nuit des voitures (prêtes à 7 h). Deux
configurations consomment donc exactement la même énergie sur une journée (comparaison équitable).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SimClock:
    """Horloge à pas fixe. Le pas 0 correspond à `start_hour` le premier jour."""

    step_minutes: int = 15
    start_hour: int = 7
    first_weekday: int = 1

    @property
    def steps_per_day(self) -> int:
        return 24 * 60 // self.step_minutes

    @property
    def dt_h(self) -> float:
        return self.step_minutes / 60.0

    def day(self, step: int) -> int:
        """Numéro de la journée SunShare (0, 1, ...)."""
        return step // self.steps_per_day

    def slot(self, step: int) -> int:
        """Position dans la journée (0 = 7 h 00, 95 = 6 h 45 le lendemain)."""
        return step % self.steps_per_day

    def hour(self, step: int) -> float:
        """Heure légale (0 à 24) au DÉBUT du pas."""
        return (self.start_hour + self.slot(step) * self.dt_h) % 24

    def label(self, step: int) -> str:
        """Heure lisible, ex. « 13:45 »."""
        minutes = round(self.hour(step) * 60)
        return f"{minutes // 60:02d}:{minutes % 60:02d}"

    def slot_of_hour(self, hour: float) -> int:
        """Position dans la journée d'une heure donnée ; 6 h (le lendemain) donne 92."""
        return round(((hour - self.start_hour) % 24) / self.dt_h)

    def weekday(self, step: int) -> int:
        """Jour de la semaine (0 = lundi) de la journée SunShare."""
        return (self.first_weekday + self.day(step)) % 7


def in_window(hour: float, window: list[float]) -> bool:
    """Vrai si `hour` est dans la plage [début, fin[, qui peut passer minuit (ex. [22, 7])."""
    start, end = window
    return start <= hour < end if start < end else hour >= start or hour < end
