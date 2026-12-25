"""Prépare les données réelles : télécharge, nettoie et range de petits fichiers dans data/processed.

Deux sources publiques (docs/sources.md) :
1. PVGIS 5.3 (Commission européenne) : année météo type de Safi, heure par heure ;
2. UCI « Individual Household Electric Power Consumption » : un foyer mesuré chaque minute pendant
   près de 4 ans. On en tire des journées réelles au pas de 15 min.

Les fichiers produits (moins de 1 Mo) sont versionnés : la démo fonctionne donc sans Internet.

Usage : python tools/prepare_data.py [--force]     (--force : retélécharge et refait tout)
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import urllib.request
import zipfile
from collections.abc import Callable
from http.client import HTTPException
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

PVGIS_URL = "https://re.jrc.ec.europa.eu/api/v5_3/tmy?lat=32.30&lon=-9.24&outputformat=json"
# Le serveur UCI coupe souvent les gros téléchargements : miroir identique en second choix.
UCI_URLS = [
    "https://raw.githubusercontent.com/jbrownlee/Datasets/master/household_power_consumption.zip",
    "https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip",
]
UCI_FILE = "household_power_consumption.txt"
HOURS_PER_YEAR = 8760
TIMEOUT_S = 60  # sans réponse pendant ce temps, on passe à l'adresse suivante
DAY_START_HOUR = 7  # une journée SunShare va de 7 h à 7 h (voir core/clock.py)


class DownloadError(Exception):
    """Aucune adresse n'a fourni un fichier valide."""


def check_weather(path: Path) -> None:
    """Refuse tout ce qui n'est pas une année PVGIS complète (page de maintenance, réponse tronquée)."""
    hourly = json.loads(path.read_text(encoding="utf-8"))["outputs"]["tmy_hourly"]
    missing = {"time(UTC)", "G(h)", "T2m", "WS10m"} - set(hourly[0])
    if len(hourly) != HOURS_PER_YEAR or missing:
        raise ValueError(f"{len(hourly)} heures au lieu de {HOURS_PER_YEAR}, colonnes absentes : {missing}")


def check_loads(path: Path) -> None:
    """Refuse une archive illisible, abîmée, ou sans le fichier de mesures."""
    with zipfile.ZipFile(path) as archive:
        archive.getinfo(UCI_FILE)
        if archive.testzip():
            raise ValueError("archive abîmée")


def problem(path: Path, check: Callable[[Path], None]) -> str | None:
    """Raison pour laquelle le fichier est inutilisable, ou None s'il est valide."""
    try:
        check(path)
    except (ValueError, KeyError, TypeError, IndexError, zipfile.BadZipFile) as error:
        return f"contenu inattendu ({type(error).__name__} : {error})"
    return None


def download(urls: list[str], target: Path, check: Callable[[Path], None], force: bool = False) -> None:
    """Télécharge la première adresse qui fournit un fichier VALIDE.

    Un serveur en maintenance répond souvent « 200 OK » avec une page HTML : le code HTTP ne suffit pas,
    on contrôle le contenu. Le fichier arrive sous un nom provisoire et ne prend sa place qu'une fois
    vérifié : un échec ne laisse rien d'invalide dans le cache et n'abîme pas une version correcte.
    """
    if target.exists() and not force and problem(target, check) is None:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    reasons = []
    for url in urls:
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT_S) as response, partial.open("wb") as file:
                shutil.copyfileobj(response, file)
            reason = problem(partial, check)
            if reason is None:
                partial.replace(target)
                return
        except (OSError, HTTPException) as error:
            reason = str(error)
        finally:
            partial.unlink(missing_ok=True)
        reasons.append(f"  {url}\n    {reason}")
    raise DownloadError("\n".join(reasons))


