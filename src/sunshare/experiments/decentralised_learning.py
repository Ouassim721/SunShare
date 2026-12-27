"""Faut-il un serveur pour apprendre ensemble ? Local, centralisé, fédéré et commérage (A15 ; P5, P8).

    python -m sunshare.experiments.decentralised_learning

Écrit experiments/results/learning/commerage.json. Les écarts se lisent foyer par foyer : l'intervalle vient du
rééchantillonnage des foyers, chacun étant d'abord moyenné sur les graines. [Cours Architectures — Gossip Learning]
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd
import yaml

from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR
from sunshare.core.seeds import rng_for
from sunshare.experiments.statistics import compare, mean_interval
from sunshare.learning.federated.client import FederatedClient
from sunshare.learning.federated.gossip import run_gossip, run_server
from sunshare.learning.forecasting.dataset import HouseData, build_federated_dataset, pool
from sunshare.learning.forecasting.evaluate import EPOCHS_CENTRAL, EPOCHS_LOCAL
from sunshare.learning.forecasting.network import NumpyForecastNet, Weights, weights_bytes

FOLDER = RESULTS_DIR / "learning"
NAMES = {
    "local": "Chacun seul", "sync": "Fédéré synchrone", "async": "Fédéré asynchrone",
    "anneau": "Commérage, anneau", "petit_monde": "Commérage, petit monde", "complet": "Commérage, tous reliés",
    "centralise": "Données centralisées",
}  # fmt: skip
SERVER = ("sync", "async")


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "commerage.yaml").read_text(encoding="utf-8"))
    return plan | {"graines": 2, "tours": 6} if QUICK else plan


def house_errors(houses: list[HouseData], models: list[Weights], part: str) -> list[float]:
    """Erreur à 24 h de chaque foyer avec SON modèle, en % de sa consommation moyenne."""
    out = []
    for house, weights in zip(houses, models, strict=True):
        net = NumpyForecastNet()
        net.weights = list(weights)
        scale, truth = house.scale[part][:, None], house.targets[part][:, 1:]
        gap = np.abs(net.predict(house.inputs[part])[:, 1:] - truth) * scale
        out.append(float(100 * gap.mean() / (truth * scale).mean()))
    return out


def neighbourhood(kind: str, count: int, plan: dict[str, Any], seed: int) -> nx.Graph:
    if kind == "petit_monde":
        shape = plan["petit_monde"]
        return nx.connected_watts_strogatz_graph(count, shape["voisins"], shape["reconnexion"], seed=seed)
    return nx.cycle_graph(count) if kind == "anneau" else nx.complete_graph(count)


def one_run(
    plan: dict[str, Any], job: tuple[str, int, bool], houses: list[HouseData] | None = None
) -> dict[str, Any]:
    """Un apprentissage complet : erreur de validation par tour, erreur de test par foyer, messages."""
    kind, seed, failing = job
    houses = houses or build_federated_dataset()
    count, rounds = len(houses), plan["tours"]
    clients = [FederatedClient(h, int(rng_for(seed, "commerage", h.name).integers(2**31))) for h in houses]
    fail = plan["panne"]["tour"] if failing else None
    curve: list[float] = []

    def watch(_: int, models: list[Weights]) -> None:
        curve.append(float(np.mean(house_errors(houses, models, "validation"))))

    messages, busiest = 0.0, 0.0  # envois par tour, et part qui passe par le nœud le plus chargé
    if kind in SERVER:
        order = rng_for(seed, "ordre_envois") if kind == "async" else None
        models = run_server(clients, rounds, watch, order, fail)
        messages, busiest = 2.0 * count, 1.0
    elif kind in ("local", "centralise"):
        x, y = pool(houses, "train")
        nets = []
        for h in houses if kind == "local" else houses[:1]:
            net, rng = NumpyForecastNet(), rng_for(seed, "commerage", kind, h.name)
            data = (
                (h.inputs["train"], h.targets["train"], EPOCHS_LOCAL)
                if kind == "local"
                else (x, y, EPOCHS_CENTRAL)
            )
            net.train(*data, rng)
            nets.append(net.weights)
        models = nets if kind == "local" else nets * count
    else:
        graph = neighbourhood(kind, count, plan, seed)
        models = run_gossip(clients, rounds, graph, watch, fail)
        messages = 2.0 * graph.number_of_edges()
        busiest = 2.0 * max(d for _, d in graph.degree) / messages
    return {"kind": kind, "failing": failing, "test": house_errors(houses, models, "test"), "courbe": curve,
            "modeles": models, "messages": messages, "busiest": busiest}  # fmt: skip


def sentence(lines: dict[str, dict[str, Any]], failure: int) -> str:
    """Phrase de l'écran : l'intervalle décide, pas la moyenne."""

    def n(value: float, digits: int = 1) -> str:
        return f"{value:.{digits}f}".replace(".", ",")

    gossip, server = lines["petit_monde"], lines["sync"]
    gap = gossip["ecart_federe"]
    if gap["bas"] <= 0 <= gap["haut"]:
        says = "Aucune différence de précision n'est établie avec le serveur"
    else:
        says = (
            "Elle prévoit un peu " + ("moins bien" if gap["moyenne"] > 0 else "mieux") + " qu'avec le serveur"
        )
    return (
        "Chaque maison fait la moyenne de son modèle avec celui d'environ six voisines, sans serveur. "
        f"{says} ({n(gossip['erreur_pct'])} % contre {n(server['erreur_pct'])} %). Le prix : "
        f"{n(gossip['messages_par_tour'] / server['messages_par_tour'], 0)} fois plus d'envois. Le gain : si le serveur tombe après {failure} tours, "
        f"l'erreur monte de {n(server['panne']['ecart']['moyenne'], 2)} point ; si la maison la plus reliée tombe, de "
        f"{n(gossip['panne']['ecart']['moyenne'], 2)}."
    )


def main() -> None:
    plan, start = read_plan(), time.perf_counter()
    seeds = range(1, plan["graines"] + 1)
    learners = [k for k in NAMES if k not in ("local", "centralise")]
    jobs = [(k, s, False) for k in NAMES for s in seeds] + [(k, s, True) for k in learners for s in seeds]
    with ProcessPoolExecutor(plan["workers"]) as workers:
        runs = list(workers.map(partial(one_run, plan), jobs))

    def houses_of(kind: str, failing: bool = False) -> pd.Series:
        """Erreur de chaque foyer, moyennée sur les graines."""
        return pd.Series(
            np.mean([r["test"] for r in runs if r["kind"] == kind and r["failing"] == failing], axis=0)
        )

    lines = []
    for kind, name in NAMES.items():
        mine = [r for r in runs if r["kind"] == kind and not r["failing"]]
        errors, reference = houses_of(kind), houses_of("sync")
        low, high = mean_interval(errors)
        line = {
            "cle": kind, "nom": name, "erreur_pct": round(float(errors.mean()), 2),
            "intervalle": [round(float(low), 2), round(float(high), 2)],
            "messages_par_tour": round(float(np.mean([r["messages"] for r in mine])), 1),
            "part_noeud_charge": round(float(np.mean([r["busiest"] for r in mine])), 4),
        }  # fmt: skip
        if kind != "sync":
            gap = compare(errors, reference)
            line["ecart_federe"] = {
                "moyenne": round(gap.mean, 2),
                "bas": round(gap.low, 2),
                "haut": round(gap.high, 2),
            }
        if kind in learners:
            line["courbe"] = np.mean([r["courbe"] for r in mine], axis=0).round(3).tolist()
            failed = houses_of(kind, True)
            loss = compare(failed, errors)
            line["panne"] = {
                "erreur_pct": round(float(failed.mean()), 2),
                "ecart": {"moyenne": round(loss.mean, 2), "bas": round(loss.low, 2), "haut": round(loss.high, 2)},
                "courbe": np.mean([r["courbe"] for r in runs if r["kind"] == kind and r["failing"]], axis=0).round(3).tolist(),
            }  # fmt: skip
        lines.append(line)
    facts = {
        "foyers": len(runs[0]["test"]), "tours": plan["tours"], "graines": plan["graines"], "tour_panne": plan["panne"]["tour"],
        "octets_par_envoi": weights_bytes(NumpyForecastNet().weights), "lignes": lines,
    }  # fmt: skip
    facts["phrase"] = sentence({x["cle"]: x for x in lines}, plan["panne"]["tour"])
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "commerage.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
    for x in lines:
        print(f"{x['nom']:<26}{x['erreur_pct']:6.2f} % {x['intervalle']}  écart {x.get('ecart_federe')}  panne {x.get('panne', {}).get('ecart')}"
              f"  {x['messages_par_tour']:.0f} envois, nœud {x['part_noeud_charge']:.0%}")  # fmt: skip
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
