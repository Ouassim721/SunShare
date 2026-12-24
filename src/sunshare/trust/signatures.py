"""Signature des messages (HMAC) contre l'usurpation d'identité.

Résout une partie de P6 : sans signature, un tricheur pourrait envoyer « de la part de Maison 4 »
une offre que Maison 4 n'a jamais faite. [Cours SMA — défi « sécurité » de l'IAD]

Chaque agent partage une clé secrète avec le service de vérification (comme le compteur intelligent
partage une clé avec le gestionnaire). HMAC-SHA256 : seul le détenteur de la clé peut signer.

L'agent ne reçoit que son `Signer` (sa propre clé) ; le bus garde le `KeyRing` et ne fait que vérifier.
"""

from __future__ import annotations

import hashlib
import hmac

from sunshare.communication.acl import ACLMessage


def _hmac_of(key: bytes, message: ACLMessage) -> str:
    """Signature tronquée à 16 caractères, suffisant pour la démo."""
    return hmac.new(key, message.signed_text().encode("utf-8"), hashlib.sha256).hexdigest()[:16]


class Signer:
    """Stylo d'un agent : signe avec sa seule clé, quel que soit l'émetteur annoncé."""

    def __init__(self, key: bytes) -> None:
        self._key = key

    def sign(self, message: ACLMessage) -> str:
        return _hmac_of(self._key, message)


class KeyRing:
    """Trousseau des clés des agents inscrits."""

    def __init__(self, master_secret: str) -> None:
        self._master = master_secret.encode("utf-8")

    def key_of(self, agent_id: str) -> bytes:
        """Clé propre à l'agent, dérivée d'un secret maître (évite de stocker une table)."""
        return hmac.new(self._master, agent_id.encode("utf-8"), hashlib.sha256).digest()

    def signer(self, agent_id: str) -> Signer:
        """Remet à un agent de quoi signer en son nom, et seulement en son nom."""
        return Signer(self.key_of(agent_id))

    def verify(self, message: ACLMessage) -> bool:
        """Vrai si la signature correspond bien à l'émetteur annoncé."""
        return hmac.compare_digest(message.signature, _hmac_of(self.key_of(message.sender), message))
