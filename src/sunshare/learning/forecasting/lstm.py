"""Référence LSTM centralisée (F8) : réseau récurrent PyTorch, sur CPU.

Le LSTM lit la semaine passée heure par heure (168 valeurs) et prévoit la journée suivante, sous forme
d'écart à l'habitude (comme network.py). Il ne sert que de point de comparaison.
"""

from __future__ import annotations

import numpy as np

from sunshare.learning.forecasting.dataset import STEPS, HouseData
from sunshare.learning.forecasting.features import HOURS, LAG_DAYS, N_OUTPUTS
from sunshare.learning.forecasting.network import HUBER_WIDTH, NumpyForecastNet

SEQUENCE = LAG_DAYS * HOURS
THIN = 4  # un exemple sur quatre (un par heure) : même précision, quatre fois plus rapide


def sequences(house: HouseData, part: str) -> np.ndarray:
    """Semaine passée de chaque exemple, en moyennes horaires normalisées."""
    week = LAG_DAYS * STEPS
    rows = np.stack([house.history_kw[o - week : o] for o in house.origins[part]])
    return (rows.reshape(len(rows), SEQUENCE, -1).mean(axis=2) / house.scale[part][:, None]).astype(
        np.float32
    )


class CentralLSTM:
    """LSTM + couche linéaire, entraîné au centre."""

    def fit(self, houses: list[HouseData], epochs: int = 5, hidden: int = 32) -> CentralLSTM:
        import torch
        from torch import nn

        torch.manual_seed(0)
        torch.set_num_threads(6)
        x = torch.from_numpy(np.vstack([sequences(h, "train")[::THIN] for h in houses]))[..., None]
        calendar = np.vstack([h.inputs["train"][::THIN, -3:] for h in houses]).astype(np.float32)
        residual = [
            (h.targets["train"] - NumpyForecastNet.baseline(h.inputs["train"]))[::THIN] for h in houses
        ]
        y = torch.from_numpy(np.vstack(residual).astype(np.float32))
        self.lstm, self.head = nn.LSTM(1, hidden, batch_first=True), nn.Linear(hidden + 3, N_OUTPUTS)
        parameters = [*self.lstm.parameters(), *self.head.parameters()]
        optimizer = torch.optim.Adam(parameters, lr=4e-3)
        calendar = torch.from_numpy(calendar)
        for _ in range(epochs):
            for rows in torch.randperm(len(x)).split(256):
                output = self._forward(x[rows], calendar[rows])
                loss = nn.functional.huber_loss(output, y[rows], delta=HUBER_WIDTH)
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
        return self

    def _forward(self, x, calendar):
        """Dernier état caché + calendrier -> 25 prévisions."""
        import torch

        _, (state, _) = self.lstm(x)
        return self.head(torch.cat([state[-1], calendar], dim=1))

    def predict(self, house: HouseData, part: str) -> np.ndarray:
        import torch

        with torch.no_grad():
            x = torch.from_numpy(sequences(house, part))[..., None]
            calendar = torch.from_numpy(house.inputs[part][:, -3:].astype(np.float32))
            residual = self._forward(x, calendar).numpy()
        return np.clip(NumpyForecastNet.baseline(house.inputs[part]) + residual, 0, None)
