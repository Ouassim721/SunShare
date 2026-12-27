"""Réputation des vendeurs (P6).

[Cours SMA — confiance] « Si A ne fait pas Q, cela peut rompre la confiance entre les agents. »
Chaque livraison vérifiée met à jour un score entre 0 et 1 :
    r <- r + lambda x (livré / promis - r)          (moyenne mobile exponentielle)
Sous le seuil, le vendeur est exclu ; l'exclusion double à chaque récidive, puis il est réadmis
à l'essai : une erreur se pardonne, une habitude non.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sunshare.core.config import TrustCfg


@dataclass
class ReputationRegistry:
    """Scores de réputation et exclusions en cours."""

    cfg: TrustCfg
    scores: dict[str, float] = field(default_factory=dict)
    excluded_until: dict[str, int] = field(default_factory=dict)
    offences: dict[str, int] = field(default_factory=dict)
    first_exclusion: dict[str, int] = field(default_factory=dict)
    lowest: dict[str, float] = field(default_factory=dict)  # pire score atteint : le « soupçon » (A19)

    def score(self, agent: str) -> float:
        return self.scores.get(agent, 1.0)

    def is_trusted(self, agent: str, step: int) -> bool:
        """Vrai si l'agent a le droit de vendre à ce pas."""
        return not self.cfg.enabled or step >= self.excluded_until.get(agent, 0)

    def update(self, agent: str, delivery_ratio: float, step: int) -> bool:
        """Met à jour le score ; renvoie True si l'agent vient d'être exclu."""
        old = self.score(agent)
        new = old + self.cfg.learning_rate * (delivery_ratio - old)
        self.scores[agent] = new
        self.lowest[agent] = min(new, self.lowest.get(agent, 1.0))
        if new >= self.cfg.threshold or not self.is_trusted(agent, step):
            return False
        offence = self.offences[agent] = self.offences.get(agent, 0) + 1
        self.excluded_until[agent] = step + self.cfg.exclusion_steps * 2 ** (offence - 1)
        self.first_exclusion.setdefault(agent, step)
        self.scores[agent] = self.cfg.threshold  # au retour : à l'essai, juste au seuil
        return True
