"""Entrées et sorties des modèles de prévision de charge (F8, au service de P5).

Pour une maison, à l'instant d'origine `o`, on veut prévoir :
- sortie 0      : la charge du prochain pas de 15 min ;
- sorties 1..24 : la charge moyenne de chacune des 24 prochaines heures.

Entrées (toutes locales, aucune ne quitte la maison) :
- les 8 derniers quarts d'heure ; les 24 dernières heures (moyennes horaires) ;
- l'habitude : moyenne des 7 derniers jours à la même heure (24 valeurs) ;
- le calendrier : heure (sinus / cosinus) et week-end.

Chaque maison divise ses charges par SA moyenne de la semaine : un petit et un grand foyer deviennent
comparables, ce qui aide beaucoup l'apprentissage fédéré entre maisons différentes (non-IID).
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

RECENT_STEPS = 8
LAG_DAYS = 7
HOURS = 24
N_INPUTS = RECENT_STEPS + 2 * HOURS + 3
N_OUTPUTS = 1 + HOURS


def make_features(
    history: np.ndarray, origins: np.ndarray, steps_per_day: int, weekday_of: Callable[[int], int]
) -> tuple[np.ndarray, np.ndarray]:
    """Construit la matrice d'entrées et l'échelle (kW) de chaque exemple.

    `history` : charge en kW ; `origins` : indices des instants d'origine (au moins 7 jours de passé).
    """
    per_hour = steps_per_day // HOURS
    week = LAG_DAYS * steps_per_day
    past = np.stack([history[o - week : o] for o in origins])  # (exemples, 7 jours)
    scale = past.mean(axis=1) + 1e-3
    past = past / scale[:, None]
    recent = past[:, -RECENT_STEPS:]
    last_day = past[:, -steps_per_day:].reshape(-1, HOURS, per_hour).mean(axis=2)
    habit = past.reshape(-1, LAG_DAYS, HOURS, per_hour).mean(axis=(1, 3))
    hour = 2 * np.pi * (origins % steps_per_day) / steps_per_day
    weekend = np.array([weekday_of(int(o)) >= 5 for o in origins], dtype=float)
    calendar = np.column_stack([np.sin(hour), np.cos(hour), weekend])
    return np.hstack([recent, last_day, habit, calendar]), scale


def make_targets(
    history: np.ndarray, origins: np.ndarray, scale: np.ndarray, steps_per_day: int
) -> np.ndarray:
    """Valeurs à prévoir, dans l'échelle de la maison."""
    per_hour = steps_per_day // HOURS
    future = np.stack([history[o : o + steps_per_day] for o in origins])
    hourly = future.reshape(-1, HOURS, per_hour).mean(axis=2)
    return np.hstack([future[:, :1], hourly]) / scale[:, None]
