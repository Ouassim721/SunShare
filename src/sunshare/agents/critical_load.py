"""CriticalLoadAgent : centre de santé et pompe à eau (F11).

Résout P8 — blackout : ces agents demandent l'énergie en PRIORITÉ HAUTE quand le réseau tombe.
[Cours SMA — agent réactif] Son comportement vital est un réflexe : besoin non couvert -> REQUEST.
"""

from __future__ import annotations

from sunshare.agents.house import HouseAgent


class CriticalLoadAgent(HouseAgent):
    """Charge vitale. En temps normal, il se comporte comme une maison ; en îlot, il passe devant."""

    @property
    def vital_kwh(self) -> float:
        """Énergie vitale du pas (kWh) : soins, réfrigérateurs médicaux, pression d'eau."""
        return min(self.load_kwh, self.spec.vital_kw * self.model.settings.dt_h)
