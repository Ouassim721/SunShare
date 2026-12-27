"""Surveillance du marché : un participant pèse-t-il trop lourd ? (A19 ; P1, P6)

Un gros vendeur peut demander plus cher, un gros acheteur offrir moins, sans tricher : chacun tient ses promesses. Ni le compteur ni la réputation ne
peuvent voir ce problème. On regarde donc la part de chacun dans les ventes, et la concentration du marché (indice de
Herfindahl-Hirschman, utilisé par les autorités de la concurrence) : la somme des parts au carré.
"""

from __future__ import annotations

from collections.abc import Iterable

from sunshare.market.orders import Trade


def market_shares(trades: Iterable[Trade], side: str = "seller") -> dict[str, float]:
    """Part de chaque vendeur (ou acheteur : `side="buyer"`) dans l'énergie échangée au marché (les dons ne comptent pas), du plus gros au plus petit."""
    sold: dict[str, float] = {}
    for trade in trades:
        if trade.kind == "p2p":
            who = getattr(trade, side)
            sold[who] = sold.get(who, 0.0) + trade.kwh
    total = sum(sold.values())
    return {s: kwh / total for s, kwh in sorted(sold.items(), key=lambda x: -x[1])} if total else {}


def concentration(shares: dict[str, float]) -> float:
    """De presque 0 (beaucoup de petits participants) à 1 (un seul). Au-dessus de 0,25, un marché est dit très concentré."""
    return sum(s * s for s in shares.values())
