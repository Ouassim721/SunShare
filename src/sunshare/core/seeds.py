"""Graines aléatoires reproductibles (§13.8).

Chaque source d'aléa (météo, consommation, comportement humain, réseau...) a son propre générateur.
Ainsi, changer de configuration (C1 -> C6) ne change NI la météo NI les habitudes : même graine =
même journée, condition indispensable pour comparer équitablement (§9.2).
"""

from __future__ import annotations

import zlib

import numpy as np


def rng_for(seed: int, *labels: object) -> np.random.Generator:
    """Générateur indépendant pour un usage nommé, ex. `rng_for(1, "meteo", jour)`."""
    key = zlib.crc32("/".join(str(x) for x in labels).encode("utf-8"))
    return np.random.default_rng([seed, key])
