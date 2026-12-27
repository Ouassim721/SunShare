"""Complexité : temps et messages de chaque algorithme, du quartier de 28 bâtiments à celui de 896 (A11).

    python -m sunshare.experiments.complexity    ->  experiments/results/complexity/complexite.json

Deux temps à ne pas confondre :
- le temps de SIMULATION : tout le quartier calculé sur un seul ordinateur, il grandit toujours ;
- le temps du NŒUD LE PLUS CHARGÉ : ce que calculerait la machine la plus occupée si chaque maison avait la
  sienne. C'est lui qui dit si une architecture passe à l'échelle.

On mesure, on ajuste une droite en échelle logarithmique (temps ~ N^pente), et on compare à la théorie.
[Cours systèmes distribués — complexité en calcul et en messages]
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from collections.abc import Callable
from typing import Any

import numpy as np
import yaml

from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR, deep_merge, load_settings
from sunshare.core.engine import MARKETS, NeighborhoodEngine
from sunshare.experiments.statistics import mean_interval
from sunshare.graph.build import MessageCounter
from sunshare.learning.federated.parameter_server import federated_average
from sunshare.learning.forecasting.network import NumpyForecastNet

FOLDER = RESULTS_DIR / "complexity"
BASE = 28  # quartier de démonstration : 23 maisons, 2 commerces, 1 école, 1 centre de santé, 1 pompe


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "complexite.yaml").read_text(encoding="utf-8"))
    if QUICK:
        plan |= {"tailles": [28, 56, 112], "repetitions": 2}
    return plan


def neighborhood(size: int) -> dict[str, Any]:
    """Le même quartier en plus grand : mêmes proportions, transformateur et batterie commune à l'échelle."""
    k = size // BASE
    columns = max(7, round(np.sqrt(size * 7 / 4)))
    return {
        "neighborhood": {"columns": columns, "buildings": {"maison": 23 * k, "commerce": 2 * k, "ecole": k, "sante": k, "pompe": k}},
        "transformer": {"capacity_kw": 63 * k}, "community_battery": {"capacity_kwh": 60 * k, "power_kw": 24 * k},
    }  # fmt: skip


# clé -> (nom, configuration, mécanisme de marché, qui calcule, coût en calcul, coût en messages, f(N) attendue du nœud)
Growth = Callable[[np.ndarray], np.ndarray]
MARKET_KINDS: dict[str, tuple[str, str, str | None, str, str, str, Growth]] = {
    "enchere": ("Enchère double", "C5", "enchere", "le carnet d'ordres", "O(N log N) pour le prix, O(N² log N) pour marier les voisins",
                "2N environ, tous au carnet", lambda n: n**2 * np.log(n)),
    "bilateral": ("Négociation bilatérale", "C5", "bilateral", "chaque maison", "O(N log N) par maison : elle trie ses voisins",
                  "N · k · tours (k = 6 voisins)", lambda n: n * np.log(n)),
    "consensus": ("Consensus", "C5", "consensus", "chaque maison", "O(k · tours) par maison", "N · k · tours", lambda n: n**0),
}  # fmt: skip
OTHERS: dict[str, tuple[str, str, str, str, Growth]] = {
    "lineaire": ("Programme linéaire central", "le serveur", "polynomial ; en pratique, un peu plus que proportionnel à N", "2N par pas",
                 lambda n: n**1.0),
    "fedavg": ("Moyenne fédérée (FedAvg)", "le serveur de paramètres", "O(N · taille du modèle)", "2N par tour", lambda n: n**1.0),
}  # fmt: skip
LOCAL = [  # le quartier peut grandir : ces calculs ne changent pas
    {"nom": "Value Iteration", "noeud": "une machine, avant la journée", "calcul": "O(itérations × états × actions × états suivants)", "messages": "aucun"},
    {"nom": "Q-Learning", "noeud": "une machine, avant la journée", "calcul": "O(épisodes × 24) ; ensuite une lecture de tableau par décision", "messages": "aucun"},
]  # fmt: skip


def at_noon(plan: dict[str, Any], configuration: str, size: int, seed: int) -> NeighborhoodEngine:
    """Un quartier amené au milieu de la journée sans marché (plus rapide) ; le marché n'est allumé qu'ensuite."""
    overrides = deep_merge(neighborhood(size), {"simulation": {"seed": seed}})
    model = NeighborhoodEngine(load_settings(configuration, "journee_ete_ensoleillee", overrides=overrides))
    if model.aggregator is None:
        model.settings.market.mechanism = "aucun"
        while model.t < model.clock.slot_of_hour(plan["heure"]):
            model.step()
    return model


