"""Jeu de données fédéré : une maison = un client, avec ses propres journées (F8).

Règles contre la triche involontaire (fuite de données) :
- les maisons reçoivent des blocs de journées réelles DISJOINTS : aucune n'a déjà « vu » le futur
  d'une autre ;
- découpage CHRONOLOGIQUE : entraînement, puis validation, puis test ;
- la simulation utilise d'autres journées encore (voir energy/loads.py).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from sunshare.core.config import DATA_DIR, Settings, load_settings
from sunshare.core.neighborhood import BuildingSpec, build_neighborhood
from sunshare.core.seeds import rng_for
from sunshare.energy.loads import load_library, training_days_count
from sunshare.learning.forecasting.features import LAG_DAYS, make_features, make_targets

STEPS = 96
TEST_DAYS, VALIDATION_DAYS = 8, 4


@dataclass
class HouseData:
    """Données privées d'une maison, prêtes pour l'apprentissage."""

    name: str
    history_kw: np.ndarray
    inputs: dict[str, np.ndarray]  # train | validation | test
    targets: dict[str, np.ndarray]
    scale: dict[str, np.ndarray]
    origins: dict[str, np.ndarray]

    @property
    def raw_bytes(self) -> int:
        """Taille de la courbe brute (float32) : ce qui sortirait de la maison en centralisé."""
        return int(len(self.history_kw) * 4)


def build_house_data(settings: Settings, spec: BuildingSpec, rank: int, count: int) -> HouseData:
    """Découpe le bloc de journées de la maison `rank` (sur `count` maisons)."""
    library, total = load_library(), training_days_count()
    days = total // count
    block = slice(rank * days, (rank + 1) * days)
    rng = rng_for(7, "federe", spec.id)
    kw = library.kw[block]
    shift = int(rng.integers(-3, 4))
    load = np.roll(kw.ravel(), shift) * spec.base_kwh_day / max(kw.mean() * 24, 0.1)
    load = load + _cooling(settings, spec, library.month[block], rng)
    return split_house(spec.id, load, library.weekday[block])


def split_house(name: str, load: np.ndarray, weekday: np.ndarray) -> HouseData:
    """Découpe dans le temps la courbe d'un foyer (kW par quart d'heure) : apprendre, choisir, puis tester."""
    days = len(weekday)
    first_test = (days - TEST_DAYS) * STEPS
    first_validation = first_test - VALIDATION_DAYS * STEPS
    last = (days - 1) * STEPS  # il faut 24 h de futur pour la cible
    ranges = {
        # la cible d'un exemple d'entraînement s'arrête avant la période suivante
        "train": np.arange(LAG_DAYS * STEPS, first_validation - STEPS),
        "validation": np.arange(first_validation, first_test - STEPS, 4),
        "test": np.arange(first_test, last, 4),
    }
    inputs, targets, scales = {}, {}, {}
    for part, origins in ranges.items():
        x, scale = make_features(load, origins, STEPS, lambda o: int(weekday[o // STEPS]))
        inputs[part], scales[part] = x, scale
        targets[part] = make_targets(load, origins, scale, STEPS)
    return HouseData(name, load, inputs, targets, scales, ranges)


def _cooling(
    settings: Settings, spec: BuildingSpec, months: np.ndarray, rng: np.random.Generator
) -> np.ndarray:
    """Climatisation selon la température d'une journée de Safi du même mois."""
    path = DATA_DIR / "processed" / "tmy_safi.csv"
    if spec.ac_kw == 0 or not path.exists():
        return np.zeros(len(months) * STEPS)
    weather = pd.read_csv(path)
    temp = weather["temp"].to_numpy()[: 365 * 24].reshape(365, 24)
    month_of_day = pd.date_range("2001-01-01", periods=365).month.to_numpy()
    cfg = settings.loads
    hours = (settings.simulation.day_start_hour + np.arange(STEPS) / 4) % 24  # heure légale (UTC+1)
    hour_utc = (hours.astype(int) - int(settings.site.utc_offset_h)) % 24
    presence = np.select([(hours >= 18) | (hours < 1), (hours >= 12) & (hours < 16)], [1.0, 0.5], default=0.1)
    result = []
    for month in months:
        day = temp[rng.choice(np.flatnonzero(month_of_day == month))][hour_utc]
        need = np.clip((day - cfg.ac_threshold_c) / (cfg.ac_full_c - cfg.ac_threshold_c), 0, 1)
        result.append(spec.ac_kw * need * presence)
    return np.concatenate(result)


def build_federated_dataset(neighborhood: str = "petit") -> list[HouseData]:
    """Un jeu privé par foyer du quartier."""
    settings = load_settings("C6", "donnees_privees", neighborhood)
    specs = [s for s in build_neighborhood(settings) if s.is_household]
    return [build_house_data(settings, spec, rank, len(specs)) for rank, spec in enumerate(specs)]


def build_london_dataset(draw: int, count: int = 23) -> list[HouseData]:
    """`count` vrais foyers de Londres, tous différents (A16) ; `draw` choisit l'un des quartiers de l'extrait."""
    with np.load(DATA_DIR / "processed" / "londres_foyers.npz") as data:
        kw, first = data["kw"].astype(float), int(data["premier_jour"])
    homes = np.arange(draw * count, (draw + 1) * count)
    weekday = (first + np.arange(kw.shape[1] // 48)) % 7
    # Une demi-heure mesurée donne deux quarts d'heure égaux : la moyenne et l'énergie ne changent pas.
    return [split_house(f"londres-{h}", np.repeat(kw[h], 2), weekday) for h in homes]


def pool(houses: list[HouseData], part: str) -> tuple[np.ndarray, np.ndarray]:
    """Rassemble les données de toutes les maisons : c'est ce qu'exige l'apprentissage CENTRALISÉ."""
    return np.vstack([h.inputs[part] for h in houses]), np.vstack([h.targets[part] for h in houses])
