"""Que change-t-on en apprenant avec de vrais foyers, tous différents ? (A16 ; P5)

    python -m sunshare.experiments.household_data [--textes]

Nos 23 foyers simulés viennent d'un seul foyer français : des clients presque identiques, trop faciles pour
l'apprentissage fédéré. Ici : 4 443 foyers de Londres (docs/sources.md). (1) Exploration : qualité, saisons, distribution,
regroupement des journées moyennes. (2) Le même apprentissage sur nos foyers et sur 5 quartiers de vrais foyers.
[Cours Science des données — k-means, silhouette, ACP ; cours Architectures — données non identiques en fédéré]

Écrit experiments/results/households/foyers.json.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from typing import Any

import numpy as np
import pandas as pd
import yaml

from sunshare.core.config import CONFIG_DIR, DATA_DIR, QUICK, RESULTS_DIR
from sunshare.core.seeds import rng_for
from sunshare.experiments.decentralised_learning import house_errors, one_run
from sunshare.experiments.statistics import compare, mean_interval
from sunshare.learning.federated.client import FederatedClient
from sunshare.learning.forecasting.dataset import (
    STEPS,
    HouseData,
    build_federated_dataset,
    build_london_dataset,
)

FOLDER = RESULTS_DIR / "households"
METHODS = {"local": "Chacun seul", "sync": "Fédéré", "adapte": "Fédéré, puis adapté chez soi",
           "petit_monde": "Commérage, petit monde", "centralise": "Données centralisées"}  # fmt: skip


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "foyers.yaml").read_text(encoding="utf-8"))
    return plan | {"groupes_essayes": [2, 5], "quartiers": 1, "graines": 1, "tours": 4} if QUICK else plan


# --- 1. Exploration ---------------------------------------------------------------------------------------------------


def shapes(kw: np.ndarray) -> np.ndarray:
    """Forme de la journée : semaine puis week-end, divisée par la moyenne du foyer. On compare les habitudes, pas la taille."""
    table = kw.reshape(len(kw), -1).astype(float)
    return table / table.mean(axis=1, keepdims=True)


def describe_group(curve: np.ndarray) -> str:
    """Nom tiré de la courbe moyenne d'une semaine de travail (1 = consommation moyenne du foyer)."""
    week = curve[:48]
    if week[:14].mean() > 1.2:  # de minuit à 7 h
        return "Surtout la nuit"
    if week[12:16].mean() > 1.3:  # de 6 h à 8 h
        return "Matin et soir"
    if week.max() < 1.5:
        return "Journée plate"
    hour = int(week.argmax()) // 2
    return f"{'Présents en journée' if week[16:32].mean() > 1 else 'Absents en journée'}, pic vers {hour} h"


def explore(plan: dict[str, Any]) -> dict[str, Any]:
    from sklearn.cluster import KMeans
    from sklearn.decomposition import PCA
    from sklearn.metrics import silhouette_score

    with np.load(DATA_DIR / "processed" / "londres_profils.npz") as data:
        kw, monthly = data["kw"].astype(float), data["kwh_par_mois"].astype(float)
        quality = json.loads(str(data["qualite"]))
    x = shapes(kw)
    models = {k: KMeans(k, n_init=10, random_state=0).fit(x) for k in plan["groupes_essayes"]}
    silhouettes = {k: round(float(silhouette_score(x, m.labels_)), 3) for k, m in models.items()}
    chosen = models[plan["groupes_affiches"]]
    order = np.argsort(-np.bincount(chosen.labels_))
    place = PCA(2).fit(x)
    flat = place.transform(x)
    some = rng_for(0, "nuage").permutation(len(x))[: plan["points"]]
    rank = np.argsort(order)  # numéro du groupe, du plus grand au plus petit
    daily = kw.mean(axis=(1, 2)) * 24
    best = max(silhouettes, key=silhouettes.get)
    groups, names = [], {}
    for g in order:
        name = describe_group(chosen.cluster_centers_[g])
        names[name] = names.get(name, 0) + 1
        label = name if names[name] == 1 else f"{name} ({names[name]})"
        groups.append({"nom": label, "foyers": int((chosen.labels_ == g).sum()),
                       "semaine": chosen.cluster_centers_[g][:48].round(3).tolist(),
                       "week_end": chosen.cluster_centers_[g][48:].round(3).tolist()})  # fmt: skip
    return {
        "qualite": quality,
        "kwh_jour": {q: round(float(np.percentile(daily, p)), 1) for q, p in (("bas", 10), ("mediane", 50), ("haut", 90))},
        "kwh_par_mois": np.nanmean(monthly, axis=0).round(2).tolist(),
        "silhouettes": {str(k): v for k, v in silhouettes.items()}, "meilleur_nombre": best,
        "plus_petit_groupe": int(np.bincount(models[best].labels_).min()), "groupes": groups,
        "variance_expliquee_pct": [round(100 * float(v), 1) for v in place.explained_variance_ratio_],
        "nuage": [[round(float(flat[i, 0]), 2), round(float(flat[i, 1]), 2), int(rank[chosen.labels_[i]])] for i in some],
    }  # fmt: skip


# --- 2. Apprentissage fédéré sur de vrais foyers -------------------------------------------------------------------------


def difference(houses: list[HouseData]) -> float:
    """Hétérogénéité : écart moyen entre les journées moyennes de deux foyers, en % de leur consommation."""
    days = np.stack([h.history_kw.reshape(-1, STEPS).mean(axis=0) for h in houses])
    days = days / days.mean(axis=1, keepdims=True)
    gaps = np.abs(days[:, None] - days[None]).mean(axis=2)
    return float(100 * gaps[np.triu_indices(len(houses), 1)].mean())


