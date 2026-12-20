"""M3 — Marché par négociation bilatérale (P1).

Le mécanisme est entièrement porté par le protocole Contract Net
(`communication/protocols/bilateral_cnp.py`) : il n'y a pas de règle centrale de prix, chaque accord
a le sien. Ce module expose simplement le mécanisme au moteur.
"""

from sunshare.communication.protocols.bilateral_cnp import run_bilateral_negotiation

__all__ = ["run_bilateral_negotiation"]
