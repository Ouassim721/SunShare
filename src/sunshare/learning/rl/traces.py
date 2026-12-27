"""Heures vécues par les maisons à batterie, enregistrées dans la simulation complète (F6).

La programmation dynamique y estime les probabilités P ; le Q-Learning y rejoue des épisodes. Les
journées d'évaluation utilisent d'autres graines : on ne juge jamais une politique sur les journées
qui ont servi à l'apprendre (phases séparées, comme dans le TP).
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, fields

import numpy as np

SEASONS = ("ete", "printemps", "automne", "hiver")


@dataclass
class Traces:
    """Une ligne par (maison, heure) ; les heures d'une même maison se suivent."""

    hour: np.ndarray
    net: np.ndarray  # (production - consommation) / capacité de batterie
    sun: np.ndarray  # production / puissance installée
    outlook: np.ndarray  # soleil annoncé pour les 24 h à venir (kWh par kWc)
    price: np.ndarray  # prix d'équilibre local (DH/kWh)
    buy_price: np.ndarray  # coût moyen d'un kWh manquant (voisins + réseau)
    surplus_value: np.ndarray  # valeur moyenne d'un kWh en trop (vendu, injecté ou perdu)
    sale_value: np.ndarray  # valeur d'un kWh de batterie vendu : l'achat au réseau qu'il évite au quartier
    sold_share: np.ndarray  # part de l'énergie offerte qui trouve preneur
    essential: np.ndarray  # besoin essentiel / capacité
    has_next: np.ndarray  # faux pour la dernière heure d'une maison
    house: np.ndarray

    def __len__(self) -> int:
        return len(self.hour)


def hourly(values: np.ndarray) -> np.ndarray:
    """Moyenne par heure d'une série au pas de 15 min."""
    return values.reshape(-1, 4).mean(axis=1)


def record_traces(
    seed: int, season: str, days: int, neighborhood: str = "petit", overrides: dict | None = None
) -> Traces:
    """Simule un quartier C5 et extrait les heures de chaque maison équipée d'une batterie."""
    from sunshare.core.engine import simulate

    model = simulate(
        "C5",
        "usure_batteries",
        neighborhood,
        simulation={"seed": seed, "days": days},
        weather={"season": season, "sky": "mixte"},
        **(overrides or {}),
    )
    rec, share = model.recorder, model.settings.loads.essential_share
    cap = model.settings.tariff.export_cap_share
    hours = np.array([int(model.clock.hour(step)) for step in range(0, model.total_steps, 4)])
    price = hourly(np.where(np.isnan(rec.price), model.retail_by_step, rec.price))
    retail, buyback = hourly(model.retail_by_step), hourly(model.buyback_by_step)
    sold, bought = np.clip(hourly(rec.sold_share), 0, 1), np.clip(hourly(rec.bought_share), 0, 1)
    outlook = model.forecaster.outlook_kwh_per_kwp[::4]
    alive = np.ones(len(hours), dtype=bool)
    alive[-1] = False
    parts = []
    for house in model.buildings:
        if not house.battery:
            continue
        size, i = house.battery.capacity_kwh, house.index
        load, pv = hourly(rec.flows["load"][:, i]) * 4, hourly(rec.flows["pv"][:, i]) * 4  # kWh par heure
        parts.append(
            Traces(
                hour=hours,
                net=(pv - load) / size,
                sun=pv / max(house.spec.pv_kwp, 1e-9),
                outlook=outlook,
                price=price,
                buy_price=bought * price + (1 - bought) * retail,
                surplus_value=sold * price + (1 - sold) * cap * buyback,
                sale_value=retail,
                sold_share=sold,
                essential=share * load / size,
                has_next=alive,
                house=np.full(len(hours), i),
            )
        )
    return concatenate(parts)


def concatenate(parts: list[Traces]) -> Traces:
    """Met bout à bout plusieurs traces."""
    return Traces(**{f.name: np.concatenate([getattr(p, f.name) for p in parts]) for f in fields(Traces)})


def collect(seeds: range, days: int = 6, workers: int = 6) -> Traces:
    """Traces de plusieurs graines et des quatre saisons, simulées en parallèle."""
    jobs = [(seed, season, days) for seed in seeds for season in SEASONS]
    with ProcessPoolExecutor(workers) as pool:
        return concatenate(list(pool.map(record_traces, *zip(*jobs, strict=True))))
