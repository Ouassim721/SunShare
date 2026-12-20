"""Composition du quartier : quels bâtiments, quels équipements, à quel endroit (F1).

Le plan du quartier dépend de `layout_seed` et NON de la graine de simulation : d'une graine à
l'autre, la météo et les habitudes changent, mais le quartier reste le même.
Les équipements sont attribués par quotas exacts (40 % de 10 foyers = 4 foyers), ce qui évite
qu'un tirage malchanceux fausse une comparaison.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from sunshare.core.config import Settings
from sunshare.core.seeds import rng_for

INCOMES = ("modeste", "moyen", "aise")
KIND_LABELS = {
    "maison": "Maison",
    "commerce": "Commerce",
    "ecole": "École",
    "sante": "Centre de santé",
    "pompe": "Pompe à eau",
}


@dataclass
class BuildingSpec:
    """Fiche d'identité d'un bâtiment (données fixes, aucune décision)."""

    kind: str  # maison | commerce | ecole | sante | pompe
    id: str = ""
    label: str = ""
    column: int = 0
    row: int = 0
    income: str | None = None
    income_dh: float = 0.0
    base_kwh_day: float = 0.0
    pv_kwp: float = 0.0
    orientation: str = "sud"
    battery_kwh: float = 0.0
    ac_kw: float = 0.0
    appliances: list[str] = field(default_factory=list)
    priority: bool = False  # foyer prioritaire pour la solidarité (P4)
    medical: bool = False  # réfrigérateur de médicaments déclaré (P8)
    vital_kw: float = 0.0  # charge vitale en cas de blackout (P8)
    donor: bool = False  # volontaire pour donner une part de son surplus
    patience: float = 1.0  # multiplie le dédommagement demandé pour décaler un appareil

    @property
    def street(self) -> int:
        """Rue du bâtiment : deux rangées se font face de part et d'autre d'une rue."""
        return self.row // 2

    @property
    def is_household(self) -> bool:
        return self.kind == "maison"

    @property
    def has_ev(self) -> bool:
        return any(a.startswith("voiture") for a in self.appliances)


def _quota(draws: np.ndarray, probability: float) -> np.ndarray:
    """Choisit exactement round(p x n) éléments : ceux dont le tirage est le plus petit."""
    chosen = np.zeros(len(draws), dtype=bool)
    chosen[np.argsort(draws)[: round(probability * len(draws))]] = True
    return chosen


def _between(bounds: list[float], share: float) -> float:
    return bounds[0] + share * (bounds[1] - bounds[0])


def build_neighborhood(settings: Settings) -> list[BuildingSpec]:
    """Crée la liste des bâtiments, dans l'ordre de placement sur le plan."""
    cfg = settings.neighborhood
    rng = rng_for(cfg.layout_seed, "quartier", cfg.name)
    specs = _households(settings, rng) + _services(settings, rng)

    # Placement : on mélange les bâtiments sur la grille, puis on les numérote dans l'ordre du plan.
    for place, index in enumerate(rng.permutation(len(specs))):
        specs[index].column, specs[index].row = place % cfg.columns, place // cfg.columns
    specs.sort(key=lambda s: (s.row, s.column))
    counters: dict[str, int] = {}
    for spec in specs:
        number = counters[spec.kind] = counters.get(spec.kind, 0) + 1
        spec.id = f"{spec.kind}_{number:02d}"
        alone = cfg.buildings[spec.kind] == 1
        spec.label = KIND_LABELS[spec.kind] if alone else f"{KIND_LABELS[spec.kind]} {number}"
        if not settings.equipment.pv:
            spec.pv_kwp = 0.0
        if not settings.equipment.battery:
            spec.battery_kwh = 0.0
    return specs


def _households(settings: Settings, rng: np.random.Generator) -> list[BuildingSpec]:
    """Foyers de chaque catégorie de revenu, équipés selon les quotas de la configuration."""
    total = settings.neighborhood.buildings["maison"]
    counts = [round(settings.neighborhood.income_shares[i] * total) for i in INCOMES]
    counts[0] += total - sum(counts)
    houses: list[BuildingSpec] = []
    for income, n in zip(INCOMES, counts, strict=True):
        cfg = settings.households[income]
        has_pv = _quota(rng.random(n), cfg.pv_probability)
        has_ev = _quota(rng.random(n), cfg.ev_probability)
        has_heater = _quota(rng.random(n), cfg.heater_probability)
        is_priority = _quota(rng.random(n), cfg.priority_probability)
        is_medical = _quota(rng.random(n), settings.medical_fridge_probability)
        is_donor = _quota(rng.random(n), settings.solidarity_volunteer_probability)
        ev_at_home = _quota(rng.random(n), settings.ev_home_daytime_probability)
        # Une batterie n'a de sens qu'avec des panneaux : les foyers équipés passent d'abord.
        battery_share = min(cfg.battery_probability, float(has_pv.mean()))
        has_battery = _quota(rng.random(n) + (~has_pv) * 10, battery_share)
        size = rng.random((n, 3))
        orientations = rng.choice(list(settings.solar.orientations), n)
        for i in range(n):
            appliances = ["lave_linge"]
            if has_heater[i]:
                appliances += ["chauffe_eau_soir", "chauffe_eau_matin"]
            if has_ev[i]:
                appliances.append("voiture_jour" if ev_at_home[i] else "voiture")
            houses.append(
                BuildingSpec(
                    kind="maison",
                    income=income,
                    income_dh=cfg.monthly_income_dh,
                    base_kwh_day=cfg.base_kwh_day * (0.8 + 0.4 * size[i, 0]),
                    pv_kwp=round(_between(cfg.pv_kwp, size[i, 1]), 1) if has_pv[i] else 0.0,
                    orientation=str(orientations[i]),
                    battery_kwh=round(_between(cfg.battery_kwh, size[i, 2]), 1) if has_battery[i] else 0.0,
                    ac_kw=cfg.ac_kw,
                    appliances=appliances,
                    priority=bool(is_priority[i]),
                    medical=bool(is_medical[i]),
                    vital_kw=settings.loads.medical_fridge_kw if is_medical[i] else 0.0,
                    donor=bool(is_donor[i] and has_pv[i]),
                    patience=float(0.5 + rng.random()),
                )
            )
    return houses


def _services(settings: Settings, rng: np.random.Generator) -> list[BuildingSpec]:
    """Commerces, école, centre de santé et pompe à eau."""
    specs = []
    for kind, number in settings.neighborhood.buildings.items():
        if kind == "maison":
            continue
        cfg = settings.services[kind]
        for _ in range(number):
            specs.append(
                BuildingSpec(
                    kind=kind,
                    base_kwh_day=cfg.base_kwh_day * (0.9 + 0.2 * rng.random()),
                    pv_kwp=cfg.pv_kwp,
                    battery_kwh=cfg.battery_kwh,
                    vital_kw=cfg.vital_kw,
                    appliances=["pompe_citerne"] if kind == "pompe" else [],
                )
            )
    return specs
