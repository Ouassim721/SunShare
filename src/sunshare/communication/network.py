"""Réseau de communication imparfait : pertes et latence (P9, défi « réseau » de l'IAD).

Le modèle est volontairement simple : chaque message est perdu avec une probabilité donnée, et la
latence s'additionne pour estimer la durée d'une négociation.
"""

from __future__ import annotations

import numpy as np

from sunshare.core.config import NetworkCfg


class ImperfectNetwork:
    """Décide du sort de chaque message."""

    def __init__(self, cfg: NetworkCfg, rng: np.random.Generator) -> None:
        self.loss_probability = cfg.loss_probability
        self.latency_ms = cfg.latency_ms
        self.retries = cfg.retries
        self.rng = rng
        self.total_latency_ms = 0.0

    def delivers(self) -> bool:
        """Vrai si le message arrive ; ajoute sa latence au total."""
        self.total_latency_ms += self.latency_ms
        return self.loss_probability <= 0 or self.rng.random() >= self.loss_probability
