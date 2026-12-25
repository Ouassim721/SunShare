"""Batterie : stocke l'énergie de midi pour le soir (P2), et s'use à chaque cycle (P7).

Objet physique passif [Cours SMA — objet vs agent] : il exécute, c'est l'agent maison qui décide.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sunshare.core.config import BatteryCfg


@dataclass
class Battery:
    """Batterie avec pertes réparties à parts égales entre charge et décharge.

    Unités : capacité et contenu en kWh, puissance en kW.
    """

    capacity_kwh: float
    power_kw: float
    round_trip_efficiency: float
    min_soc: float
    wear_cost: float  # DH par kWh déchargé
    energy_kwh: float = 0.0
    charged_kwh: float = 0.0  # cumul absorbé, mesuré côté maison
    discharged_kwh: float = 0.0  # cumul fourni, mesuré côté maison
    start_kwh: float = field(init=False)  # contenu au départ : ce que l'on a reçu, pas gagné

    def __post_init__(self) -> None:
        self.start_kwh = self.energy_kwh

    @classmethod
    def create(
        cls, cfg: BatteryCfg, capacity_kwh: float, power_kw: float | None = None, soc: float | None = None
    ) -> Battery:
        """Crée une batterie d'après la configuration. Par défaut : puissance proportionnelle à la
        capacité, et charge de départ `initial_soc`."""
        return cls(
            capacity_kwh=capacity_kwh,
            power_kw=power_kw if power_kw is not None else capacity_kwh * cfg.power_per_kwh,
            round_trip_efficiency=cfg.round_trip_efficiency,
            min_soc=cfg.min_soc,
            wear_cost=cfg.wear_cost,
            energy_kwh=(cfg.initial_soc if soc is None else soc) * capacity_kwh,
        )

    @property
    def one_way_efficiency(self) -> float:
        """Rendement d'un seul sens : racine du rendement aller-retour (0,85 -> 0,92)."""
        return self.round_trip_efficiency**0.5

    @property
    def soc(self) -> float:
        """État de charge entre 0 et 1 (State of Charge)."""
        return self.energy_kwh / self.capacity_kwh

    def max_charge(self, dt_h: float) -> float:
        """Énergie (kWh) que la batterie peut absorber pendant ce pas."""
        room = (self.capacity_kwh - self.energy_kwh) / self.one_way_efficiency
        return max(0.0, min(self.power_kw * dt_h, room))

    def max_discharge(self, dt_h: float, floor_soc: float | None = None) -> float:
        """Énergie (kWh) que la batterie peut fournir sans descendre sous le plancher."""
        floor = (self.min_soc if floor_soc is None else floor_soc) * self.capacity_kwh
        available = (self.energy_kwh - floor) * self.one_way_efficiency
        return max(0.0, min(self.power_kw * dt_h, available))

    def charge(self, kwh: float) -> None:
        """Stocke `kwh` prélevés ; une partie est perdue en chaleur."""
        self.energy_kwh = min(self.capacity_kwh, self.energy_kwh + kwh * self.one_way_efficiency)
        self.charged_kwh += kwh

    def discharge(self, kwh: float) -> None:
        """Fournit `kwh` utiles ; la batterie se vide d'un peu plus, à cause des pertes."""
        self.energy_kwh = max(0.0, self.energy_kwh - kwh / self.one_way_efficiency)
        self.discharged_kwh += kwh

    @property
    def equivalent_cycles(self) -> float:
        """Cycles équivalents complets = énergie déchargée / capacité."""
        return self.discharged_kwh / self.capacity_kwh

    @property
    def wear_dh(self) -> float:
        """Usure cumulée en DH (P7)."""
        return self.discharged_kwh * self.wear_cost
