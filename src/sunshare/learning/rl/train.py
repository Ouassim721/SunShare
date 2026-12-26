"""Apprend la politique de batterie ; compare programmation dynamique et Q-Learning (F6, D7).

    python -m sunshare.learning.rl.train

Écrit models/battery_policy_{dp,q_learning}.npz et experiments/results/rl/*.csv|json.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from sunshare.agents.base import Action
from sunshare.core.config import MODELS_DIR, QUICK, RESULTS_DIR, load_settings
from sunshare.learning.rl.dynamic_programming import policy_iteration, value_iteration
from sunshare.learning.rl.mdp import ACTIONS, BatteryMDP, Economics
from sunshare.learning.rl.policy import FILES
from sunshare.learning.rl.q_learning import evaluate_policy, federated_q_learning, train_q_learning
from sunshare.learning.rl.traces import Traces, collect

# Journées d'apprentissage et de test séparées. Passage rapide : un tiers des journées, pour vérifier la chaîne.
TRAIN_SEEDS, TEST_SEEDS = range(101, 103 if QUICK else 107), range(201, 204)


def simple_rule(shape: tuple) -> np.ndarray:
    """B0 écrite comme une table : charger s'il y a du soleil, sinon décharger."""
    policy = np.full(shape, ACTIONS.index(Action.DISCHARGE))
    policy[:, :, 1:, :] = ACTIONS.index(Action.CHARGE)
    return policy


def only_house(traces: Traces, house: int) -> Traces:
    """Les seules journées d'une maison (ses données privées)."""
    keep = traces.house == house
    return Traces(**{name: values[keep] for name, values in vars(traces).items()})


def main() -> dict:
    """Apprentissage, vérifications et sauvegardes."""
    settings = load_settings("C6", "usure_batteries")
    cfg, eco = settings.rl, Economics.from_settings(settings)
    train, test = collect(TRAIN_SEEDS), collect(TEST_SEEDS)
    print(f"{len(train)} heures d'apprentissage, {len(test)} heures de test", flush=True)

    mdp = BatteryMDP(train, eco, cfg.soc_levels, cfg.outlook_edges)
    by_value, by_policy = value_iteration(mdp, cfg.gamma), policy_iteration(mdp, cfg.gamma)
    same = float((by_value.policy == by_policy.policy)[mdp.observed].mean())
    print(f"Value Iteration : {len(by_value.deltas)} itérations ; Policy Iteration : {len(by_policy.deltas)}")
    print(f"Politiques identiques : {same:.1%} des états", flush=True)

    learned = train_q_learning(train, eco, cfg, cfg.training_episodes)
    private = [only_house(train, h) for h in np.unique(train.house)]
    share = max(1, cfg.training_episodes // len(private))  # même nombre total d'épisodes
    alone = [train_q_learning(t, eco, cfg, share, seed=k) for k, t in enumerate(private)]
    federated = federated_q_learning(private, eco, cfg, cfg.training_episodes)

    dp_policy = by_value.policy.reshape(mdp.shape)
    seen = learned.visits.sum(axis=-1) > 0
    q_policy = np.where(seen, learned.policy, dp_policy)
    candidates = {
        "Règle simple (B0)": simple_rule(mdp.shape),
        "Q-Learning fédéré": federated.policy,
        "Q-Learning": q_policy,
        "Programmation dynamique": dp_policy,
    }
    table = pd.DataFrame([{"politique": n} | evaluate_policy(p, test, eco) for n, p in candidates.items()])
    lonely = pd.DataFrame([evaluate_policy(a.policy, test, eco) for a in alone]).mean()
    table.loc[len(table)] = {"politique": "Q-Learning d'une maison seule (moyenne)", **lonely}
    print(table.to_string(index=False), flush=True)
    frequency = learned.visits.sum(axis=-1)  # accord pondéré par la fréquence des états
    agreement = float((frequency * (q_policy == dp_policy)).sum() / frequency.sum())
    # Beaucoup de choix se valent (ex. attendre ou vendre quand personne n'achète) : on compte aussi
    # les états où l'action apprise coûte moins de 0,02 DH/kWh par rapport à l'optimum de la PD.
    dp_q = by_value.q.reshape(*mdp.shape, len(ACTIONS))
    regret = dp_q.max(axis=-1) - np.take_along_axis(dp_q, q_policy[..., None], axis=-1)[..., 0]
    near_optimal = float((frequency * (regret < 0.02)).sum() / frequency.sum())

    observed = mdp.observed.reshape(mdp.shape)
    MODELS_DIR.mkdir(exist_ok=True)
    value = by_value.value.reshape(mdp.shape).astype(np.float32)
    np.savez_compressed(MODELS_DIR / FILES["B3-PD"], policy=dp_policy, known=observed, value=value)
    np.savez_compressed(
        MODELS_DIR / FILES["B3"], policy=q_policy, known=seen | observed, q=learned.q.astype(np.float32)
    )
    folder = RESULTS_DIR / "rl"
    folder.mkdir(parents=True, exist_ok=True)
    table.to_csv(folder / "offline_scores.csv", index=False)
    deltas = pd.DataFrame({"iteration": range(1, len(by_value.deltas) + 1), "delta": by_value.deltas})
    deltas.to_csv(folder / "value_iteration.csv", index=False)
    curve = pd.DataFrame({"lot": range(1, len(learned.curve) + 1), "gain": learned.curve})
    curve.to_csv(folder / "q_learning_curve.csv", index=False)
    facts = {
        "etats": mdp.n_states,
        "etats_observes": int(mdp.observed.sum()),
        "iterations_valeur": len(by_value.deltas),
        "iterations_politique": len(by_policy.deltas),
        "accord_vi_pi": same,
        "accord_ql_pd": agreement,
        "ql_quasi_optimal": near_optimal,
        "episodes": cfg.training_episodes,
    }
    (folder / "facts.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")
    print(facts)
    return facts


if __name__ == "__main__":
    main()
