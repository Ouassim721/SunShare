"""Service de prévision utilisé par les agents pendant la simulation (F8).

Alimente P2 (planifier midi et soir) et P5 : en mode « fédéré », chaque maison applique SUR SES
PROPRES DONNÉES le modèle global reçu du Parameter Server. Aucune courbe ne sort de la maison.

- naïf       : demain ressemble à hier (référence obligatoire) ;
- local      : chaque maison n'apprend que sur ses propres journées (IA isolée, C2I) ;
- fédéré     : petit réseau de neurones entraîné par FedAvg (models/federated_forecaster.npz) ;
- centralisé : LightGBM entraîné sur les données de TOUS les foyers ; essayé pour C3R, mais la prévision
               naïve prévoit mieux le TOTAL du quartier (campagne, expérience reglages_centralise) ;
- parfait    : connaît l'avenir ; réservé à la limite théorique C3.

Bulletin météo : le même pour tous, publié une fois le matin (`pv_forecast_kw`). C'est la seule information
sur l'avenir que reçoivent les méthodes autres que « parfait » (ADR-018).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from sunshare.core.config import MODELS_DIR
from sunshare.core.seeds import rng_for
from sunshare.energy.loads import HISTORY_DAYS

if TYPE_CHECKING:
    from sunshare.core.engine import NeighborhoodEngine


# Modèles des deux concurrents, écrits par learning/forecasting/evaluate.py.
LOCAL_FILE, CENTRAL_FILE = "local_forecasters.npz", "central_forecaster.json.gz"


class Forecaster:
    """Prévision naïve saisonnière : la même heure, hier."""

    name = "naif"

    def __init__(self, model: NeighborhoodEngine) -> None:
        self.model = model
        self.steps = model.clock.steps_per_day
        self.offset = HISTORY_DAYS * self.steps  # position du pas 0 dans l'historique
        self.pv_forecast_kw = self._weather_service()
        self.outlook_kwh_per_kwp = self._outlook()

    def _weather_service(self) -> np.ndarray:
        """Prévision solaire : service météo public simulé, avec une erreur relative.

        Par défaut, l'erreur est la même toute la journée. Avec `pv_error_hours`, elle a la même ampleur mais
        dérive au fil des heures (processus autorégressif) : l'observer le matin ne dit plus tout du soir.
        """
        cfg = self.model.settings
        rng = rng_for(cfg.simulation.seed, "prevision_meteo")
        error = rng.normal(0, cfg.forecasting.pv_error, (1, cfg.simulation.days)).repeat(self.steps, axis=1)
        if cfg.forecasting.pv_error_hours is not None:
            keep = float(np.exp(-cfg.dt_h / cfg.forecasting.pv_error_hours))
            shocks = rng.normal(0, cfg.forecasting.pv_error * np.sqrt(1 - keep**2), error.shape[1])
            for t in range(1, error.shape[1]):
                error[0, t] = keep * error[0, t - 1] + shocks[t]
        return np.clip(self.model.pv_kw * (1 + error), 0, None)

    def _outlook(self) -> np.ndarray:
        """Soleil annoncé pour les 24 h qui suivent chaque pas (kWh par kWc installé), le même pour tous.

        Le bulletin couvre aujourd'hui et demain. Le dernier jour simulé n'a pas de lendemain : on suppose
        alors que demain ressemblera à aujourd'hui.
        """
        installed = max(sum(s.pv_kwp for s in self.model.specs), 1e-9)
        ratio = self.pv_forecast_kw.sum(axis=0) / installed * self.model.clock.dt_h
        total = np.r_[0.0, np.cumsum(np.r_[ratio, ratio[-self.steps :]])]
        return total[self.steps : -1] - total[: len(ratio)]

    def load(self, index: int, start: int, count: int) -> np.ndarray:
        """Charge non flexible prévue (kW) pour `count` pas à partir de `start` (une journée au plus)."""
        first = self.offset + start - self.steps
        return self.model.history_kw[index, first : first + count]

    def margin_kwh(self, index: int, start: int, hours: int) -> float:
        """Énergie à prévoir en plus pour suffire 9 fois sur 10 ; une prévision sans fourchette n'en sait rien (A18)."""
        return 0.0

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

        self.nets = self._load_nets(NumpyForecastNet)
        self.margins: np.ndarray | None = None  # lues seulement si une maison demande une fourchette
        self._cache: dict[int, tuple[int, np.ndarray]] = {}

    def _load_nets(self, net_class) -> list:
        """Un réseau par bâtiment : ici, le même pour tous."""
        return [net_class.load(MODELS_DIR / "federated_forecaster.npz")] * len(self.model.specs)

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
            hourly = self.nets[index].predict(inputs)[0, 1:] * scale[0]  # 24 moyennes horaires
            cached = (hour, np.repeat(np.clip(hourly, 0, None), 4))
            self._cache[index] = cached
        shift = start - cached[0] * 4
        values = np.concatenate([cached[1][shift:], cached[1][:shift]])
        return values[:count]

    def margin_kwh(self, index: int, start: int, hours: int) -> float:
        from sunshare.learning.forecasting.conformal import load_margins

        if self.margins is None:
            self.margins = load_margins([spec.id for spec in self.model.specs], self.name)
        now = self.offset + start
        usual_kw = float(self.model.history_kw[index, now - 7 * self.steps : now].mean())
        return float(self.margins[index, max(1, min(hours, 24)) - 1]) * usual_kw


