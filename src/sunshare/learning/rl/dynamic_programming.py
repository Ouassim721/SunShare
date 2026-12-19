"""Programmation dynamique : le modèle (P, R) est connu, on CALCULE la politique optimale (F6, P7).

[Cours PD] Équation d'optimalité de Bellman :
    V*(s) = max_a [ R(s,a) + gamma x somme_s' P(s'|s,a) V*(s') ]

- Value Iteration : on applique cette équation à tous les états, encore et encore (mise à jour
  synchrone), jusqu'à ce que V ne bouge plus : Delta = max_s |V_nouveau - V_ancien| < theta.
- Policy Iteration : on alterne ÉVALUATION (que vaut la politique actuelle ?) et AMÉLIORATION
  (devenir glouton par rapport à cette valeur), jusqu'à ce que la politique soit stable.
Les deux doivent trouver la même politique : c'est vérifié par un test.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from sunshare.learning.rl.mdp import ACTIONS, BatteryMDP


@dataclass
class Solution:
    """Politique optimale, sa valeur, et la trace de la convergence (une mesure par itération)."""

    policy: np.ndarray
    value: np.ndarray
    q: np.ndarray
    deltas: list[float] = field(default_factory=list)


def q_values(mdp: BatteryMDP, value: np.ndarray, gamma: float) -> np.ndarray:
    """Q(s,a) = R(s,a) + gamma x somme_s' P(s'|s,a) V(s')."""
    return mdp.R + gamma * np.column_stack([p @ value for p in mdp.P])


def value_iteration(mdp: BatteryMDP, gamma: float, theta: float = 1e-8) -> Solution:
    """[Cours PD — Value Iteration]"""
    value, deltas = np.zeros(mdp.n_states), []
    while True:
        q = q_values(mdp, value, gamma)
        new_value = q.max(axis=1)  # opérateur de Bellman : la meilleure des actions
        deltas.append(float(np.abs(new_value - value).max()))
        value = new_value
        if deltas[-1] < theta:
            return Solution(q.argmax(axis=1), value, q, deltas)


def policy_evaluation(mdp: BatteryMDP, policy: np.ndarray, gamma: float, theta: float = 1e-9) -> np.ndarray:
    """Valeur d'une politique fixée, par itérations successives [Cours PD — évaluation de politique]."""
    value, states = np.zeros(mdp.n_states), np.arange(mdp.n_states)
    while True:
        new_value = q_values(mdp, value, gamma)[states, policy]
        if np.abs(new_value - value).max() < theta:
            return new_value
        value = new_value


def policy_iteration(mdp: BatteryMDP, gamma: float) -> Solution:
    """[Cours PD — Policy Iteration] `deltas` compte ici les états qui changent d'action."""
    policy, changes = np.full(mdp.n_states, len(ACTIONS) - 1), []  # départ : toujours attendre
    states = np.arange(mdp.n_states)
    while True:
        value = policy_evaluation(mdp, policy, gamma)
        q = q_values(mdp, value, gamma)
        better = q.argmax(axis=1)
        # On ne change d'action que si elle est vraiment meilleure (sinon on oscille entre ex æquo).
        changed = q[states, better] > q[states, policy] + 1e-8
        changes.append(float(changed.sum()))
        if not changed.any():
            return Solution(policy, value, q, changes)
        policy = np.where(changed, better, policy)