def market_times(plan: dict[str, Any], key: str, size: int, seed: int) -> dict[str, float]:
    """Temps du nœud le plus chargé et messages, sur quelques quarts d'heure de marché."""
    _, configuration, mechanism, _, _, _, _ = MARKET_KINDS[key]
    model = at_noon(plan, configuration, size, seed)
    model.settings.market.mechanism = mechanism
    counter, spans = MessageCounter(model), []
    if key == "enchere":  # un seul agent calcule : on chronomètre sa séance
        original = model.market.clear

        def timed(ctx):
            start = time.perf_counter()
            result = original(ctx)
            spans.append(time.perf_counter() - start)
            return result

        model.market.clear = timed
        for _ in range(plan["pas_mesures"]):
            model.step()
    else:  # chaque maison calcule sa part : on chronomètre la séance entière, puis on divise
        run = MARKETS[mechanism]

        def timed(model, ctx):
            start = time.perf_counter()
            result = run(model, ctx)
            spans.append((time.perf_counter() - start) / len(model.trading_agents))
            return result

        MARKETS[mechanism] = timed
        try:
            for _ in range(plan["pas_mesures"]):
                model.step()
        finally:
            MARKETS[mechanism] = run
    load: Counter = Counter()
    for (sender, receiver), count in counter.pairs.items():
        load[sender] += count
        load[receiver] += count
    steps = plan["pas_mesures"]
    return {
        "temps_s": float(np.median(spans)),
        "messages_par_batiment": sum(counter.pairs.values()) / steps / size,
        "messages_noeud": max(load.values()) / steps,
    }


def server_times(plan: dict[str, Any], key: str, size: int, seed: int) -> dict[str, float]:
    if key == "lineaire":
        model = at_noon(plan, "C3R", size, seed)
        model.step()  # charge les prévisions et place les appareils
        start = time.perf_counter()
        model.aggregator._optimize(model.t)
        return {
            "temps_s": time.perf_counter() - start,
            "messages_par_batiment": 2.0,
            "messages_noeud": 2.0 * size,
        }
    weights = NumpyForecastNet().weights
    updates = [([w + k for w in weights], 100 + k) for k in range(size)]
    spans = []
    for _ in range(5):
        start = time.perf_counter()
        federated_average(updates)
        spans.append(time.perf_counter() - start)
    return {"temps_s": float(np.median(spans)), "messages_par_batiment": 2.0, "messages_noeud": 2.0 * size}


def simulation_times(plan: dict[str, Any], size: int, seed: int) -> float:
    """Durée d'un quart d'heure simulé de SunShare complet, tout le quartier sur cet ordinateur."""
    model = at_noon(plan, "C6", size, seed)
    model.settings.market.mechanism = "enchere"
    spans = []
    for _ in range(plan["pas_mesures"]):
        start = time.perf_counter()
        model.step()
        spans.append(time.perf_counter() - start)
    return float(np.median(spans))


def slope(sizes: list[int], table: np.ndarray, tail: int = 4) -> dict[str, float | list[float]]:
    """Pente log-log des plus grandes tailles (les petites mesurent surtout les frais fixes), et son intervalle.

    `table` : répétitions en lignes, tailles en colonnes. Une pente par répétition, puis bootstrap.
    """
    x = np.log(np.array(sizes[-tail:], dtype=float))
    slopes = [np.polyfit(x, np.log(row[-tail:]), 1)[0] for row in table]
    low, high = mean_interval(np.array(slopes))
    return {
        "valeur": round(float(np.mean(slopes)), 2),
        "intervalle": [round(float(low), 2), round(float(high), 2)],
    }


# Ce que la comparaison des pentes ne peut pas dire seule.
NOTES = {
    "consensus": "Notre simulation calcule le consensus d'un bloc, avec un tableau de tous les couples de maisons : la part de chacune "
                 "grandit donc avec le quartier. Une vraie maison ne ferait que ses quelques tours avec ses voisines.",
    "lineaire": "Aucune formule simple ne décrit ce solveur : la droite en pointillés est un repère, une croissance proportionnelle.",
}  # fmt: skip


def comment(measured: dict[str, Any], expected: float, key: str = "") -> str:
    """Un mot sur l'écart entre théorie et mesure, tiré des chiffres."""
    if key in NOTES:
        return NOTES[key]
    low, high = measured["intervalle"]
    if low - 0.15 <= expected <= high + 0.15:
        return "La mesure suit la théorie."
    if measured["valeur"] < expected:
        return "La mesure monte moins vite que la théorie : à ces tailles, les frais fixes et les opérations rapides dominent encore."
    return "La mesure monte plus vite que la théorie : la mémoire et l'acheminement des messages ne sont pas dans la formule."


