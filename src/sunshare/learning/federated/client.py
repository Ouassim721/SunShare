"""Client fédéré : une maison qui apprend SANS montrer ses données (P5).

[Cours Architectures — Parameter Server, côté « worker »]
    pull : je reçois les paramètres globaux ;
    calcul local : je les améliore avec MES données ;
    push : je renvoie seulement les nouveaux paramètres.
[Cours Ray — Actor] Un acteur Ray par maison : il garde son état (ses données privées) en mémoire, et
aucune de ses méthodes ne renvoie une courbe de consommation.
"""

from __future__ import annotations

import time

import numpy as np

from sunshare.learning.forecasting.dataset import HouseData
from sunshare.learning.forecasting.network import NumpyForecastNet, Weights


class FederatedClient:
    """Maison participante. Utilisée telle quelle dans les tests, ou comme acteur Ray."""

    def __init__(self, house: HouseData, seed: int, slowness_s: float = 0.0) -> None:
        self._house = house  # privé : le tiret bas rappelle que rien ne doit l'exposer
        self._rng = np.random.default_rng(seed)
        self._slowness_s = slowness_s  # machine lente simulée (hétérogénéité du matériel)

    def train(self, weights: Weights, epochs: int) -> tuple[Weights, int]:
        """Améliore le modèle global sur les données locales ; renvoie (paramètres, nombre d'exemples)."""
        if self._slowness_s:
            time.sleep(self._slowness_s)
        net = NumpyForecastNet()
        net.weights = [w.copy() for w in weights]
        inputs, targets = self._house.inputs["train"], self._house.targets["train"]
        net.train(inputs, targets, epochs, self._rng)
        return net.weights, len(inputs)

    def evaluate(self, weights: Weights) -> float:
        """Erreur de validation (% de la consommation) : un seul nombre sort de la maison."""
        net = NumpyForecastNet()
        net.weights = list(weights)
        scale = self._house.scale["validation"][:, None]
        truth = self._house.targets["validation"][:, 1:]
        error = np.abs(net.predict(self._house.inputs["validation"])[:, 1:] - truth) * scale
        return float(100 * error.mean() / (truth * scale).mean())
