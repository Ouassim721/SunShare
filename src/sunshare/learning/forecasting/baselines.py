"""Références simples, obligatoires avant tout apprentissage (F8) : hier, et la semaine moyenne."""

from __future__ import annotations

import numpy as np

from sunshare.learning.forecasting.features import HOURS, RECENT_STEPS


def yesterday(inputs: np.ndarray) -> np.ndarray:
    """Naïf saisonnier : chaque heure de demain ressemble à la même heure d'hier ; 15 min : comme maintenant."""
    return np.hstack(
        [inputs[:, RECENT_STEPS - 1 : RECENT_STEPS], inputs[:, RECENT_STEPS : RECENT_STEPS + HOURS]]
    )


def weekly_mean(inputs: np.ndarray) -> np.ndarray:
    """Habitude : moyenne des sept derniers jours à la même heure."""
    start = RECENT_STEPS + HOURS
    return np.hstack([inputs[:, RECENT_STEPS - 1 : RECENT_STEPS], inputs[:, start : start + HOURS]])
