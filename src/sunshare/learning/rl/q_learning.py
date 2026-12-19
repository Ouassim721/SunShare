"""Q-Learning : le modèle est INCONNU, l'agent apprend en essayant (F6, P7 ; prolonge le TP).

[TP Q-Learning] Mise à jour après chaque heure vécue :
    Q(s,a) <- Q(s,a) + alpha x [ r + gamma x max_a' Q(s',a') - Q(s,a) ]
avec alpha = 0,1 et gamma = 0,9 (valeurs du TP), et une exploration epsilon-gloutonne décroissante :
epsilon passe de 1 (tout essayer) à 0,05 (surtout exploiter).

Épisode = 48 h d'une maison tirée au sort, à partir d'une heure et d'un niveau de batterie aléatoires.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from sunshare.core.config import RLCfg
from sunshare.learning.rl.mdp import (
    ACTIONS,
    N_HOURS,
    N_PRICE,
    N_SUN,
    Economics,
    hour_outcome,
    price_level,
    soc_level,
    sun_level,
)
from sunshare.learning.rl.traces import Traces

EPISODE_HOURS = 48
BATCH = 256  # épisodes joués côte à côte : même algorithme, beaucoup plus rapide qu'un par un


@dataclass
class QResult:
    """Table Q apprise, nombre de visites et courbe d'apprentissage."""

    q: np.ndarray  # [soc, heure, soleil, prix, action]
    visits: np.ndarray
    curve: list[float] = field(default_factory=list)  # gain moyen par jour, par lot d'épisodes

    @property
    def policy(self) -> np.ndarray:
        """Politique gloutonne : la meilleure action de chaque état."""
        return self.q.argmax(axis=-1)


def epsilon_at(progress: float, cfg: RLCfg) -> float:
    """Exploration : décroissance linéaire sur 70 % de l'apprentissage, puis plancher."""
    return max(cfg.epsilon_min, cfg.epsilon_start + progress / 0.7 * (cfg.epsilon_min - cfg.epsilon_start))


def train_q_learning(
    traces: Traces, eco: Economics, cfg: RLCfg, episodes: int, seed: int = 0,
    start_q: np.ndarray | None = None, progress: tuple[float, float] = (0.0, 1.0),
) -> QResult:  # fmt: skip
    """Phase d'APPRENTISSAGE. L'évaluation se fait ensuite, sans exploration, sur d'autres journées.

    `start_q` et `progress` servent au RL fédéré : reprendre une table partagée, et la portion de
    l'apprentissage (donc de la décroissance d'epsilon) que représente cet appel.
    """
    rng, levels = np.random.default_rng(seed), cfg.soc_levels
    shape = (levels, N_HOURS, N_SUN, N_PRICE, len(ACTIONS))
    q = np.zeros(shape) if start_q is None else start_q.copy()
    visits, curve = np.zeros(shape, dtype=np.int64), []
    sun, price = sun_level(traces.sun), price_level(traces.price)
    starts = np.flatnonzero(_remaining_hours(traces.has_next) >= EPISODE_HOURS)
    for first in range(0, episodes, BATCH):
        epsilon = epsilon_at(progress[0] + (progress[1] - progress[0]) * first / episodes, cfg)
        rows, soc = rng.choice(starts, BATCH), rng.uniform(eco.min_soc, 1.0, BATCH)
        total = 0.0
        for _ in range(EPISODE_HOURS):
            state = (soc_level(soc, levels), traces.hour[rows], sun[rows], price[rows])
            explore = rng.random(BATCH) < epsilon
            action = np.where(explore, rng.integers(len(ACTIONS), size=BATCH), q[state].argmax(axis=-1))
            reward, new_soc = _play(action, soc, traces, rows, eco)
            rows = rows + 1
            next_state = (soc_level(new_soc, levels), traces.hour[rows], sun[rows], price[rows])
            target = reward + cfg.gamma * q[next_state].max(axis=-1)
            index = (*state, action)
            # Mise à jour du TP pour chaque transition vécue (moyennée si deux épisodes du lot
            # sont dans la même case au même moment).
            np.add.at(q, index, cfg.alpha * (target - q[index]) / _duplicates(index, shape))
            np.add.at(visits, index, 1)
            soc, total = new_soc, total + reward.sum()
        curve.append(float(total / BATCH / (EPISODE_HOURS / 24)))
    return QResult(q, visits, curve)


