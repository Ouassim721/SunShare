"""Attribution de créneaux de recharge : remplir les creux, éviter les bosses.

Résout P3 — effet rebond. Principe du « remplissage de vallée » (valley filling) : on place chaque
recharge aux pas où le quartier est le moins chargé, puis on met la prévision à jour avant de servir
la demande suivante. Les recharges s'étalent ainsi toutes seules dans la nuit.
"""

from __future__ import annotations

import numpy as np


def smooth_slot(
    forecast_kw: np.ndarray, steps: int, slots: list[int], interruptible: bool
) -> list[int] | None:
    """Choisit les pas les moins chargés parmi `slots`, des pas équivalents pour le foyer (lissage)."""
    reachable = np.full(len(forecast_kw), np.inf)
    reachable[slots] = forecast_kw[slots]
    plan = allocate_slot(reachable, 0.0, steps, slots[0], slots[-1] + 1, interruptible, np.inf)
    return plan if plan and np.isfinite(reachable[plan]).all() else None


def allocate_slot(
    forecast_kw: np.ndarray,
    power_kw: float,
    steps: int,
    earliest: int,
    deadline: int,
    interruptible: bool,
    limit_kw: float,
) -> list[int] | None:
    """Choisit les pas les moins chargés dans [earliest, deadline[.

    Retourne la liste des pas, ou None si la limite du transformateur serait dépassée (REFUSE).
    """
    end = min(deadline, len(forecast_kw))
    if end - earliest < steps:
        return None
    window = forecast_kw[earliest:end]
    if interruptible:
        chosen = np.sort(np.argsort(window, kind="stable")[:steps])
    else:  # un lave-linge tourne d'une traite : meilleur bloc contigu
        # On minimise la pire charge du bloc, puis sa somme.
        blocks = np.lib.stride_tricks.sliding_window_view(window, steps)
        start = int(np.lexsort((blocks.sum(axis=1), blocks.max(axis=1)))[0])
        chosen = np.arange(start, start + steps)
    if window[chosen].max() + power_kw > limit_kw:
        return None
    return [int(earliest + i) for i in chosen]
