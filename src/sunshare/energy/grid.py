"""Réseau national : tarifs, rachat du surplus et plafond d'injection de la loi 82-21 (P1).

Les valeurs viennent de `configs/tariffs/maroc_82_21.yaml` (sources dans docs/sources.md).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sunshare.core.clock import in_window
from sunshare.core.config import TariffCfg


@dataclass
class NationalGrid:
    """Réseau public : toujours disponible, sauf pendant un blackout (P8)."""

    tariff: TariffCfg
    available: bool = True
    produced_kwh: dict[str, float] = field(default_factory=dict)
    exported_kwh: dict[str, float] = field(default_factory=dict)

    def period(self, hour: float) -> str:
        """Plage tarifaire : « creuse », « pleine » ou « pointe »."""
        if in_window(hour, self.tariff.peak_hours):
            return "pointe"
        return "creuse" if in_window(hour, self.tariff.off_peak_hours) else "pleine"

    def retail_price(self, hour: float) -> float:
        """Prix d'achat au réseau (DH/kWh) : c'est le PLAFOND du prix local."""
        ratio = {"creuse": self.tariff.off_peak_ratio, "pleine": 1.0, "pointe": self.tariff.peak_ratio}
        return self.tariff.base_dh_per_kwh * ratio[self.period(hour)]

    def buyback_price(self, hour: float) -> float:
        """Prix de rachat réglementé (DH/kWh) : c'est le PLANCHER du prix local."""
        return self.tariff.buyback_peak if self.period(hour) == "pointe" else self.tariff.buyback_off_peak

    def export_allowance(self, building: str, produced_now: float) -> float:
        """Énergie (kWh) que ce bâtiment peut encore injecter.

        La loi fixe un plafond ANNUEL (20 % de la production). Sur quelques jours simulés, on le
        traduit par un compteur glissant : injection cumulée <= 20 % de la production cumulée.
        """
        if not self.available:
            return 0.0
        produced = self.produced_kwh.get(building, 0.0) + produced_now
        return max(0.0, self.tariff.export_cap_share * produced - self.exported_kwh.get(building, 0.0))

    def record(self, building: str, produced: float, exported: float) -> None:
        """Met à jour les compteurs cumulés de production et d'injection."""
        self.produced_kwh[building] = self.produced_kwh.get(building, 0.0) + produced
        self.exported_kwh[building] = self.exported_kwh.get(building, 0.0) + exported