def prepare_weather(force: bool = False) -> Path:
    """Convertit l'année type PVGIS (JSON, UTC) en un CSV compact."""
    download([PVGIS_URL], RAW / "pvgis_tmy_safi.json", check_weather, force)
    hourly = json.loads((RAW / "pvgis_tmy_safi.json").read_text(encoding="utf-8"))["outputs"]["tmy_hourly"]
    frame = pd.DataFrame(hourly)
    time = pd.to_datetime(frame["time(UTC)"], format="%Y%m%d:%H%M")
    result = pd.DataFrame(
        {
            "month": time.dt.month,
            "day": time.dt.day,
            "hour_utc": time.dt.hour,
            "ghi": frame["G(h)"],  # irradiance globale horizontale (W/m2)
            "temp": frame["T2m"],  # température à 2 m (°C)
            "wind": frame["WS10m"],  # vent à 10 m (m/s)
        }
    )
    target = PROCESSED / "tmy_safi.csv"
    result.to_csv(target, index=False)
    return target


def prepare_loads(force: bool = False) -> Path:
    """Extrait des journées réelles de consommation NON flexible au pas de 15 min.

    Le jeu UCI isole trois sous-compteurs (en Wh par minute) :
    - n°2 : buanderie (lave-linge, sèche-linge, réfrigérateur) ;
    - n°3 : chauffe-eau électrique et climatisation.
    Le chauffe-eau, la lessive et la climatisation sont simulés à part (appareils flexibles) : on
    retire donc le sous-compteur 3 en entier et les pointes du sous-compteur 2.
    """
    download(UCI_URLS, RAW / "uci_power.zip", check_loads, force)
    with zipfile.ZipFile(RAW / "uci_power.zip") as archive:
        with archive.open(UCI_FILE) as stream:
            frame = pd.read_csv(
                stream,
                sep=";",
                na_values="?",
                usecols=["Date", "Time", "Global_active_power", "Sub_metering_2", "Sub_metering_3"],
            )
    index = pd.to_datetime(frame["Date"] + " " + frame["Time"], format="%d/%m/%Y %H:%M:%S")
    laundry_peak = (frame["Sub_metering_2"] - 2.0).clip(lower=0)  # ~2 Wh/min = réfrigérateur conservé
    flexible_kw = (frame["Sub_metering_3"] + laundry_peak) * 60 / 1000  # Wh/min -> kW
    base_kw = (frame["Global_active_power"] - flexible_kw).clip(lower=0.05)
    base_kw.index = index
    quarter = base_kw.resample("15min").mean()
    quarter = quarter.interpolate(limit=4)  # comble au plus une heure de mesure manquante

    first = quarter.index[0].normalize() + pd.Timedelta(days=1, hours=DAY_START_HOUR)
    quarter = quarter[quarter.index >= first]
    count = len(quarter) // 96
    days = quarter.to_numpy()[: count * 96].reshape(count, 96).copy()
    dates = pd.date_range(first, periods=count, freq="D")
    complete = ~np.isnan(days).any(axis=1)
    # Journée incomplète : remplacée par la même journée de la semaine précédente (continuité conservée).
    for i in np.flatnonzero(~complete):
        days[i] = days[i - 7] if i >= 7 else np.nanmean(days, axis=0)
    target = PROCESSED / "uci_base_15min.npz"
    np.savez_compressed(
        target,
        kw=days.astype(np.float16),
        month=dates.month.to_numpy(np.int8),
        weekday=dates.day_of_week.to_numpy(np.int8),
    )
    print(
        f"UCI : {count} journées, {np.count_nonzero(~complete)} complétées, moyenne {days.mean() * 24:.1f} kWh/j"
    )
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force", action="store_true", help="retélécharge et refait les fichiers déjà produits"
    )
    force = parser.parse_args().force
    PROCESSED.mkdir(parents=True, exist_ok=True)
    failures = 0
    for name, prepare in (("tmy_safi.csv", prepare_weather), ("uci_base_15min.npz", prepare_loads)):
        target = PROCESSED / name
        if target.exists() and not force:
            print(f"{name} : déjà présent, rien à faire (ajoutez --force pour le refaire)")
            continue
        try:
            prepare(force)
            print(f"{name} : {target.stat().st_size / 1024:.0f} Ko")
        except DownloadError as error:  # l'autre source reste utile : on continue
            failures += 1
            outcome = (
                "la version déjà présente est conservée"
                if target.exists()
                else "fichier absent, le simulateur utilisera des données synthétiques"
            )
            print(f"{name} : téléchargement impossible, {outcome}.\n{error}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
