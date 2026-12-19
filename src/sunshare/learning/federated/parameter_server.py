"""Parameter Server : apprentissage fédéré des prévisions (F8 ; résout P5 — vie privée).

[Cours Architectures — Parameter Server] Le serveur garde les paramètres globaux. Les maisons font
`pull` (recevoir), apprennent chez elles, puis `push` (renvoyer). Les données ne bougent jamais.

FedAvg [McMahan et al., 2017], mode SYNCHRONE :
    w_global = somme_k ( n_k / n ) x w_k        (moyenne pondérée par le nombre d'exemples n_k)
    + tours cohérents ; - il faut attendre la maison la plus lente.
Mode ASYNCHRONE : chaque envoi est intégré dès son arrivée,
    w_global = (1 - a) x w_global + a x w_k     (a diminue si la maison a travaillé sur un vieux modèle)
    + personne n'attend ; - paramètres parfois périmés (staleness).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from sunshare.learning.federated.client import FederatedClient
from sunshare.learning.forecasting.dataset import HouseData
from sunshare.learning.forecasting.network import NumpyForecastNet, Weights

LOCAL_EPOCHS = 1  # passages locaux par tour ; choisis sur la validation (testés : 1 et 2)
ASYNC_MIXING = 0.15


def federated_average(updates: list[tuple[Weights, int]]) -> Weights:
    """FedAvg : moyenne des paramètres, pondérée par la quantité de données de chaque maison."""
    total = sum(count for _, count in updates)
    layers = zip(*[weights for weights, _ in updates], strict=True)
    shares = [count / total for _, count in updates]
    return [sum(share * layer for share, layer in zip(shares, versions, strict=True)) for versions in layers]


class ParameterServer:
    """État global : les paramètres du modèle et leur numéro de version."""

    def __init__(self, weights: Weights) -> None:
        self.weights, self.version = weights, 0

    def pull(self) -> tuple[Weights, int]:
        return self.weights, self.version

    def push_all(self, updates: list[tuple[Weights, int]]) -> int:
        """Synchrone : toutes les maisons ont répondu, on fait la moyenne."""
        self.weights = federated_average(updates)
        self.version += 1
        return self.version

    def push_one(self, weights: Weights, based_on: int) -> int:
        """Asynchrone : on mélange tout de suite, avec moins de poids si l'envoi est périmé."""
        staleness = self.version - based_on
        mixing = ASYNC_MIXING / np.sqrt(1 + staleness)
        self.weights = [
            (1 - mixing) * old + mixing * new for old, new in zip(self.weights, weights, strict=True)
        ]
        self.version += 1
        return self.version


@dataclass
class FederatedRun:
    """Résultat d'un apprentissage fédéré."""

    weights: Weights
    seconds: float
    history: list[dict] = field(default_factory=list)  # tour, durée, erreur de validation


def run_federated(
    houses: list[HouseData], rounds: int, modes: tuple[str, ...] = ("sync",), slow_s: float = 0.15
) -> dict[str, FederatedRun]:
    """Entraîne le modèle global avec Ray : un acteur serveur et un acteur par maison.

    Deux maisons sont volontairement lentes (`slow_s` par tour) pour comparer synchrone et asynchrone.
    Renvoie un résultat par mode demandé ("sync", "async").
    """
    import ray

    if not ray.is_initialized():
        ray.init(num_cpus=8, include_dashboard=False, log_to_driver=False, logging_level="ERROR")
    remote_client = ray.remote(num_cpus=8 / max(len(houses), 8))(FederatedClient)
    clients = [remote_client.remote(h, k, slow_s if k < 2 else 0.0) for k, h in enumerate(houses)]
    results = {}
    for mode in modes:
        server = ray.remote(num_cpus=0)(ParameterServer).remote(NumpyForecastNet().weights)
        results[mode] = _train(ray, server, clients, rounds, mode)
        ray.kill(server)
    for client in clients:
        ray.kill(client)
    return results


def _train(ray, server, clients: list, rounds: int, mode: str) -> FederatedRun:
    """Boucle d'apprentissage : `rounds` tours synchrones, ou autant d'envois asynchrones."""
    first, _ = ray.get(server.pull.remote())
    history = [{"tour": 0, "secondes": 0.0, "mae_pct": _validate(ray, clients, first)}]
    evaluating, start = 0.0, time.perf_counter()

    def log(number: int) -> None:
        """Mesure l'erreur sans compter ce temps dans la durée d'apprentissage."""
        nonlocal evaluating
        before = time.perf_counter()
        weights, _ = ray.get(server.pull.remote())
        error = _validate(ray, clients, weights)
        history.append({"tour": number, "secondes": before - start - evaluating, "mae_pct": error})
        evaluating += time.perf_counter() - before

    if mode == "sync":
        for number in range(1, rounds + 1):
            weights, _ = ray.get(server.pull.remote())
            shared = ray.put(weights)  # un seul exemplaire en mémoire partagée (Ray object store)
            updates = ray.get([c.train.remote(shared, LOCAL_EPOCHS) for c in clients])
            ray.get(server.push_all.remote(updates))
            log(number)
    else:
        working = {}
        for client in clients:
            weights, version = ray.get(server.pull.remote())
            working[client.train.remote(weights, LOCAL_EPOCHS)] = (client, version)
        for pushed in range(1, rounds * len(clients) + 1):
            done, _ = ray.wait(list(working), num_returns=1)  # la première prête, sans attendre les autres
            client, version = working.pop(done[0])
            weights, _ = ray.get(done[0])
            ray.get(server.push_one.remote(weights, version))
            weights, version = ray.get(server.pull.remote())
            working[client.train.remote(weights, LOCAL_EPOCHS)] = (client, version)
            if pushed % len(clients) == 0:
                log(pushed // len(clients))
        ray.wait(list(working), num_returns=len(working), timeout=10)
    final, _ = ray.get(server.pull.remote())
    return FederatedRun([np.array(w) for w in final], history[-1]["secondes"], history)


def _validate(ray, clients: list, weights: Weights) -> float:
    """Chaque maison calcule son erreur chez elle et n'envoie qu'un nombre."""
    return float(np.mean(ray.get([c.evaluate.remote(weights) for c in clients])))
