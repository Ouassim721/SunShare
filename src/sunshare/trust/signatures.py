"""Signature des messages (HMAC) contre l'usurpation d'identité.

Résout une partie de P6 : sans signature, un tricheur pourrait envoyer « de la part de Maison 4 »
une offre que Maison 4 n'a jamais faite. [Cours SMA — défi « sécurité » de l'IAD]

Chaque agent partage une clé secrète avec le service de vérification (comme le compteur intelligent
partage une clé avec le gestionnaire). HMAC-SHA256 : seul le détenteur de la clé peut signer.
"""

from __future__ import annotations

import hashlib
import hmac

from sunshare.communication.acl import ACLMessage


class KeyRing:
    """Trousseau des clés des agents inscrits."""

    def __init__(self, master_secret: str) -> None:
        self._master = master_secret.encode("utf-8")

    def key_of(self, agent_id: str) -> bytes:
        """Clé propre à l'agent, dérivée d'un secret maître (évite de stocker une table)."""
        return hmac.new(self._master, agent_id.encode("utf-8"), hashlib.sha256).digest()

    def sign(self, message: ACLMessage) -> str:
        """Signature du message par son émetteur (tronquée à 16 caractères, suffisant pour la démo)."""
        text = message.signed_text().encode("utf-8")
        return hmac.new(self.key_of(message.sender), text, hashlib.sha256).hexdigest()[:16]

    def verify(self, message: ACLMessage) -> bool:
        """Vrai si la signature correspond bien à l'émetteur annoncé."""
        return hmac.compare_digest(message.signature, self.sign(message))
