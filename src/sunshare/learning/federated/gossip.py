"""Commérage : apprendre ensemble sans serveur (résout P5 et P8 ; A15).

[Cours Architectures — Gossip Learning, P2P] Le Parameter Server est un nœud central : s'il tombe,
l'apprentissage s'arrête. Ici, chaque maison garde SON modèle. À chaque tour :
    1. elle l'améliore avec ses propres données ;
    2. elle en échange les paramètres avec ses voisins et fait la moyenne :  w_i <- somme_j  a_ij x w_j

Les poids a_ij de Metropolis donnent une vraie moyenne : aucune maison ne compte plus qu'une autre.
Sans voisin, c'est l'apprentissage local ; avec tout le monde pour voisin, c'est la moyenne fédérée.
"""

from __future__ import annotations

from collections.abc import Callable

import networkx as nx
import numpy as np

from sunshare.graph.measures import neighbour_weights
from sunshare.learning.federated.client import FederatedClient
from sunshare.learning.federated.parameter_server import LOCAL_EPOCHS, ParameterServer
from sunshare.learning.forecasting.network import NumpyForecastNet, Weights

Watcher = Callable[[int, list[Weights]], None]  # appelé après chaque tour, avec le modèle de chaque maison


def mix(models: list[Weights], links: np.ndarray) -> list[Weights]:
    """Chaque maison remplace son modèle par la moyenne pondérée de son voisinage."""
    layers = [np.stack(versions) for versions in zip(*models, strict=True)]
    mixed = [np.tensordot(links, layer, axes=1) for layer in layers]
    return [[layer[i] for layer in mixed] for i in range(len(models))]


def without(graph: nx.Graph, gone: int, count: int) -> np.ndarray:
    """Voisinage quand une maison ne répond plus : elle garde son modèle, les autres s'adaptent."""
    left = graph.copy()
    left.remove_edges_from(list(graph.edges(gone)))
    return neighbour_weights(left, range(count), metropolis=True)


def run_gossip(
    clients: list[FederatedClient],
    rounds: int,
    graph: nx.Graph,
    watch: Watcher,
    fail_round: int | None = None,
) -> list[Weights]:
    """Apprentissage par commérage ; la maison la plus reliée se tait après `fail_round` tours."""
    count = len(clients)
    models = [NumpyForecastNet().weights for _ in clients]
    links, gone = neighbour_weights(graph, range(count), metropolis=True), None
    watch(0, models)
    for number in range(1, rounds + 1):
        if number - 1 == fail_round:
            gone = max(graph, key=lambda node: (graph.degree[node], -node))
            links = without(graph, gone, count)
        models = [
            w if k == gone else client.train(w, LOCAL_EPOCHS)[0]
            for k, (client, w) in enumerate(zip(clients, models, strict=True))
        ]
        models = mix(models, links)
        watch(number, models)
    return models


def run_server(
    clients: list[FederatedClient], rounds: int, watch: Watcher, rng: np.random.Generator | None = None,
    fail_round: int | None = None,
) -> list[Weights]:  # fmt: skip
    """Le même apprentissage avec un serveur : synchrone, ou asynchrone si `rng` tire l'ordre des envois.

    Après la panne du serveur, chaque maison garde le dernier modèle reçu : apprendre seule longtemps le dégraderait.
    """
    server, count = ParameterServer(NumpyForecastNet().weights), len(clients)
    pulled = [server.pull() for _ in clients]
    models = [weights for weights, _ in pulled]
    watch(0, models)
    for number in range(1, rounds + 1):
        if fail_round is not None and number > fail_round:
            pass
        elif rng is None:
            server.push_all([client.train(server.weights, LOCAL_EPOCHS) for client in clients])
            models = [server.weights] * count
        else:
            for k in rng.permutation(count):
                weights, version = pulled[k]
                server.push_one(clients[k].train(weights, LOCAL_EPOCHS)[0], version)
                pulled[k] = server.pull()
            models = [server.weights] * count
        watch(number, models)
    return models
