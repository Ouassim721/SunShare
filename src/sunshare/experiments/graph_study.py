"""Étude du quartier comme un graphe : centralité, retrait de nœuds, topologies du consensus (A7).

    python -m sunshare.experiments.graph_study    ->  experiments/results/graph/graphe.json

Retirer un nœud : l'agent devient muet et sourd dès 7 h, et n'achète ni ne vend plus rien. La maison garde son
courant : elle se rabat sur le réseau national. On mesure le graphe qui reste ET le coût du quartier, car un
graphe encore connexe peut avoir perdu son marché.
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from typing import Any

import networkx as nx
import numpy as np
import yaml

from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR, deep_merge, load_settings
from sunshare.core.engine import NeighborhoodEngine
from sunshare.core.seeds import rng_for
from sunshare.experiments.runner_ray import WORKERS
from sunshare.experiments.statistics import mean_interval
from sunshare.graph.build import MessageCounter, communication_graph, physical_graph, trade_graph
from sunshare.graph.measures import (
    busiest,
    connected_share,
    describe,
    gossip_rounds,
    neighbour_weights,
    second_eigenvalue,
)
from sunshare.metrics.summary import summarize

FOLDER = RESULTS_DIR / "graph"
COST = "cout_total_dh_j"


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "graphe.yaml").read_text(encoding="utf-8"))
    if QUICK:
        plan["seeds"], plan["retrait"]["parts"] = 2, [0.0, 0.4]
    return plan


def make_model(plan: dict[str, Any], architecture: str, seed: int) -> NeighborhoodEngine:
    spec = plan["architectures"][architecture]
    overrides = deep_merge(spec.get("reglages", {}), {"simulation": {"seed": seed}})
    return NeighborhoodEngine(load_settings(spec["configuration"], plan["scenario"], overrides=overrides))


def observe(plan: dict[str, Any], job: tuple[str, int]) -> tuple[nx.Graph, NeighborhoodEngine]:
    """Une journée normale, en notant qui parle à qui."""
    model = make_model(plan, *job)
    counter = MessageCounter(model)
    model.run()
    return communication_graph(counter), model


def mute(model: NeighborhoodEngine, names: set[str]) -> None:
    """Rend des agents muets et sourds ; un service commun tombe comme dans l'étude des pannes (A10)."""
    for role in ("marche", "transformateur", "solidarite"):
        if role in names:
            model.fail_service(role)
    if "agregateur" in names or (model.aggregator and model.aggregator.id in names):
        model.fail_aggregator()
    for agent in model.trading_agents:
        if agent.id in names:
            model.bus.handlers.pop(agent.id, None)
            agent.send = lambda message: None
            agent.make_orders = lambda ctx: []


def one_day(plan: dict[str, Any], job: tuple[str, int]) -> dict[str, Any]:
    """Mesures d'une architecture et d'un tirage ; le premier tirage garde aussi son graphe, pour l'écran."""
    architecture, seed = job
    graph, model = observe(plan, job)
    hub, share = busiest(graph)
    houses = [a.id for a in model.trading_agents]
    out = {
        "architecture": architecture, "graine": seed, "mesures": describe(graph), "noeud": model.label_of(hub), "noeud_id": hub,
        "part": share, "reste_connecte": connected_share(graph, houses, [hub]),
        "messages_par_pas": model.bus.stats.total / model.t,
    }  # fmt: skip
    if seed == 1:
        between = nx.betweenness_centrality(graph)
        load = dict(graph.degree(weight="weight"))
        total = graph.size(weight="weight") or 1
        out["graphe"] = {
            "noeuds": [
                {"id": n, "nom": _label(model, n), "service": n not in houses, "centralite": round(between[n], 4),
                 "part": round(load[n] / total, 4)}
                for n in graph
            ],
            "liens": [[a, b, int(d["weight"])] for a, b, d in graph.edges(data=True)],
        }  # fmt: skip
        out["echanges"] = _trades(model)
        out["physique"] = describe(physical_graph(model))
    return out


NAMES = {"marche": "Carnet d'ordres", "transformateur": "Agent transformateur", "solidarite": "Guichet solidaire",
         "compteur": "Compteur", "reseau": "Réseau national", "batterie_commune": "Batterie commune"}  # fmt: skip


def _label(model: NeighborhoodEngine, name: str) -> str:
    if model.aggregator and name == model.aggregator.id:
        return "Serveur central"
    return NAMES.get(name, model.label_of(name))


def _trades(model: NeighborhoodEngine) -> dict[str, Any]:
    graph = trade_graph(model)
    sold = sorted((d for _, d in graph.out_degree(weight="weight")), reverse=True)
    total = sum(sold) or 1.0
    return {"liens": graph.number_of_edges(), "energie_kwh": round(total, 1), "part_trois_premiers_vendeurs": round(sum(sold[:3]) / total, 4)}  # fmt: skip


def removal(plan: dict[str, Any], job: tuple[str, int, float, bool]) -> tuple[float, float]:
    """Coût et part de maisons encore reliées, quand une part des agents se tait dès 7 h."""
    architecture, seed, part, targeted = job
    graph, model = observe(plan, (architecture, seed))
    houses = [a.id for a in model.trading_agents]
    nodes = [n for n in graph if n not in ("compteur", "reseau")]
    count = round(part * len(nodes))
    if targeted:
        between = nx.betweenness_centrality(graph)
        weight = dict(graph.degree(weight="weight"))
        order = sorted(nodes, key=lambda n: (-between[n], -weight[n], n))
    else:
        order = [nodes[i] for i in rng_for(seed, "retrait").permutation(len(nodes))]
    gone = set(order[:count])
    fresh = make_model(plan, architecture, seed)
    mute(fresh, gone)
    return float(summarize(fresh.run())[COST]), connected_share(graph, houses, gone)


