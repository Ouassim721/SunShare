"""Référence LightGBM centralisée (F8) : arbres de décision boostés sur les données de TOUS les foyers.

Deux modèles : un pour le prochain quart d'heure, un pour les 24 heures (l'horizon est une entrée).
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np

from sunshare.learning.forecasting.features import HOURS, RECENT_STEPS

PARAMETERS = {
    "objective": "l1", "num_leaves": 31, "learning_rate": 0.06, "min_data_in_leaf": 60,
    "feature_fraction": 0.8, "verbosity": -1, "seed": 0, "num_threads": 6,
}  # fmt: skip


def _hourly_rows(inputs: np.ndarray) -> np.ndarray:
    """Une ligne par (exemple, horizon) : la même heure hier, cette semaine, ses voisines, l'horizon."""
    rows = []
    day = inputs[:, RECENT_STEPS : RECENT_STEPS + HOURS]
    habit = inputs[:, RECENT_STEPS + HOURS : RECENT_STEPS + 2 * HOURS]
    for h in range(HOURS):
        around = [day[:, h], habit[:, h], habit[:, (h - 1) % HOURS], habit[:, (h + 1) % HOURS]]
        rows.append(
            np.column_stack([*around, inputs[:, :RECENT_STEPS], inputs[:, -3:], np.full(len(inputs), h)])
        )
    return np.vstack(rows)


class CentralGBM:
    """Modèle global entraîné au centre : précis, mais il faut collecter toutes les courbes."""

    def fit(self, inputs: np.ndarray, targets: np.ndarray) -> CentralGBM:
        import lightgbm as lgb

        self.next_step = lgb.train(PARAMETERS, lgb.Dataset(inputs, targets[:, 0]), 200)
        thin = slice(None, None, 4)  # un exemple sur quatre suffit : les voisins se ressemblent
        hourly = lgb.Dataset(_hourly_rows(inputs[thin]), targets[thin, 1:].T.ravel())
        self.next_day = lgb.train(PARAMETERS, hourly, 250)
        return self

    def save(self, path: Path) -> None:
        """Texte compressé ; date fixe dans l'en-tête, pour que le même modèle donne le même fichier."""
        text = json.dumps([self.next_step.model_to_string(), self.next_day.model_to_string()])
        path.write_bytes(gzip.compress(text.encode("utf-8"), mtime=0))

    @classmethod
    def load(cls, path: Path) -> CentralGBM:
        import lightgbm as lgb

        model = cls()
        texts = json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))
        model.next_step, model.next_day = (lgb.Booster(model_str=text) for text in texts)
        return model

    def predict(self, inputs: np.ndarray) -> np.ndarray:
        first = self.next_step.predict(inputs, num_threads=1)  # peu de lignes : un seul fil suffit
        day = self.next_day.predict(_hourly_rows(inputs), num_threads=1).reshape(HOURS, -1).T
        return np.clip(np.column_stack([first, day]), 0, None)