def _play(action: np.ndarray, soc: np.ndarray, traces: Traces, rows: np.ndarray, eco: Economics):
    """Fait vivre une heure à chaque épisode, selon l'action choisie par chacun."""
    reward, new_soc = np.zeros(len(soc)), soc.copy()
    for a in range(len(ACTIONS)):
        chosen = action == a
        reward[chosen], new_soc[chosen] = hour_outcome(a, soc[chosen], traces, rows[chosen], eco)
    return reward, new_soc


def _remaining_hours(has_next: np.ndarray) -> np.ndarray:
    """Nombre d'heures consécutives disponibles après chaque ligne (même maison)."""
    ends = np.flatnonzero(~has_next)
    rows = np.arange(len(has_next))
    return ends[np.searchsorted(ends, rows)] - rows


def _duplicates(index: tuple, shape: tuple) -> np.ndarray:
    """Combien d'épisodes du lot mettent à jour la même case ?"""
    _, inverse, counts = np.unique(
        np.ravel_multi_index(index, shape), return_inverse=True, return_counts=True
    )
    return counts[inverse]


def merge_q_tables(results: list[QResult]) -> QResult:
    """RL FÉDÉRÉ [Parameter Server] : moyenne des Q-tables, pondérée par le nombre de visites.

    Chaque maison garde ses journées ; seule sa table (des scores, pas des habitudes) est envoyée.
    """
    visits = sum(r.visits for r in results)
    total = sum(r.q * r.visits for r in results)
    return QResult(np.divide(total, visits, out=np.zeros_like(total), where=visits > 0), visits)


def federated_q_learning(
    private: list[Traces], eco: Economics, cfg: RLCfg, episodes: int, rounds: int = 8
) -> QResult:
    """Plusieurs tours : chaque maison repart de la table commune, apprend chez elle, puis partage."""
    share = max(1, episodes // (rounds * len(private)))
    common: QResult | None = None
    for r in range(rounds):
        window = (r / rounds, (r + 1) / rounds)
        start = common.q if common else None
        local = [
            train_q_learning(t, eco, cfg, share, 100 * r + k, start, window) for k, t in enumerate(private)
        ]
        merged = merge_q_tables(local)
        if common:  # une case que personne n'a revue garde son ancienne valeur
            merged.q = np.where(merged.visits > 0, merged.q, common.q)
            merged.visits += common.visits
        common = merged
    return common


def evaluate_policy(
    policy: np.ndarray, traces: Traces, eco: Economics, soc0: float = 0.3
) -> dict[str, float]:
    """Phase d'ÉVALUATION : la politique est suivie sans exploration, maison par maison."""
    levels = policy.shape[0]
    sun, price = sun_level(traces.sun), price_level(traces.price)
    rows = np.flatnonzero(np.r_[True, ~traces.has_next[:-1]])  # première heure de chaque maison
    length = int(_remaining_hours(traces.has_next)[rows].min())
    soc, gain, discharged = np.full(len(rows), soc0), 0.0, 0.0
    for _ in range(length):
        action = policy[soc_level(soc, levels), traces.hour[rows], sun[rows], price[rows]]
        reward, new_soc = _play(action, soc, traces, rows, eco)
        gain += reward.sum()
        discharged += np.maximum(0, soc - new_soc).sum() * eco.one_way_efficiency
        soc, rows = new_soc, rows + 1
    house_days = len(soc) * length / 24
    return {"gain_dh_par_kwh_j": float(gain / house_days), "cycles_j": float(discharged / house_days)}
