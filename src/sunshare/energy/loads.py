"""Consommation NON flexible des bâtiments au pas de 15 min (F3).

Alimente P2 (pointe du soir) et P5 (ce sont ces courbes intimes qu'il faut protéger).

Foyers : vraies journées consécutives du jeu UCI (un foyer mesuré pendant 4 ans), prises à des dates
différentes pour chaque maison, à la même saison et aux mêmes jours de la semaine, puis mises à
l'échelle du foyer. La climatisation est ajoutée selon la température de Safi.
Limite assumée : le foyer mesuré est français ; l'amplitude est adaptée, pas les habitudes fines.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from sunshare.core.clock import in_window
from sunshare.core.config import DATA_DIR, Settings
from sunshare.core.neighborhood import BuildingSpec
from sunshare.core.seeds import rng_for
from sunshare.energy.solar import SEASON_MONTHS

HISTORY_DAYS = 8  # jours passés connus de chaque maison (mémoire nécessaire aux prévisions)


@dataclass(frozen=True)
class LoadLibrary:
    """Journées réelles : `kw[jour, pas]`, avec le mois et le jour de semaine."""

    kw: np.ndarray
    month: np.ndarray
    weekday: np.ndarray
    source: str


@lru_cache(maxsize=1)
def load_library() -> LoadLibrary:
    """Charge les journées UCI, ou des journées synthétiques si le fichier manque (plan B §16)."""
    path = DATA_DIR / "processed" / "uci_base_15min.npz"
    if path.exists():
        data = np.load(path)
        return LoadLibrary(data["kw"].astype(float), data["month"], data["weekday"], "UCI Household Power")
    rng = np.random.default_rng(0)
    hours = (7 + np.arange(96) * 0.25) % 24
    shape = 0.25 + 0.5 * _bump(hours, 7.5, 1.2) + 0.4 * _bump(hours, 13, 1.5) + 1.2 * _bump(hours, 20.5, 2.0)
    days = np.arange(1440)
    kw = shape * rng.gamma(4, 0.25, (1440, 96)) * rng.uniform(0.7, 1.3, (1440, 1))
    return LoadLibrary(kw, (days // 30) % 12 + 1, days % 7, "profils synthétiques (hors ligne)")


def training_days_count() -> int:
    """Nombre de journées de la bibliothèque réservées à l'apprentissage des prévisions (F8)."""
    return len(load_library().kw) // 2


def _bump(hours: np.ndarray, center: float, width: float) -> np.ndarray:
    """Bosse gaussienne centrée sur une heure, en tenant compte du passage par minuit."""
    gap = (hours - center + 12) % 24 - 12
    return np.exp(-0.5 * (gap / width) ** 2)


def build_base_load(
    settings: Settings, spec: BuildingSpec, temp_c: np.ndarray, history_days: int = HISTORY_DAYS
) -> np.ndarray:
    """Charge non flexible (kW) : `history_days` jours passés puis les jours simulés.

    `temp_c` couvre la veille et les jours simulés ; les jours plus anciens réutilisent la veille.
    """
    total_days = history_days + settings.simulation.days
    rng = rng_for(settings.simulation.seed, "charge", spec.id)
    if not spec.is_household:
        return _service_load(settings, spec, history_days, rng)

    library = load_library()
    first_weekday = (settings.simulation.weekday_of_first_day - history_days) % 7
    months = SEASON_MONTHS[settings.weather.season]
    # Débuts possibles : bonne saison, bon jour de semaine, et assez de jours derrière.
    # La première moitié du jeu UCI sert à entraîner les prévisions ; la simulation ne pioche que dans
    # la seconde : le modèle fédéré n'a donc jamais vu les journées qu'il doit prévoir.
    starts = np.arange(training_days_count(), len(library.kw) - total_days)
    ok = np.isin(library.month[starts + history_days], months) & (library.weekday[starts] == first_weekday)
    start = int(rng.choice(starts[ok]))
    block = _fasting_days(settings, library.kw[start : start + total_days], history_days)
    around = library.kw[max(0, start - 30) : start + 60]
    scale = spec.base_kwh_day / max(around.mean() * 24, 0.1)
    shift_steps = settings.loads.activity_shift_minutes // settings.simulation.step_minutes
    shift = int(rng.integers(-shift_steps, shift_steps + 1))  # tout le monde ne dîne pas à la même heure
    base = np.roll(block.ravel(), shift) * scale
    return base + _air_conditioning(settings, spec, temp_c, history_days, rng)


