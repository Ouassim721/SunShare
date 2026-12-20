"""Service de prévision utilisé par les agents pendant la simulation (F8).

Alimente P2 (planifier midi et soir) et P5 : en mode « fédéré », chaque maison applique SUR SES
PROPRES DONNÉES le modèle global reçu du Parameter Server. Aucune courbe ne sort de la maison.

- naïf    : demain ressemble à hier (référence obligatoire) ;
- fédéré  : petit réseau de neurones entraîné par FedAvg (models/federated_forecaster.npz) ;
- parfait : connaît l'avenir ; réservé à l'optimiseur central C3, borne supérieure théorique.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from sunshare.core.config import MODELS_DIR
from sunshare.core.seeds import rng_for
from sunshare.energy.loads import HISTORY_DAYS

if TYPE_CHECKING:
    from sunshare.core.engine import NeighborhoodEngine


class Forecaster:
    """Prévision naïve saisonnière : la même heure, hier."""

    name = "naif"

    def __init__(self, model: NeighborhoodEngine) -> None:
        self.model = model
        self.steps = model.clock.steps_per_day
        self.offset = HISTORY_DAYS * self.steps  # position du pas 0 dans l'historique
        self.pv_forecast_kw = self._weather_service()

    def _weather_service(self) -> np.ndarray:
        """Prévision solaire : service météo public simulé, avec une erreur relative par jour."""
        cfg = self.model.settings
        rng = rng_for(cfg.simulation.seed, "prevision_meteo")
        error = rng.normal(0, cfg.forecasting.pv_error, (1, cfg.simulation.days)).repeat(self.steps, axis=1)
        return np.clip(self.model.pv_kw * (1 + error), 0, None)

    def load(self, index: int, start: int, count: int) -> np.ndarray:
        """Charge non flexible prévue (kW) pour `count` pas à partir de `start` (une journée au plus)."""
        first = self.offset + start - self.steps
        return self.model.history_kw[index, first : first + count]

    def house(self, index: int, start: int, count: int) -> tuple[np.ndarray, np.ndarray]:
        """Prévisions (charge, soleil) d'une maison, en kW."""
        return self.load(index, start, count), self.pv_forecast_kw[index, start : start + count]


class PerfectForecaster(Forecaster):
    """Connaissance parfaite de la journée (irréaliste, sert de borne supérieure)."""

    name = "parfait"

    def _weather_service(self) -> np.ndarray:
        return self.model.pv_kw

    def load(self, index: int, start: int, count: int) -> np.ndarray:
        return self.model.base_kw[index, start : start + count]


class FederatedForecaster(Forecaster):
    """Modèle global fédéré, exécuté localement par chaque maison."""

    name = "federe"

    def __init__(self, model: NeighborhoodEngine) -> None:
        super().__init__(model)
        from sunshare.learning.forecasting.network import NumpyForecastNet

        self.net = NumpyForecastNet.load(MODELS_DIR / "federated_forecaster.npz")
        self._cache: dict[int, tuple[int, np.ndarray]] = {}

    def load(self, index: int, start: int, count: int) -> np.ndarray:
        """Une inférence par heure et par maison suffit : le résultat est gardé en mémoire."""
        from sunshare.learning.forecasting.features import make_features

        hour = start // 4
        cached = self._cache.get(index)
        if cached is None or cached[0] != hour:
            history = self.model.history_kw[index]
            origin = self.offset + hour * 4
            weekday = self.model.clock.weekday(start)
            inputs, scale = make_features(
                history, np.array([origin]), self.steps, weekday_of=lambda _: weekday
            )
            hourly = self.net.predict(inputs)[0, 1:] * scale[0]  # 24 moyennes horaires
            cached = (hour, np.repeat(np.clip(hourly, 0, None), 4))
            self._cache[index] = cached
        shift = start - cached[0] * 4
        values = np.concatenate([cached[1][shift:], cached[1][:shift]])
        return values[:count]


def make_forecaster(model: NeighborhoodEngine) -> Forecaster:
    """Choisit la prévision selon la configuration ; repli sur le naïf si le modèle manque."""
    method = model.settings.forecasting.method
    if method == "parfait":
        return PerfectForecaster(model)
    if method == "federe" and (MODELS_DIR / "federated_forecaster.npz").exists():
        return FederatedForecaster(model)
    return Forecaster(model)
