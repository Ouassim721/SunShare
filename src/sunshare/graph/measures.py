"""Mesures de graphe : qui est central, qui est indispensable, à quelle vitesse l'information circule (A7).

[Théorie des graphes]
- centralité d'intermédiarité : part des plus courts chemins qui passent par un nœud ;
- point d'articulation : nœud dont le retrait coupe le graphe en morceaux ;
- connectivité algébrique : deuxième valeur propre du laplacien ; zéro si le graphe est coupé ;
- deuxième valeur propre d'une matrice de voisinage : plus elle est proche de 1, plus le bavardage converge
  lentement (l'écart au consensus est multiplié par elle à chaque tour).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

import networkx as nx
import numpy as np


def busiest(graph: nx.Graph) -> tuple[str, float]:
    """Nœud qui envoie ou reçoit le plus de messages, et la part du total qui passe par lui."""
    total = graph.size(weight="weight")
    name, load = max(graph.degree(weight="weight"), key=lambda x: x[1])
    return name, float(load / total) if total else 0.0


def describe(graph: nx.Graph) -> dict[str, float]:
    """Indicateurs d'ensemble d'un graphe non orienté."""
    graph = graph.subgraph([n for n, d in graph.degree() if d]).copy()  # sans les nœuds qui ne parlent jamais
    if graph.number_of_nodes() < 3:
        return dict.fromkeys(
            ("noeuds", "liens", "densite", "regroupement", "articulations", "connectivite_algebrique",
             "intermediarite_max", "part_noeud_charge"), 0.0)  # fmt: skip
    between = nx.betweenness_centrality(graph)
    laplacian = nx.laplacian_matrix(graph, weight=None).toarray().astype(float)
    return {
        "noeuds": graph.number_of_nodes(), "liens": graph.number_of_edges(), "densite": nx.density(graph),
        "regroupement": nx.average_clustering(graph),
        "articulations": len(list(nx.articulation_points(graph))),
        "connectivite_algebrique": float(max(0.0, np.linalg.eigvalsh(laplacian)[1])),
        "intermediarite_max": max(between.values()), "part_noeud_charge": busiest(graph)[1],
    }  # fmt: skip


def connected_share(graph: nx.Graph, houses: Iterable[str], removed: Iterable[str]) -> float:
    """Part des maisons restantes qui peuvent encore se parler, directement ou non, après un retrait."""
    gone = set(removed)
    left = set(houses) - gone
    if not left:
        return 0.0
    rest = graph.subgraph(set(graph) - gone)
    return max((len(c & left) for c in nx.connected_components(rest)), default=0) / len(left)


def second_eigenvalue(links: np.ndarray) -> float:
    """Module de la deuxième valeur propre d'une matrice de voisinage (lignes de somme 1)."""
    return float(np.sort(np.abs(np.linalg.eigvals(links)))[-2])


def gossip_rounds(links: np.ndarray, start: np.ndarray, tolerance: float = 0.01, limit: int = 100_000) -> int:
    """Tours de bavardage avant que l'écart entre maisons tombe sous `tolerance` fois l'écart de départ."""
    values, first = start.astype(float), np.ptp(start)
    for count in range(limit):
        if np.ptp(values) <= tolerance * first:
            return count
        values = links @ values
    return limit


def neighbour_weights(graph: nx.Graph, names: Sequence[str], metropolis: bool = False) -> np.ndarray:
    """Matrice de voisinage. Poids égaux : simple, mais la moyenne penche vers les maisons les plus reliées.

    Poids de Metropolis : 1 / (1 + max des deux degrés). Lignes ET colonnes de somme 1 : moyenne exacte.
    """
    index = {n: i for i, n in enumerate(names)}
    links = np.zeros((len(names), len(names)))
    for a, b in graph.edges:
        weight = 1 / (1 + max(graph.degree[a], graph.degree[b])) if metropolis else 1.0
        links[index[a], index[b]] = links[index[b], index[a]] = weight
    if metropolis:
        np.fill_diagonal(links, 1 - links.sum(axis=1))
        return links
    np.fill_diagonal(links, 1.0)
    return links / links.sum(axis=1, keepdims=True)
