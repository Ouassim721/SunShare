"""Soleil : météo de Safi et production des panneaux au pas de 15 min.

Alimente P1 (surplus de midi) et P2 (courbe du canard).
Un panneau solaire est un OBJET passif : il ne décide de rien [Cours SMA — objet vs agent].

Données : année météo type PVGIS 5.3 (irradiance SARAH-3, température ERA5). Si le fichier manque,
repli hors ligne : ciel clair pvlib + nuages aléatoires (plan B du §16).

Modèle physique (bibliothèque pvlib) :
    position du soleil -> irradiance dans le plan du panneau -> température de cellule
    -> puissance continue (PVWatts) -> pertes et onduleur -> kW par kWc installé.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd
import pvlib

from sunshare.core.config import DATA_DIR, Settings
from sunshare.core.seeds import rng_for

SEASON_MONTHS = {"ete": (6, 7, 8), "automne": (9, 10, 11), "hiver": (12, 1, 2), "printemps": (3, 4, 5),
                 "fin_hiver": (2, 3)}  # le Ramadan de 2026 et de 2027 (A20)  # fmt: skip
REFERENCE_YEAR = 2023  # année non bissextile, utilisée seulement pour la position du soleil


@dataclass(frozen=True)
class WeatherSeries:
    """Météo au pas de 15 min. La première journée est la VEILLE (utile aux prévisions)."""

    temp_c: np.ndarray
    ghi: np.ndarray  # irradiance horizontale (W/m2)
    cloud: np.ndarray  # 0 = ciel clair, 1 = totalement couvert
    pv_per_kwp: dict[str, np.ndarray]  # kW produits par kWc, par orientation
    pv_clear_per_kwp: dict[str, np.ndarray]  # idem par ciel clair (pour prévoir)
    source: str
    sun_azimuth: np.ndarray  # degrés, 180 = sud
    sun_elevation: np.ndarray  # degrés au-dessus de l'horizon ; négatif la nuit


@lru_cache(maxsize=1)
def _load_year() -> tuple[pd.DataFrame, str]:
    """Année type : 8760 lignes (ghi, temp, wind) en heures UTC, et le nom de la source."""
    path = DATA_DIR / "processed" / "tmy_safi.csv"
    if path.exists():
        return pd.read_csv(path), "PVGIS 5.3 (année type, Safi)"
    return _synthetic_year(), "ciel clair pvlib + nuages aléatoires (hors ligne)"


def _synthetic_year() -> pd.DataFrame:
    """Plan B hors ligne : ciel clair réduit par un indice de nuages quotidien tiré au sort."""
    rng = np.random.default_rng(0)
    times = pd.date_range(f"{REFERENCE_YEAR}-01-01", periods=8760, freq="h", tz="UTC")
    day_of_year = times.dayofyear.to_numpy()
    clear = _clear_sky(times, 32.30, -9.24)[0]
    daily_index = np.clip(rng.beta(5, 1.5, 365), 0.15, 1.0)  # surtout du beau temps
    temp = 18 + 5 * np.cos(2 * np.pi * (day_of_year - 215) / 365)
    temp = temp + 4 * np.cos(2 * np.pi * (times.hour.to_numpy() - 14) / 24)
    return pd.DataFrame(
        {"month": times.month, "ghi": clear * daily_index[day_of_year - 1], "temp": temp, "wind": 3.0}
    )


def _clear_sky(times: pd.DatetimeIndex, latitude: float, longitude: float) -> tuple[np.ndarray, pd.DataFrame]:
    """Irradiance horizontale par ciel clair (modèle de Haurwitz) et position du soleil."""
    position = pvlib.solarposition.get_solarposition(times, latitude, longitude)
    ghi = pvlib.clearsky.haurwitz(position["apparent_zenith"])["ghi"].to_numpy()
    return ghi, position


@lru_cache(maxsize=4)
def _clearness_table(latitude: float, longitude: float) -> tuple[np.ndarray, np.ndarray]:
    """Indice de clarté horaire (mesuré / ciel clair) et sa moyenne quotidienne sur 365 jours."""
    year, _ = _load_year()
    # PVGIS donne une valeur quasi instantanée, environ 10 min après l'heure pleine.
    times = pd.date_range(f"{REFERENCE_YEAR}-01-01 00:10", periods=8760, freq="h", tz="UTC")
    clear, _ = _clear_sky(times, latitude, longitude)
    ghi = year["ghi"].to_numpy(float)
    index = np.full(8760, np.nan)
    sunny = clear > 60  # l'indice n'a pas de sens la nuit ni au ras de l'horizon
    index[sunny] = np.clip(ghi[sunny] / clear[sunny], 0.02, 1.15)
    hours = np.arange(8760)
    index = np.interp(hours, hours[sunny], index[sunny])
    daily = ghi.reshape(365, 24).sum(1) / np.maximum(clear.reshape(365, 24).sum(1), 1)
    return index, daily


def choose_days(settings: Settings, count: int) -> np.ndarray:
    """Tire au sort `count` jours de l'année type selon la saison et l'état du ciel demandés."""
    year, _ = _load_year()
    _, daily = _clearness_table(settings.site.latitude, settings.site.longitude)
    month_of_day = year["month"].to_numpy().reshape(365, 24)[:, 0]
    candidates = np.flatnonzero(np.isin(month_of_day, SEASON_MONTHS[settings.weather.season]))
    ranked = candidates[np.argsort(daily[candidates])]  # du plus couvert au plus clair
    third = max(1, len(ranked) // 3)
    pool = {"clair": ranked[-third:], "nuageux": ranked[:third], "mixte": ranked}[settings.weather.sky]
    return rng_for(settings.simulation.seed, "jours_meteo").choice(pool, size=count, replace=True)


def build_weather(settings: Settings) -> WeatherSeries:
    """Construit la météo et la production par kWc pour la veille + les jours simulés."""
    site, steps = settings.site, settings.steps_per_day
    days = choose_days(settings, settings.simulation.days + 1)
    year, source = _load_year()
    clearness, _ = _clearness_table(site.latitude, site.longitude)

    # Instants au milieu de chaque pas, en heures UTC depuis le 1er janvier.
    start_utc = settings.simulation.day_start_hour - site.utc_offset_h
    offsets = start_utc + (np.arange(steps) + 0.5) * settings.dt_h
    hours = (days[:, None] * 24 + offsets[None, :]).ravel()
    origin = pd.Timestamp(f"{REFERENCE_YEAR}-01-01", tz="UTC")
    times = pd.DatetimeIndex(origin + pd.to_timedelta(hours, unit="h"))
    clear, position = _clear_sky(times, site.latitude, site.longitude)

    # Indice de clarté interpolé entre deux heures + petite variabilité due aux nuages.
    base_index = np.interp(hours - 10 / 60, np.arange(8760), clearness, period=8760)
    rng = rng_for(settings.simulation.seed, "nuages")
    noise = np.zeros(len(hours))
    for i in range(1, len(noise)):  # bruit autorégressif : un nuage dure plusieurs pas
        noise[i] = 0.8 * noise[i - 1] + rng.normal(0, 0.6)
    cloudiness = np.clip(1 - base_index, 0, 1)
    index = np.clip(base_index + settings.weather.cloud_noise * cloudiness * noise, 0.02, 1.1)
    ghi = index * clear
    temp = np.interp(hours, np.arange(8760), year["temp"].to_numpy(float), period=8760)
    temp = temp + settings.weather.temp_offset_c
    wind = np.interp(hours, np.arange(8760), year["wind"].to_numpy(float), period=8760)

    def output(irradiance: np.ndarray, azimuth: float) -> np.ndarray:
        return _panel_output(settings, irradiance, times, position, temp, wind, azimuth)

    orientations = settings.solar.orientations
    return WeatherSeries(
        temp_c=temp,
        ghi=ghi,
        cloud=np.clip(1 - index, 0, 1),
        pv_per_kwp={name: output(ghi, azimuth) for name, azimuth in orientations.items()},
        pv_clear_per_kwp={name: output(clear, azimuth) for name, azimuth in orientations.items()},
        source=source,
        sun_azimuth=position["azimuth"].to_numpy(),
        sun_elevation=position["apparent_elevation"].to_numpy(),
    )


def _panel_output(
    settings: Settings,
    ghi: np.ndarray,
    times: pd.DatetimeIndex,
    position: pd.DataFrame,
    temp: np.ndarray,
    wind: np.ndarray,
    azimuth: float,
) -> np.ndarray:
    """Puissance utile (kW par kWc) d'un panneau d'orientation donnée.

    PVWatts : P = (G_plan / 1000) x [1 + gamma (T_cellule - 25)] x (1 - pertes) x rendement onduleur.
    """
    cfg = settings.solar
    zenith = position["apparent_zenith"].to_numpy()
    split = pvlib.irradiance.erbs(ghi, zenith, times.dayofyear.to_numpy())  # direct + diffus
    plane = pvlib.irradiance.get_total_irradiance(
        cfg.tilt_deg, azimuth, zenith, position["azimuth"].to_numpy(), split["dni"], ghi, split["dhi"]
    )["poa_global"]
    plane = np.nan_to_num(np.asarray(plane, dtype=float)).clip(min=0)
    cell = pvlib.temperature.faiman(plane, temp, wind)
    dc = (plane / 1000) * (1 + cfg.gamma_pdc * (cell - 25))
    return np.clip(dc * (1 - cfg.performance_loss) * cfg.inverter_efficiency, 0, None)
