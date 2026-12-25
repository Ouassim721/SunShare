"""Indicateur de vie privée (P5 ; D5) : combien de données brutes sortent des maisons ?

Une donnée « brute » est une valeur de courbe de charge, de production ou de batterie d'un foyer.
Les ordres de marché (une quantité nette par pas) sont comptés à part, et ils ne sont pas anodins : un
foyer sans panneaux ni batterie demande exactement ce qu'il consomme, donc ses ordres révèlent sa courbe.
Une batterie brouille davantage les pistes. « 0 octet » ne veut donc pas dire « rien à deviner ».
"""

from __future__ import annotations

from sunshare.communication.acl import Ontology
from sunshare.metrics.recorder import Recorder

BYTES_PER_VALUE = 4  # un nombre réel simple précision


def privacy_metrics(rec: Recorder) -> dict[str, float]:
    """Volume de données brutes et nombre d'offres nettes publiées, par jour."""
    stats = rec.model.bus.stats
    raw = stats.raw_values
    return {
        "donnees_brutes_ko": raw * BYTES_PER_VALUE / 1024 / rec.days,
        "offres_marche": stats.by_ontology.get(str(Ontology.MARKET), 0) / rec.days if raw == 0 else 0,
    }
