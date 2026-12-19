"""Composante de congestion du prix local.

Résout P3 — effet rebond : quand le transformateur approche de sa limite, l'électricité « coûte » plus
cher à cet instant. Les batteries sont incitées à se décharger (elles vendent mieux) et aucune ne se
recharge sur le réseau. C'est un signal doux, complémentaire de l'appel à flexibilité.
"""

from __future__ import annotations


def congestion_fee(load_kw: float, capacity_kw: float, alert_ratio: float, coefficient: float) -> float:
    """Supplément (DH/kWh) : nul sous le seuil d'alerte, puis proportionnel au dépassement.

    supplément = coefficient x max(0, charge / capacité - seuil)
    """
    return coefficient * max(0.0, load_kw / capacity_kw - alert_ratio)
