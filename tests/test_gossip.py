"""Commérage : une vraie moyenne, sans serveur (A15)."""

from __future__ import annotations

import networkx as nx
import numpy as np
import pytest

from sunshare.graph.measures import neighbour_weights
from sunshare.learning.federated.client import FederatedClient
from sunshare.learning.federated.gossip import mix, run_gossip, run_server, without
from sunshare.learning.forecasting.dataset import build_federated_dataset


@pytest.fixture(scope="module")
def houses():
    return build_federated_dataset()[:6]


def clients(houses):
    return [FederatedClient(h, seed) for seed, h in enumerate(houses)]


def ignore(*_):
    return None


def test_mixing_keeps_the_mean():
    models = [[np.array([float(k), 2.0 * k])] for k in range(5)]
    mixed = mix(models, neighbour_weights(nx.cycle_graph(5), range(5), metropolis=True))
    assert np.mean([m[0] for m in mixed], axis=0) == pytest.approx([2.0, 4.0])
    assert np.ptp([m[0][0] for m in mixed]) < 4


def test_everybody_connected_is_the_federated_average(houses):
    """Tous reliés : un tour de commérage est exactement un tour de moyenne fédérée (même nombre d'exemples)."""
    gossip = run_gossip(clients(houses), 2, nx.complete_graph(len(houses)), ignore)
    server = run_server(clients(houses), 2, ignore)
    for mine, common in zip(gossip, server, strict=True):
        assert all(np.allclose(a, b) for a, b in zip(mine, common, strict=True))


def test_a_dead_server_stops_learning_a_dead_house_does_not(houses):
    def after(run) -> bool:
        seen = {}
        run(lambda number, models: seen.update({number: [m[0].copy() for m in models]}))
        return [not np.array_equal(a, b) for a, b in zip(seen[1], seen[3], strict=True)]

    ring = nx.cycle_graph(len(houses))
    assert not any(after(lambda watch: run_server(clients(houses), 3, watch, fail_round=1)))
    assert (
        sum(after(lambda watch: run_gossip(clients(houses), 3, ring, watch, fail_round=1))) == len(houses) - 1
    )


def test_the_survivors_still_average_exactly():
    links = without(nx.cycle_graph(5), 0, 5)
    assert (
        links[0, 0] == 1
        and links.sum(axis=0) == pytest.approx(np.ones(5))
        and links.sum(axis=1) == pytest.approx(np.ones(5))
    )