def main() -> None:
    """`--textes` : refait commentaires et conclusion à partir des temps déjà mesurés."""
    if "--textes" in sys.argv:
        path = FOLDER / "complexite.json"
        facts = json.loads(path.read_text(encoding="utf-8"))
        for a in facts["algorithmes"]:
            a["commentaire"] = comment(a["pente"], a["pente_theorique"], a["cle"])
        facts["phrase"] = conclusion(facts)
        path.write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    plan, start = read_plan(), time.perf_counter()
    sizes, repeats = plan["tailles"], range(1, plan["repetitions"] + 1)
    facts: dict[str, Any] = {
        "tailles": sizes,
        "repetitions": plan["repetitions"],
        "algorithmes": [],
        "locaux": LOCAL,
    }
    market_times(plan, "enchere", BASE, 1)  # chauffe : modules et données chargés avant le chronomètre
    for key in (*MARKET_KINDS, *OTHERS):
        if key in MARKET_KINDS:
            name, _, _, node, compute, talk, growth = MARKET_KINDS[key]
            measure = market_times
        else:
            name, node, compute, talk, growth = OTHERS[key]
            measure = server_times
        runs = [[measure(plan, key, size, seed) for size in sizes] for seed in repeats]
        table = np.array([[r["temps_s"] for r in row] for row in runs])
        n = np.array(sizes, dtype=float)
        theory = np.broadcast_to(growth(n), n.shape).astype(float)
        measured = slope(sizes, table)
        expected = round(float(np.polyfit(np.log(n[-4:]), np.log(theory[-4:]), 1)[0]), 2)
        low, high = mean_interval(table)
        facts["algorithmes"].append({
            "cle": key, "nom": name, "noeud": node, "calcul": compute, "messages": talk,
            "temps_ms": {"moyenne": (1000 * table.mean(axis=0)).round(4).tolist(), "bas": (1000 * low).round(4).tolist(),
                         "haut": (1000 * high).round(4).tolist()},
            # courbe théorique calée sur la plus grande taille mesurée : seule sa forme compte
            "theorie_ms": (1000 * table.mean(axis=0)[-1] * theory / theory[-1]).round(5).tolist(),
            "pente": measured, "pente_theorique": expected, "commentaire": comment(measured, expected, key),
            "messages_par_batiment": np.mean([[r["messages_par_batiment"] for r in row] for row in runs], axis=0).round(2).tolist(),
            "messages_noeud": np.mean([[r["messages_noeud"] for r in row] for row in runs], axis=0).round(1).tolist(),
        })  # fmt: skip
        last = facts["algorithmes"][-1]
        print(f"{name:<28} pente {measured['valeur']} {measured['intervalle']} (théorie {expected}) ; "
              f"{last['temps_ms']['moyenne'][-1]:.1f} ms à {sizes[-1]} ; messages/bâtiment {last['messages_par_batiment'][-1]} ; "
              f"nœud {last['messages_noeud'][-1]:.0f} | {time.perf_counter() - start:.0f} s", flush=True)  # fmt: skip
    table = np.array([[simulation_times(plan, size, seed) for size in sizes] for seed in repeats])
    facts["simulation"] = {
        "temps_ms": (1000 * table.mean(axis=0)).round(1).tolist(),
        "pente": slope(sizes, table),
    }
    facts["phrase"] = conclusion(facts)
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "complexite.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
    print(facts["simulation"], facts["phrase"], f"Terminé en {time.perf_counter() - start:.0f} s", sep="\n")


def conclusion(facts: dict[str, Any]) -> str:
    """Ce que la mesure permet de dire, et rien de plus : un quart d'heure est le temps dont on dispose."""
    size, limit = facts["tailles"][-1], 15 * 60 * 1000
    slow = [a["nom"] for a in facts["algorithmes"] if a["temps_ms"]["moyenne"][-1] > limit]
    if slow:
        return f"À {size} bâtiments, {', '.join(slow)} ne tient plus dans le quart d'heure disponible."
    worst = max(facts["algorithmes"], key=lambda a: a["temps_ms"]["moyenne"][-1])
    seconds = f"{worst['temps_ms']['moyenne'][-1] / 1000:.1f}".replace(".", ",")
    return (
        f"Jusqu'à {size} bâtiments, tous les algorithmes tiennent très largement dans le quart d'heure disponible. Le plus lent, "
        f"« {worst['nom']} », prend {seconds} s. À cette taille, le calcul n'est donc pas un argument contre le centralisé."
    )


if __name__ == "__main__":
    main()
