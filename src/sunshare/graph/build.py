"""Trois graphes du même quartier : communication, échanges d'énergie, réseau physique (A7).

Résout une question de preuve : « point unique de défaillance » est une phrase ; dans un graphe, c'est une mesure.
[Cours Architectures — étoile, pair à pair, gossip] Une architecture distribuée EST un graphe.
"""

from __future__ import annotations

from collections import Counter

import networkx as nx

from sunshare.core.engine import NeighborhoodEngine


class MessageCounter:
    """Compte les messages par couple (émetteur, récepteur), sans modifier le moteur."""

    def __init__(self, model: NeighborhoodEngine) -> None:
        self.model, self.pairs = model, Counter()
        original, rounds = model.bus.send, model.settings.market.consensus_rounds

        def send(message) -> None:
            # Le consensus envoie son dernier tour et compte les autres d'un bloc (market/consensus.py).
            weight = rounds if message.conversation_id.startswith("gossip-") else 1
            self.pairs[message.sender, message.receiver] += weight
            original(message)

        model.bus.send = send


def communication_graph(counter: MessageCounter) -> nx.Graph:
    """Un lien par couple d'agents qui se parlent ; `weight` : messages dans les deux sens."""
    graph = nx.Graph()
    graph.add_nodes_from(a.id for a in counter.model.trading_agents)
    for (sender, receiver), count in counter.pairs.items():
        if sender != receiver:
            old = graph.edges[sender, receiver]["weight"] if graph.has_edge(sender, receiver) else 0
            graph.add_edge(sender, receiver, weight=old + count)
    return graph


def trade_graph(model: NeighborhoodEngine) -> nx.DiGraph:
    """Qui vend à qui sur la journée ; `weight` : énergie livrée en kWh."""
    graph = nx.DiGraph()
    graph.add_nodes_from(a.id for a in model.trading_agents)
    for t in model.recorder.trades:
        old = graph.edges[t.seller, t.buyer]["weight"] if graph.has_edge(t.seller, t.buyer) else 0.0
        graph.add_edge(t.seller, t.buyer, weight=old + t.kwh)
    return graph


def physical_graph(model: NeighborhoodEngine) -> nx.Graph:
    """Le câblage : réseau national, transformateur, une rue pour deux rangées, puis chaque bâtiment."""
    graph = nx.Graph([("réseau national", "poste")])
    for spec in model.specs:
        street = f"rue {spec.row // 2 + 1}"
        graph.add_edge("poste", street)
        graph.add_edge(street, spec.id)
    if model.community_battery:
        graph.add_edge("poste", model.community_battery.id)
    return graph
