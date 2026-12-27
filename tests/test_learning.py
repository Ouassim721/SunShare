"""Apprentissage : programmation dynamique, Q-Learning et prévision fédérée (D5, D7 ; P5, P7)."""

from __future__ import annotations

import inspect
from dataclasses import replace
from functools import lru_cache

import numpy as np
import pytest

from sunshare.core.config import load_settings
from sunshare.learning.federated.client import FederatedClient
from sunshare.learning.federated.parameter_server import ParameterServer, federated_average
from sunshare.learning.forecasting.dataset import build_federated_dataset, pool
from sunshare.learning.forecasting.network import NumpyForecastNet
from sunshare.learning.rl.dynamic_programming import policy_iteration, q_values, value_iteration
from sunshare.learning.rl.mdp import BatteryMDP, Economics, between_levels, hour_outcome
from sunshare.learning.rl.q_learning import epsilon_at, evaluate_policy, train_q_learning
from sunshare.learning.rl.traces import record_traces


@lru_cache(maxsize=1)
def small_problem():
    """Un petit MDP réel : quatre jours de simulation (un épisode d'apprentissage dure 48 h)."""
    settings = load_settings("C6", "usure_batteries")
    traces = record_traces(1, "ete", 4)
    eco = Economics.from_settings(settings)
    return settings, traces, eco, BatteryMDP(traces, eco, settings.rl.soc_levels)


# --- Programmation dynamique [Cours PD] ---------------------------------------------------------------


def test_transition_probabilities_sum_to_one():
    """P(s'|s,a) est une loi de probabilité pour chaque état observé ; un état jamais vu reste vide."""
    *_, mdp = small_problem()
    assert mdp.observed.any()
    for matrix in mdp.P:
        totals = np.asarray(matrix.sum(axis=1)).ravel()
        assert np.allclose(totals[mdp.observed], 1.0)
        assert np.allclose(totals[~mdp.observed], 0.0)


def test_value_and_policy_iteration_agree():
    """Les deux algorithmes du cours trouvent la même politique optimale."""
    settings, _, _, mdp = small_problem()
    by_value = value_iteration(mdp, settings.rl.gamma)
    by_policy = policy_iteration(mdp, settings.rl.gamma)
    assert np.allclose(by_value.value, by_policy.value, atol=1e-5)
    assert (by_value.policy == by_policy.policy)[mdp.observed].mean() > 0.99


def test_bellman_equation_holds():
    """À l'optimum : V*(s) = max_a [ R(s,a) + gamma somme P V* ]."""
    settings, _, _, mdp = small_problem()
    solution = value_iteration(mdp, settings.rl.gamma)
    best = q_values(mdp, solution.value, settings.rl.gamma).max(axis=-1)
    assert np.abs(best - solution.value).max() < 1e-6


def test_value_iteration_contracts():
    """L'écart diminue d'un facteur gamma au moins à chaque balayage (contraction)."""
    settings, _, _, mdp = small_problem()
    deltas = np.array(value_iteration(mdp, settings.rl.gamma).deltas)
    assert (deltas[1:] <= settings.rl.gamma * deltas[:-1] + 1e-12).all()


# --- Q-Learning [TP] --------------------------------------------------------------------------------------


def test_exploration_decreases():
    cfg = small_problem()[0].rl
    assert epsilon_at(0.0, cfg) == pytest.approx(cfg.epsilon_start)
    assert epsilon_at(1.0, cfg) == pytest.approx(cfg.epsilon_min)
    assert epsilon_at(0.2, cfg) > epsilon_at(0.6, cfg)


def test_q_learning_improves_and_stays_below_optimum():
    """L'apprentissage bat « ne rien apprendre » et ne dépasse pas la politique optimale du modèle."""
    settings, traces, eco, mdp = small_problem()
    learned = train_q_learning(traces, eco, settings.rl, 4000)
    untrained = np.full(mdp.shape, 3)  # attendre toujours
    gain = evaluate_policy(learned.policy, traces, eco)["gain_dh_par_kwh_j"]
    assert gain > evaluate_policy(untrained, traces, eco)["gain_dh_par_kwh_j"]
    optimal = value_iteration(mdp, settings.rl.gamma).policy.reshape(mdp.shape)
    assert gain <= evaluate_policy(optimal, traces, eco)["gain_dh_par_kwh_j"] + 0.05


# --- Prévision fédérée [Cours Architectures — Parameter Server] ----------------------------------------------


def test_fedavg_is_the_weighted_mean():
    a, b = [np.array([0.0, 2.0])], [np.array([4.0, 6.0])]
    assert np.allclose(federated_average([(a, 1), (b, 3)])[0], [3.0, 5.0])


def test_asynchronous_server_trusts_stale_updates_less():
    """Un envoi calculé sur un vieux modèle pèse moins qu'un envoi à jour."""

    def moved(delay: int) -> float:
        server = ParameterServer([np.zeros(1)])
        server.version = delay
        server.push_one([np.ones(1)], based_on=0)
        return float(server.weights[0][0])

    assert moved(0) > moved(5) > 0


def test_federated_rounds_reduce_the_error():
    """Trois tours de FedAvg améliorent la prévision, sans qu'aucune donnée ne quitte les maisons."""
    houses = build_federated_dataset()[:6]
    clients = [FederatedClient(h, k) for k, h in enumerate(houses)]
    weights = NumpyForecastNet().weights
    before = np.mean([c.evaluate(weights) for c in clients])
    for _ in range(3):
        weights = federated_average([c.train(weights, 1) for c in clients])
    assert np.mean([c.evaluate(weights) for c in clients]) < before


def test_client_never_exposes_raw_data():
    """Les seules méthodes publiques du client : apprendre (paramètres) et évaluer (un nombre)."""
    public = {n for n, _ in inspect.getmembers(FederatedClient, inspect.isfunction) if not n.startswith("_")}
    assert public == {"train", "evaluate"}
    house = build_federated_dataset()[0]
    weights, count = FederatedClient(house, 0).train(NumpyForecastNet().weights, 1)
    assert all(w.shape == v.shape for w, v in zip(weights, NumpyForecastNet().weights, strict=True))
    assert count == len(house.inputs["train"])


def test_no_leak_between_train_and_test():
    """Découpage chronologique : toute origine d'entraînement précède la validation, puis le test."""
    for house in build_federated_dataset()[:5]:
        o = house.origins
        assert o["train"].max() < o["validation"].min() <= o["validation"].max() < o["test"].min()
    inputs, targets = pool(build_federated_dataset()[:2], "test")
    assert len(inputs) == len(targets)


def test_levels_create_no_energy():
    """Une charge entre deux niveaux est partagée entre eux : la moyenne reste exacte."""
    soc = np.linspace(0.05, 0.95, 50)
    low, high, share = between_levels(soc, 10)
    assert np.allclose((low * (1 - share) + high * share + 0.5) / 10, soc)


def test_waiting_earns_nothing():
    """La récompense ne compte que l'effet de la batterie, pas la facture du foyer."""
    _, traces, eco, _ = small_problem()
    rows = np.arange(len(traces))
    reward, soc = hour_outcome(3, np.full(len(rows), 1.0), traces, rows, replace(eco, outage_cost=0.0))
    assert np.allclose(reward, 0) and np.allclose(soc, 1.0)