class LocalForecaster(FederatedForecaster):
    """IA isolée : le réseau de chaque foyer n'a vu que les journées de ce foyer.

    Un bâtiment sans modèle à lui (école, commerce, autre quartier) garde le réseau NON entraîné, c'est-à-dire
    son habitude : un mélange d'hier et de sa semaine. Là non plus, aucune donnée ne vient d'un voisin.
    """

    name = "local"

    def _load_nets(self, net_class) -> list:
        with np.load(MODELS_DIR / LOCAL_FILE) as data:
            known = {key: data[key].astype(float) for key in data.files if key != "quartier"}
            same_place = str(data["quartier"]) == self.model.settings.neighborhood.name
        nets = []
        for spec in self.model.specs:
            net = net_class()
            if same_place and f"{spec.id}-0" in known:
                net.weights = [known[f"{spec.id}-{k}"] for k in range(len(net.weights))]
            nets.append(net)
        return nets


class CentralForecaster(Forecaster):
    """Prévision du serveur central : il voit les courbes de tous et les prévoit à chaque quart d'heure.

    Foyers : modèle LightGBM, le meilleur sur la période de validation. Bâtiments de service, absents de
    l'apprentissage : moyenne des sept derniers jours à la même heure.
    """

    name = "centralise"

    def __init__(self, model: NeighborhoodEngine) -> None:
        super().__init__(model)
        from sunshare.learning.forecasting.gbm import CentralGBM

        self.gbm = CentralGBM.load(MODELS_DIR / CENTRAL_FILE)
        self._homes = np.array([spec.is_household for spec in model.specs])
        self._origin, self._values = -1, np.empty(0)

    def load(self, index: int, start: int, count: int) -> np.ndarray:
        if start != self._origin:  # tout le quartier d'un coup
            self._origin, self._values = start, self._predict_all(start)
        return self._values[index, :count]

    def _predict_all(self, start: int) -> np.ndarray:
        """Charge (kW) des 24 heures qui suivent `start`, une ligne par bâtiment ; ne lit que le passé."""
        from sunshare.learning.forecasting.baselines import weekly_mean
        from sunshare.learning.forecasting.features import make_features

        origin, weekday = np.array([self.offset + start]), self.model.clock.weekday(start)
        rows = [make_features(h, origin, self.steps, lambda _: weekday) for h in self.model.history_kw]
        inputs, scales = np.vstack([x for x, _ in rows]), np.concatenate([s for _, s in rows])
        guess = (
            np.where(self._homes[:, None], self.gbm.predict(inputs), weekly_mean(inputs)) * scales[:, None]
        )
        values = np.repeat(guess[:, 1:], self.steps // 24, axis=1)
        values[:, 0] = guess[:, 0]
        return np.clip(values, 0, None)


def make_forecaster(model: NeighborhoodEngine) -> Forecaster:
    """Choisit la prévision selon la configuration ; repli sur le naïf si le modèle manque."""
    method = model.settings.forecasting.method
    if method == "parfait":
        return PerfectForecaster(model)
    if method == "local":
        return LocalForecaster(model)
    if method == "centralise":
        return CentralForecaster(model)
    if method == "federe" and (MODELS_DIR / "federated_forecaster.npz").exists():
        return FederatedForecaster(model)
    return Forecaster(model)