def topology(plan: dict[str, Any], job: tuple[str, int]) -> dict[str, float]:
    """Le même consensus sur un autre voisinage : convergence théorique, convergence mesurée, coût."""
    name, seed = job
    model = make_model(plan, "consensus", seed)
    names = [a.id for a in model.trading_agents]
    near = nx.from_numpy_array(model.gossip_links(names, model.settings.market.neighbours) > 0)
    near.remove_edges_from(nx.selfloop_edges(near))
    small = plan["topologies"]["petit_monde"]
    graph = {
        "anneau": lambda: nx.cycle_graph(len(names)),
        "voisinage": lambda: near,
        "voisinage_metropolis": lambda: near,
        "petit_monde": lambda: nx.connected_watts_strogatz_graph(len(names), small["voisins"], small["reconnexion"], seed=seed),
        "complet": lambda: nx.complete_graph(len(names)),
    }[name]()  # fmt: skip
    graph = nx.relabel_nodes(graph, dict(enumerate(names)))
    links = neighbour_weights(graph, names, metropolis=name.endswith("metropolis"))
    model.gossip_links = lambda names, neighbours: links
    start = rng_for(seed, "bavardage").random(len(names))
    return {
        "valeur_propre": second_eigenvalue(links), "tours": gossip_rounds(links, start),
        "biais": float(abs((np.linalg.matrix_power(links, 2000) @ start).mean() - start.mean())),
        "liens": graph.number_of_edges(), COST: float(summarize(model.run())[COST]),
    }  # fmt: skip


TOPOLOGIES = {"anneau": "Anneau", "voisinage": "Voisinage actuel", "voisinage_metropolis": "Voisinage, poids de Metropolis",
              "petit_monde": "Petit monde", "complet": "Complet"}  # fmt: skip


def _summary(values: list[float]) -> dict[str, Any]:
    low, high = mean_interval(np.array(values, dtype=float))
    return {
        "moyenne": round(float(np.mean(values)), 4),
        "intervalle": [round(float(low), 4), round(float(high), 4)],
    }


def main() -> None:
    plan, start = read_plan(), time.perf_counter()
    seeds, kinds = range(1, plan["seeds"] + 1), list(plan["architectures"])
    cut = plan["retrait"]
    facts = {"tirages": plan["seeds"], "architectures": [], "retrait": {"parts": cut["parts"], "lignes": {}}}
    with ProcessPoolExecutor(WORKERS) as pool:
        days = list(pool.map(partial(one_day, plan), [(k, s) for k in kinds for s in seeds]))
        jobs = [(k, s, p, t) for k in kinds for t in (True, False) for p in cut["parts"] for s in seeds]
        removed = np.array(list(pool.map(partial(removal, plan), jobs, chunksize=2)))
        tops = list(pool.map(partial(topology, plan), [(n, s) for n in TOPOLOGIES for s in seeds]))
    removed = removed.reshape(len(kinds), 2, len(cut["parts"]), len(seeds), 2)
    for k, kind in enumerate(kinds):
        mine = [d for d in days if d["architecture"] == kind]
        facts["architectures"].append({
            "cle": kind, "nom": plan["architectures"][kind]["nom"], "noeud": mine[0]["graphe"]["noeuds"][
                [n["id"] for n in mine[0]["graphe"]["noeuds"]].index(mine[0]["noeud_id"])]["nom"], "noeud_id": mine[0]["noeud_id"],
            "part": _summary([d["part"] for d in mine]), "reste_connecte": _summary([d["reste_connecte"] for d in mine]),
            "messages_par_pas": _summary([d["messages_par_pas"] for d in mine]),
            "mesures": {m: _summary([d["mesures"][m] for d in mine]) for m in mine[0]["mesures"]},
            "graphe": mine[0]["graphe"], "echanges": mine[0]["echanges"], "physique": mine[0]["physique"],
        })  # fmt: skip
        facts["retrait"]["lignes"][kind] = {
            way: {
                "cout": _band(removed[k, w, :, :, 0]), "connexion": _band(100 * removed[k, w, :, :, 1]),
            }
            for w, way in enumerate(("cible", "hasard"))
        }  # fmt: skip
    facts["topologies"] = [
        {"cle": n, "nom": label} | {
            key: _summary([t[key] for t in tops[i * len(seeds) : (i + 1) * len(seeds)]]) for key in tops[0]}
        for i, (n, label) in enumerate(TOPOLOGIES.items())
    ]  # fmt: skip
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "graphe.json").write_text(
        json.dumps(facts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    for a in facts["architectures"]:
        print(f"{a['nom']:<24}{a['noeud']:<22} part {a['part']['moyenne']:.0%}, restent reliées {a['reste_connecte']['moyenne']:.0%}, "
              f"articulations {a['mesures']['articulations']['moyenne']:.1f}, coût retrait ciblé "
              f"{facts['retrait']['lignes'][a['cle']]['cible']['cout']['moyenne']}")  # fmt: skip
    for t in facts["topologies"]:
        print(f"{t['nom']:<32} lambda2 {t['valeur_propre']['moyenne']:.3f}, {t['tours']['moyenne']:.0f} tours, "
              f"{t[COST]['moyenne']:.1f} DH, biais {t['biais']['moyenne']:.3f}")  # fmt: skip
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


def _band(table: np.ndarray) -> dict[str, list[float]]:
    """Lignes : points ; colonnes : tirages."""
    low, high = mean_interval(table.T)
    return {
        "moyenne": table.mean(axis=1).round(2).tolist(),
        "bas": low.round(2).tolist(),
        "haut": high.round(2).tolist(),
    }


if __name__ == "__main__":
    main()
