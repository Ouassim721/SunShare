"""Indicateur de vie privée (P5 ; D5) : combien de données brutes sortent des maisons ?

Une donnée « brute » est une valeur de courbe de charge, de production ou de batterie d'un foyer.
Les offres de marché (une quantité nette par pas) sont comptées à part : elles révèlent beaucoup
moins, mais pas rien ; on l'affiche honnêtement.
"""

from __future__ import annotations

from sunshare.communication.acl import Ontology
from sunshare.metrics.recorder import Recorder

BYTES_PER_VALUE = 4  # un nombre réel simple précision


def privacy_metrics(rec: Recorder) -> dict[str, float]:
    """Volume de données brutes et nombre d'offres nettes publiées."""
    stats = rec.model.bus.stats
    raw = stats.raw_values
    return {
        "donnees_brutes_ko": raw * BYTES_PER_VALUE / 1024,
        "offres_marche": stats.by_ontology.get(str(Ontology.MARKET), 0) if raw == 0 else 0,
    }
