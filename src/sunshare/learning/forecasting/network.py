"""Petit réseau de neurones écrit en numpy : même modèle en local, centralisé et fédéré (F8).

Pourquoi numpy ? Le modèle est minuscule (une couche cachée), le code tient sur une page, et la démo
n'a besoin ni de PyTorch ni de GPU. PyTorch est utilisé pour la référence LSTM (lstm.py).

    h = relu(x W1 + b1) ;  y = habitude + h W2 + b2        (prévision RÉSIDUELLE)
Le réseau n'apprend que l'écart à l'habitude de la maison : même non entraîné, il n'est pas absurde.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from sunshare.learning.forecasting.features import HOURS, N_INPUTS, N_OUTPUTS, RECENT_STEPS

HUBER_WIDTH = 0.2  # au-delà de cet écart, l'erreur compte de façon linéaire
Weights = list[np.ndarray]  # [W1, b1, W2, b2] : tout ce qui circule en apprentissage fédéré


class NumpyForecastNet:
    """Perceptron à une couche cachée, entraîné par descente de gradient (Adam)."""

    def __init__(self, hidden: int = 48, seed: int = 0) -> None:
        rng = np.random.default_rng(seed)
        self.weights: Weights = [
            rng.normal(0, np.sqrt(2 / N_INPUTS), (N_INPUTS, hidden)),
            np.zeros(hidden),
            np.zeros((hidden, N_OUTPUTS)),
            np.zeros(N_OUTPUTS),
        ]

    @staticmethod
    def baseline(inputs: np.ndarray) -> np.ndarray:
        """Point de départ : dernier quart d'heure mesuré, puis mélange d'hier et de la semaine."""
        day = inputs[:, RECENT_STEPS : RECENT_STEPS + HOURS]
        habit = inputs[:, RECENT_STEPS + HOURS : RECENT_STEPS + 2 * HOURS]
        return np.hstack([inputs[:, RECENT_STEPS - 1 : RECENT_STEPS], 0.3 * day + 0.7 * habit])

    def predict(self, inputs: np.ndarray) -> np.ndarray:
        """Prévisions dans l'échelle de la maison (à multiplier par `scale` pour des kW)."""
        w1, b1, w2, b2 = self.weights
        hidden = np.maximum(0, inputs @ w1 + b1)
        return np.clip(self.baseline(inputs) + hidden @ w2 + b2, 0, None)

    def train(
        self, inputs: np.ndarray, targets: np.ndarray, epochs: int, rng: np.random.Generator,
        learning_rate: float = 1e-3, batch: int = 64, decay: float = 1e-3,
    ) -> None:  # fmt: skip
        """Entraîne quelques passages (epochs) sur les données fournies, par mini-lots."""
        residual = targets - self.baseline(inputs)
        first = [np.zeros_like(w) for w in self.weights]  # moments d'Adam
        second = [np.zeros_like(w) for w in self.weights]
        step = 0
        for _ in range(epochs):
            order = rng.permutation(len(inputs))
            for start in range(0, len(order), batch):
                rows, step = order[start : start + batch], step + 1
                for k, gradient in enumerate(self._gradients(inputs[rows], residual[rows])):
                    gradient = gradient + decay * self.weights[k]
                    first[k] = 0.9 * first[k] + 0.1 * gradient
                    second[k] = 0.999 * second[k] + 0.001 * gradient**2
                    m, v = first[k] / (1 - 0.9**step), second[k] / (1 - 0.999**step)
                    self.weights[k] = self.weights[k] - learning_rate * m / (np.sqrt(v) + 1e-8)

    def _gradients(self, x: np.ndarray, residual: np.ndarray) -> Weights:
        """Rétropropagation pour l'erreur de Huber : proche de l'erreur absolue (MAE) que l'on mesure,
        donc peu sensible aux pics de consommation imprévisibles (four, sèche-cheveux...)."""
        w1, b1, w2, b2 = self.weights
        pre = x @ w1 + b1
        hidden = np.maximum(0, pre)
        error = np.clip((hidden @ w2 + b2 - residual) / HUBER_WIDTH, -1, 1) / len(x)
        back = (error @ w2.T) * (pre > 0)
        return [x.T @ back, back.sum(axis=0), hidden.T @ error, error.sum(axis=0)]

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, *[w.astype(np.float32) for w in self.weights])

    @classmethod
    def load(cls, path: Path) -> NumpyForecastNet:
        net = cls()
        with np.load(path) as data:
            net.weights = [data[name].astype(float) for name in data.files]
        return net


def weights_bytes(weights: Weights) -> int:
    """Taille d'un envoi de paramètres (float32)."""
    return int(sum(w.size for w in weights) * 4)
