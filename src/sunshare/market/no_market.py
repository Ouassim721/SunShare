"""M0 — Pas de marché : la situation actuelle (P1).

Chaque maison consomme d'abord son soleil, injecte au plus 20 % de sa production au tarif réglementé
(loi 82-21) et perd le reste. Aucun message, aucun échange : c'est le point de comparaison.
"""

from __future__ import annotations

from sunshare.market.orders import Clearing


def run_no_market(*_: object) -> Clearing:
    """Séance vide : personne n'échange."""
    return Clearing()