def place_houses(place: int) -> list[HouseData]:
    """0 : nos foyers simulés ; ensuite, les quartiers de Londres."""
    return build_federated_dataset() if place == 0 else build_london_dataset(place - 1)


def learn(plan: dict[str, Any], job: tuple[int, int]) -> dict[str, list[float]]:
    """Erreur de test de chaque foyer du lieu, avec les cinq méthodes."""
    place, seed = job
    houses = place_houses(place)
    runs = {k: one_run(plan, (k, seed, False), houses) for k in METHODS if k != "adapte"}
    errors = {k: r["test"] for k, r in runs.items()}
    # Adapter : partir du modèle commun, puis un seul passage sur ses propres données.
    own = [
        FederatedClient(h, int(rng_for(seed, "adapter", h.name).integers(2**31))).train(w, 1)[0]
        for h, w in zip(houses, runs["sync"]["modeles"], strict=True)
    ]
    return errors | {"adapte": house_errors(houses, own, "test")}


def compare_places(plan: dict[str, Any]) -> list[dict[str, Any]]:
    seeds, places = range(1, plan["graines"] + 1), range(plan["quartiers"] + 1)
    with ProcessPoolExecutor(plan["workers"]) as pool:
        runs = list(pool.map(partial(learn, plan), [(p, s) for p in places for s in seeds]))
    by_place = [runs[p * len(seeds) : (p + 1) * len(seeds)] for p in places]
    out = []
    for name, mine in (("Nos foyers simulés", by_place[:1]), ("Vrais foyers de Londres", by_place[1:])):
        houses = {
            k: np.concatenate([np.mean([r[k] for r in group], axis=0) for group in mine]) for k in METHODS
        }
        lines = []
        for k, label in METHODS.items():
            low, high = mean_interval(houses[k])
            line = {"cle": k, "nom": label, "erreur_pct": round(float(houses[k].mean()), 2),
                    "intervalle": [round(float(low), 2), round(float(high), 2)]}  # fmt: skip
            if k != "local":  # ce que l'on gagne à apprendre ensemble, foyer par foyer
                gap = compare(pd.Series(houses[k]), pd.Series(houses["local"]))
                line["gain"] = {
                    "moyenne": round(-gap.mean, 2),
                    "bas": round(-gap.high, 2),
                    "haut": round(-gap.low, 2),
                }
                line["foyers_aides_pct"] = round(100 * float((houses[k] < houses["local"]).mean()))
            lines.append(line)
        which = places[:1] if name.startswith("Nos") else places[1:]
        out.append({"nom": name, "foyers": len(houses["local"]), "difference_pct": round(np.mean([difference(place_houses(p)) for p in which]), 1),
                    "lignes": lines})  # fmt: skip
    return out


# --- 3. Phrases et point d'entrée ---------------------------------------------------------------------------------------


def sentences(facts: dict[str, Any]) -> dict[str, str]:
    def n(value: float, digits: int = 0) -> str:
        return f"{value:.{digits}f}".replace(".", ",")

    study, (ours, real) = facts["exploration"], facts["apprentissage"]
    best, shown = str(study["meilleur_nombre"]), str(len(study["groupes"]))
    apart = study["plus_petit_groupe"]
    lines = {x["cle"]: x for x in real["lignes"]}
    fed, own = lines["sync"], lines["adapte"]

    def gain(line: dict[str, Any]) -> str:
        g = line["gain"]
        if g["bas"] > 0:
            return f"fait gagner {n(g['moyenne'], 1)} point d'erreur"
        return (
            f"fait perdre {n(-g['moyenne'], 1)} point d'erreur"
            if g["haut"] < 0
            else "ne change rien d'établi"
        )

    return {
        "groupes": f"Un seul groupe se détache nettement : {apart} foyers sur {study['qualite']['gardés']} (silhouette {n(study['silhouettes'][best], 2)}). "
                   f"Coupés en {shown}, les autres se mélangent (silhouette {n(study['silhouettes'][shown], 2)}) : il n'existe pas de « types » bien "
                   "séparés, plutôt une suite continue d'habitudes.",
        "difference": f"Deux vrais foyers diffèrent de {n(real['difference_pct'])} % en moyenne, deux de nos foyers simulés de {n(ours['difference_pct'])} %.",
        "apprentissage": f"Sur ces vrais foyers, par rapport à chacun seul, apprendre ensemble {gain(fed)} et aide {n(fed['foyers_aides_pct'])} % des foyers. "
                         f"Avec, en plus, une adaptation chez soi, le total {gain(own)} et {n(own['foyers_aides_pct'])} % des foyers sont aidés.",
    }  # fmt: skip


def main() -> None:
    """`--textes` : refait seulement les phrases, à partir des mesures déjà publiées."""
    path, start = FOLDER / "foyers.json", time.perf_counter()
    if "--textes" in sys.argv:
        facts = json.loads(path.read_text(encoding="utf-8"))
    else:
        plan = read_plan()
        facts = {"exploration": explore(plan), "apprentissage": compare_places(plan)}
    facts["phrases"] = sentences(facts)
    FOLDER.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(facts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(
        facts["exploration"]["silhouettes"],
        [(g["nom"], g["foyers"]) for g in facts["exploration"]["groupes"]],
    )
    for place in facts["apprentissage"]:
        print(place["nom"], f"différence {place['difference_pct']} %")
        for x in place["lignes"]:
            print(
                f"   {x['nom']:<32}{x['erreur_pct']:6.2f} {x['intervalle']}  gain {x.get('gain')}  aide {x.get('foyers_aides_pct')} %"
            )
    print(*facts["phrases"].values(), f"Terminé en {time.perf_counter() - start:.0f} s", sep="\n")


if __name__ == "__main__":
    main()
