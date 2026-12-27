"""Détecteur d'anomalies : repérer un vendeur bizarre sans connaître les triches à l'avance (A19 ; P6).

La réputation ne lit qu'une chose : livré / promis. Ici, on résume TOUTE la journée d'un vendeur en quelques mesures, puis
une forêt d'isolement (Isolation Forest) apprend à quoi ressemble une journée honnête. Un point facile à isoler par des coupes
au hasard est loin des autres : il est suspect. [Cours Science des données — apprentissage non supervisé, anomalies]
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from sunshare.agents.smart_meter import Reading

FEATURES = ("part_manquante", "ventes_en_defaut", "pire_defaut", "dispersion", "defaut_ordinaire")


def describe_day(readings: Sequence[Reading], tolerance: float) -> np.ndarray:
    """Résumé d'une journée de ventes d'UN vendeur, tel que son compteur la voit."""
    promised = np.array([r.promised_kwh for r in readings])
    missing = 1 - np.array([r.ratio for r in readings])
    return np.array([
        float(missing @ promised / promised.sum()),  # énergie promise et jamais arrivée
        float((missing > tolerance).mean()),  # à quelle fréquence ?
        float(missing.max()), float(missing.std()),
        float(np.median(missing)),  # un petit défaut constant se voit ici, pas dans la moyenne
    ])  # fmt: skip


class AnomalyDetector:
    """Apprend la normalité sur des journées sans tricheur connu, puis donne un soupçon à chaque vendeur."""

    def __init__(self, seed: int = 0) -> None:
        from sklearn.ensemble import IsolationForest

        self.forest = IsolationForest(n_estimators=300, random_state=seed)
        self.threshold = float("inf")

    def fit(self, ordinary: np.ndarray) -> AnomalyDetector:
        self.forest.fit(ordinary)
        return self

    def suspicion(self, days: np.ndarray) -> np.ndarray:
        """Plus c'est grand, plus la journée est facile à isoler."""
        return -self.forest.score_samples(days)

    def calibrate(self, ordinary: np.ndarray, false_alarm: float) -> AnomalyDetector:
        """Règle l'alarme sur d'AUTRES journées honnêtes, pour n'accuser à tort qu'une part choisie d'entre elles."""
        self.threshold = float(np.quantile(self.suspicion(ordinary), 1 - false_alarm))
        return self

    def accuses(self, days: np.ndarray) -> np.ndarray:
        return self.suspicion(days) > self.threshold


def roc(scores: np.ndarray, guilty: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Courbe ROC (honnêtes accusés, tricheurs trouvés) et son aire : 0,5 = au hasard, 1 = séparation parfaite."""
    cuts = np.unique(scores)[::-1]
    wrong = np.array([0.0, *((scores[~guilty] >= c).mean() for c in cuts), 1.0])
    right = np.array([0.0, *((scores[guilty] >= c).mean() for c in cuts), 1.0])
    return wrong, right, float(np.sum(np.diff(wrong) * (right[1:] + right[:-1]) / 2))
