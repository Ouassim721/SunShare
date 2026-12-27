"""Prévision conforme : une fourchette autour de la prévision, avec une promesse vérifiable (A18 ; P2, P5).

    python -m sunshare.learning.forecasting.conformal      -> models/forecast_margins.npz

Idée (prévision conforme par découpage) : on garde des journées que le modèle n'a pas apprises, on y mesure ses erreurs, et
on prend la largeur qui aurait couvert 90 % d'entre elles. Aucune hypothèse sur la forme des erreurs. La promesse
suppose que demain ressemble aux jours de réglage : on mesure donc aussi le taux de couverture RÉEL.

Chaque maison calcule SA fourchette avec SES erreurs : rien ne sort de chez elle.
[Cours Science des données — quantiles, validation ; cours Architectures — calcul local]
"""

from __future__ import annotations

import numpy as np

from sunshare.core.config import MODELS_DIR
from sunshare.learning.forecasting.dataset import STEPS, HouseData, build_federated_dataset
from sunshare.learning.forecasting.features import HOURS
from sunshare.learning.forecasting.network import NumpyForecastNet

MARGIN_FILE = "forecast_margins.npz"
LEVEL = 0.90  # part des cas que la fourchette doit contenir


def width(scores: np.ndarray, level: float = LEVEL) -> np.ndarray:
    """Quantile conforme des erreurs de réglage (exemples en lignes) : un rang de plus que le quantile ordinaire."""
    count = len(scores)
    rank = min(count, int(np.ceil((count + 1) * level)))
    return np.sort(scores, axis=0)[rank - 1]


def residuals(net: NumpyForecastNet, house: HouseData, part: str) -> np.ndarray:
    """Vrai moins prévu, heure par heure, dans l'échelle de la maison."""
    return house.targets[part][:, 1:] - net.predict(house.inputs[part])[:, 1:]


def clock_hours(house: HouseData, part: str) -> np.ndarray:
    """Rang dans la journée (0 = première heure du bloc) de chaque heure prévue."""
    first = (house.origins[part] % STEPS) // (STEPS // HOURS)
    return (first[:, None] + np.arange(HOURS)) % HOURS


def difficulty(errors: np.ndarray, hours: np.ndarray) -> np.ndarray:
    """Erreur habituelle de chaque heure de la journée : le soir se prévoit moins bien que la nuit."""
    return np.array([np.abs(errors[hours == h]).mean() for h in range(HOURS)]) + 1e-3


class HourlyBand:
    """Fourchette d'une maison pour chaque heure : même promesse partout, plus large aux heures difficiles."""

    def __init__(self, net: NumpyForecastNet, house: HouseData) -> None:
        self.net, self.house = net, house
        self.usual = difficulty(residuals(net, house, "train"), clock_hours(house, "train"))
        self.scores = self._scores("validation")

    def _scores(self, part: str) -> np.ndarray:
        return np.abs(residuals(self.net, self.house, part)) / self.usual[clock_hours(self.house, part)]

    def half_width(self, part: str = "test", daily: bool = False) -> np.ndarray:
        """Demi-largeur de chaque heure prévue. `daily` : chaque jour, on ajoute les erreurs de la veille au réglage."""
        spread = self.usual[clock_hours(self.house, part)]
        if not daily:
            return width(self.scores.ravel()) * spread
        fresh, origins = self._scores(part), self.house.origins[part]
        result = np.empty_like(spread)
        for i, origin in enumerate(origins):
            seen = origins + STEPS <= origin // STEPS * STEPS  # la journée prévue est entièrement passée
            result[i] = width(np.vstack([self.scores, fresh[seen]]).ravel()) * spread[i]
        return result


def energy_margins(net: NumpyForecastNet, house: HouseData) -> np.ndarray:
    """Énergie à garder en plus de la prévision des k prochaines heures (k = 1 à 24), pour suffire 9 fois sur 10.

    On règle la SOMME, pas chaque heure : les erreurs d'une soirée se compensent en partie.
    Unité : heures de consommation moyenne de la maison.
    """
    return np.clip(width(np.cumsum(residuals(net, house, "validation"), axis=1)), 0, None)


def save_margins(houses: list[HouseData], nets: dict[str, list[NumpyForecastNet]]) -> None:
    """Une marge par foyer, pour chaque façon d'apprendre (« federe » : C6 ; « local » : C2I)."""
    np.savez_compressed(MODELS_DIR / MARGIN_FILE, **{
        f"{method}/{h.name}": energy_margins(net, h).astype(np.float32)
        for method, group in nets.items() for h, net in zip(houses, group, strict=True)
    })  # fmt: skip


def load_margins(names: list[str], method: str) -> np.ndarray:
    """Une ligne par bâtiment. Sans réglage à lui (école, autre quartier) : la marge médiane, ou rien pour l'IA isolée."""
    path = MODELS_DIR / MARGIN_FILE
    if not path.exists():
        return np.zeros((len(names), HOURS))
    with np.load(path) as data:
        known = {k.split("/")[1]: data[k].astype(float) for k in data.files if k.startswith(f"{method}/")}
    usual = np.zeros(HOURS) if method == "local" else np.median(list(known.values()), axis=0)
    return np.stack([known.get(name, usual) for name in names])


def main() -> None:
    """Refait seulement les fourchettes, avec les modèles déjà entraînés (`make train` les refait aussi)."""
    from sunshare.learning.forecasting.service import LOCAL_FILE

    houses = build_federated_dataset()
    common = NumpyForecastNet.load(MODELS_DIR / "federated_forecaster.npz")
    alone = []
    with np.load(MODELS_DIR / LOCAL_FILE) as data:
        for house in houses:
            net = NumpyForecastNet()
            net.weights = [data[f"{house.name}-{k}"].astype(float) for k in range(len(net.weights))]
            alone.append(net)
    save_margins(houses, {"federe": [common] * len(houses), "local": alone})


if __name__ == "__main__":
    main()