def _fasting_days(settings: Settings, days_kw: np.ndarray, history_days: int) -> np.ndarray:
    """Ramadan [HYP] : une part des repas du jour passe au soir et à l'aube, sans changer l'énergie de la journée (A20).

    Ce qui tourne en permanence (réfrigérateur, veilles) ne bouge pas : seul ce qui dépasse le minimum est déplacé.
    """
    cfg = settings.loads.fasting
    if not cfg.active:
        return days_kw
    result, start_hour = days_kw.copy(), settings.simulation.day_start_hour
    first = 0 if cfg.known else history_days
    moving = days_kw[first:] - np.percentile(days_kw[first:], 10, axis=1, keepdims=True)

    def slot(hour: float) -> int:
        return round(((hour - start_hour) % 24) / settings.dt_h)

    for move in cfg.moves:
        source, width = slot(move.start), round((move.end - move.start) / settings.dt_h)
        part = move.share * np.clip(moving[:, source : source + width], 0, None)
        result[first:, source : source + width] -= part
        result[first:, slot(move.to) : slot(move.to) + width] += part
    return result


def _air_conditioning(
    settings: Settings, spec: BuildingSpec, temp_c: np.ndarray, history_days: int, rng: np.random.Generator
) -> np.ndarray:
    """Climatisation : proportionnelle à la chaleur et à la présence des habitants."""
    steps, cfg = settings.steps_per_day, settings.loads
    temp = np.concatenate([np.tile(temp_c[:steps], history_days), temp_c[steps:]])
    need = np.clip((temp - cfg.ac_threshold_c) / (cfg.ac_full_c - cfg.ac_threshold_c), 0, 1)
    hours = (settings.simulation.day_start_hour + np.arange(len(temp)) * settings.dt_h) % 24
    evening, afternoon = (hours >= 18) | (hours < 1), (hours >= 12) & (hours < 16)
    presence = np.select([evening, afternoon], [1.0, 0.5], default=0.1)
    return spec.ac_kw * need * presence * rng.uniform(0.7, 1.2)


def _open(hours: np.ndarray, windows: list[list[float]]) -> np.ndarray:
    """Vrai aux heures d'ouverture."""
    return np.array([any(in_window(h, w) for w in windows) for h in hours])


def _service_load(
    settings: Settings, spec: BuildingSpec, history_days: int, rng: np.random.Generator
) -> np.ndarray:
    """Profils simples des bâtiments de service : horaires d'ouverture + bruit. [HYP]"""
    steps = settings.steps_per_day
    days = history_days + settings.simulation.days
    hours = (settings.simulation.day_start_hour + np.arange(steps) * settings.dt_h) % 24
    if spec.kind == "commerce":
        shape = np.where(_open(hours, settings.loads.shop_hours), 1.0, 0.15)
    elif spec.kind == "ecole":
        shape = np.where(_open(hours, settings.loads.school_hours), 1.0, 0.12)
    elif spec.kind == "sante":
        shape = np.where((hours >= 8) & (hours < 19), 1.0, 0.6)
    else:  # pompe : maintien de la pression, jour et nuit
        shape = np.ones(steps)
    shape = shape / (shape.sum() * settings.dt_h)  # énergie d'une journée = 1 kWh
    load = np.tile(shape * spec.base_kwh_day, days) * rng.normal(1.0, 0.05, days * steps).clip(0.8, 1.2)
    if spec.kind == "ecole":  # fermée le week-end
        for day in range(days):
            if (settings.simulation.weekday_of_first_day - history_days + day) % 7 >= 5:
                load[day * steps : (day + 1) * steps] *= 0.2
    return load
