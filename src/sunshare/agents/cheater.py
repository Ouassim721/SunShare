"""CheaterAgent : maison malveillante (F10).

Crée P6 — triche :
(a) « non_livraison » : promet plus d'énergie qu'elle n'en a, encaisse et ne livre pas ;
(b) « faux_surplus »  : annonce un énorme surplus pour faire chuter le prix, puis se rétracte.
Plus malins (A19), ils cherchent à échapper à la réputation :
(c) « discrete »      : livre toujours un peu moins que promis, sous un seuil bien choisi ;
(d) « intermittente » : comme (a), mais un quart d'heure de temps en temps, au hasard ;
(e) « a_deux »        : deux complices trichent à tour de rôle, le temps que la réputation de l'autre remonte.
[Cours SMA — rupture d'engagement et perte de confiance]
"""

from __future__ import annotations

from sunshare.agents.base import StepContext
from sunshare.agents.house import HouseAgent
from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.core.clock import in_window
from sunshare.core.seeds import rng_for


class CheaterAgent(HouseAgent):
    """Agent cognitif malveillant : il connaît les règles et cherche à les détourner."""

    def __init__(self, model, spec, index, kind: str) -> None:
        super().__init__(model, spec, index)
        self.cheat_kind = kind
        self._rng = rng_for(model.settings.simulation.seed, "tricheur", spec.id)

    def compute_position(self, ctx: StepContext) -> None:
        super().compute_position(ctx)
        if self._active(ctx) and self._dares():
            factor = 3.0 if self.cheat_kind == "faux_surplus" else 1.0
            self.position.phantom = factor * self.model.settings.cheaters.phantom_kw * ctx.dt_h

    def _active(self, ctx: StepContext) -> bool:
        start = self.model.settings.cheaters.start_hour
        return in_window(ctx.hour, [start, self.model.settings.simulation.day_start_hour])

    def _dares(self) -> bool:
        """Annoncer de l'énergie qui n'existe pas, maintenant ? Chaque type de tricheur a sa prudence."""
        if self.cheat_kind == "discrete":
            return False  # il ne promet que du vrai, mais en garde un peu
        if self.cheat_kind == "intermittente":
            return bool(self._rng.random() < self.model.settings.cheaters.cheat_probability)
        if self.cheat_kind == "a_deux":
            trust, cfg = self.model.trust, self.model.settings.trust
            gang = [c for c, kind in self.model.cheaters.items() if kind == "a_deux"]
            best = max(gang, key=lambda c: (trust.score(c), c))
            # La réputation est publique : il ne triche que si une livraison nulle ne suffit pas à l'exclure.
            return best == self.id and trust.score(self.id) * (1 - cfg.learning_rate) >= cfg.threshold
        return True

    def delivery_ratio(self, promised_kwh: float) -> float:
        ratio = super().delivery_ratio(promised_kwh)
        if self.cheat_kind == "discrete" and self._active(self.model.ctx):
            return min(ratio, 1 - self.model.settings.cheaters.withheld_share)
        return ratio

    def selling_price(self, ctx: StepContext) -> float:
        """Casse les prix pour être sûr d'être choisi."""
        return ctx.buyback if self.position.phantom > 0 else super().selling_price(ctx)

    def on_marche_accept_proposal(self, message: ACLMessage) -> list[ACLMessage]:
        bluffing = self.cheat_kind == "faux_surplus" and self.position.phantom > 0
        if not bluffing or "trades" not in message.content:
            return super().on_marche_accept_proposal(message)  # s'engage... sans intention de livrer
        return [  # le prix a déjà chuté : il se rétracte
            self.message(Performative.CANCEL, buyer, Ontology.MARKET, {"trade": number})
            for number, buyer, _ in message.content["trades"]
        ]
