"""Le quartier vu comme un graphe, et le passage à l'échelle : mesures vérifiées sur des cas connus (A7, A11)."""

from __future__ import annotations

import json

import networkx as nx
import numpy as np
import pytest

from sunshare.api.session import Session
from sunshare.core.config import RESULTS_DIR, load_settings
from sunshare.core.engine import NeighborhoodEngine
from sunshare.experiments import complexity, graph_study
from sunshare.graph.build import MessageCounter, communication_graph, physical_graph, trade_graph
from sunshare.graph.measures import (
    busiest,
    connected_share,
    describe,
    gossip_rounds,
    neighbour_weights,
    second_eigenvalue,
)

SUMMER = "journee_ete_ensoleillee"


def weighted(graph: nx.Graph) -> nx.Graph:
    nx.set_edge_attributes(graph, 1, "weight")
    return graph


def test_star_ring_and_complete_graphs():
    """Étoile, anneau, complet : la réponse est dans les livres."""
    star, ring, full = (weighted(g) for g in (nx.star_graph(9), nx.cycle_graph(10), nx.complete_graph(10)))
    assert busiest(star) == (0, 1.0) and describe(star)["intermediarite_max"] == pytest.approx(1)
    assert describe(star)["articulations"] == 1 and describe(star)[
        "connectivite_algebrique"
    ] == pytest.approx(1)
    assert describe(ring)["articulations"] == 0
    assert describe(ring)["connectivite_algebrique"] == pytest.approx(2 - 2 * np.cos(2 * np.pi / 10))
    assert describe(full)["densite"] == 1 and describe(full)["intermediarite_max"] == 0
    assert describe(full)["connectivite_algebrique"] == pytest.approx(10)
    assert connected_share(star, range(1, 10), [0]) == pytest.approx(1 / 9)  # chacun seul
    assert connected_share(ring, range(10), [0]) == connected_share(full, range(10), [0]) == 1


def test_gossip_speed_follows_the_second_eigenvalue():
    names = [str(i) for i in range(12)]
    ring, full = nx.relabel_nodes(nx.cycle_graph(12), str), nx.relabel_nodes(nx.complete_graph(12), str)
    slow, fast = neighbour_weights(ring, names), neighbour_weights(full, names)
    assert second_eigenvalue(slow) == pytest.approx((1 + 2 * np.cos(2 * np.pi / 12)) / 3)
    assert second_eigenvalue(fast) == pytest.approx(0, abs=1e-9)
    start = np.arange(12.0)
    assert gossip_rounds(fast, start) == 1 < gossip_rounds(slow, start)


def test_metropolis_weights_keep_the_true_mean():
    """Poids égaux : la moyenne penche vers les plus reliés. Metropolis : colonnes de somme 1, moyenne exacte."""
    graph = nx.relabel_nodes(nx.star_graph(5), str)
    names, start = [str(i) for i in range(6)], np.array([6.0, 0, 0, 0, 0, 0])
    fair, naive = (neighbour_weights(graph, names, metropolis=m) for m in (True, False))
    assert fair.sum(axis=0) == pytest.approx(1) and fair.sum(axis=1) == pytest.approx(1)
    assert (np.linalg.matrix_power(fair, 500) @ start).mean() == pytest.approx(1)
    assert (np.linalg.matrix_power(naive, 500) @ start).mean() > 1.5


def test_graphs_of_a_real_day():
    """Le compteur voit tous les messages, les échanges sont ceux de la journée, le câblage relie tout le monde."""
    plan = graph_study.read_plan()
    graph, model = graph_study.observe(plan, ("centralisee", 1))
    assert busiest(graph) == ("agregateur", 1.0)
    model = graph_study.make_model(plan, "sunshare", 1)
    counter = MessageCounter(model)
    model.run()
    assert sum(counter.pairs.values()) == model.bus.stats.total
    assert communication_graph(counter).size(weight="weight") == model.bus.stats.total
    sold = sum(d["weight"] for *_, d in trade_graph(model).edges(data=True))
    assert sold == pytest.approx(sum(t.kwh for t in model.recorder.trades))
    wires = physical_graph(model)
    assert nx.is_connected(wires) and nx.is_tree(wires)


def test_consensus_messages_are_all_counted():
    plan = graph_study.read_plan()
    model = graph_study.make_model(plan, "consensus", 1)
    counter = MessageCounter(model)
    for _ in range(26):
        model.step()
    assert sum(counter.pairs.values()) == model.bus.stats.total


def test_published_graph_study():
    """Le centralisé passe entièrement par son serveur ; sans lui, plus personne n'est relié."""
    facts = json.loads((RESULTS_DIR / "graph" / "graphe.json").read_text(encoding="utf-8"))
    by = {a["cle"]: a for a in facts["architectures"]}
    assert facts["tirages"] >= 10
    assert by["centralisee"]["part"]["moyenne"] == 1 and by["centralisee"]["reste_connecte"]["moyenne"] < 0.1
    assert by["sunshare"]["part"]["moyenne"] < by["enchere"]["part"]["moyenne"] < 1
    assert all(a["reste_connecte"]["moyenne"] > 0.9 for k, a in by.items() if k != "centralisee")
    eigen = {t["cle"]: t["valeur_propre"]["moyenne"] for t in facts["topologies"]}
    assert eigen["complet"] < eigen["petit_monde"] < eigen["voisinage"] < eigen["anneau"] < 1


def test_the_busiest_node_can_be_cut_live():
    """Bouton du Laboratoire : le serveur en centralisé, le carnet en pair à pair, puis une maison élue."""
    session = Session()
    session.start("C6", SUMMER, compare="C3R")
    session.goto(12)
    session.intervene("fail_busiest")
    state = [session.step() for _ in range(3)][-1]
    assert state["hosts"]["marche"].startswith(("maison", "commerce", "ecole", "sante", "pompe"))
    assert state["other"]["server"] is False


def test_slope_on_a_known_power_law():
    sizes = [28, 56, 112, 224, 448, 896]
    table = np.array([[c * n**1.5 for n in sizes] for c in (1.0, 1.1, 0.9)])
    found = complexity.slope(sizes, table)
    assert found["valeur"] == 1.5 and found["intervalle"] == [1.5, 1.5]
    assert "suit la théorie" in complexity.comment(found, 1.5)
    assert "moins vite" in complexity.comment(found, 2.2) and "plus vite" in complexity.comment(found, 1.0)


def test_the_bigger_neighborhood_keeps_the_same_proportions():
    small, big = (
        NeighborhoodEngine(load_settings("C5", SUMMER, overrides=complexity.neighborhood(n)))
        for n in (28, 56)
    )
    assert len(big.specs) == 2 * len(small.specs) == 56
    assert big.transformer.capacity_kw == 2 * small.transformer.capacity_kw


def test_published_complexity():
    """A11 : chaque pente a son intervalle, et la conclusion ne dépasse pas la mesure."""
    facts = json.loads((RESULTS_DIR / "complexity" / "complexite.json").read_text(encoding="utf-8"))
    assert facts["tailles"][0] == 28 and facts["tailles"][-1] >= 800
    for a in facts["algorithmes"]:
        low, high = a["pente"]["intervalle"]
        assert low <= a["pente"]["valeur"] <= high and a["commentaire"]
        assert len(a["temps_ms"]["moyenne"]) == len(a["theorie_ms"]) == len(facts["tailles"])
    slowest = max(a["temps_ms"]["moyenne"][-1] for a in facts["algorithmes"])
    assert ("n'est donc pas un argument" in facts["phrase"]) == (slowest < 15 * 60 * 1000)
