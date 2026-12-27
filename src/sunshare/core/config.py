"""Chargement et validation de la configuration (YAML -> objets typés).

Rôle : aucune constante magique dans le code ; tout vient de `configs/` (§13.8).
Une simulation est décrite par une CONFIGURATION (C0..C6, C2I, C3R, H : ce que le quartier sait faire)
et un SCÉNARIO (météo, tricheurs, blackout... : ce qui lui arrive).

Ordre de fusion (le dernier l'emporte) :
    default.yaml <- tarifs <- quartier <- scénario <- configuration <- surcharges
"""

from __future__ import annotations

import copy
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parents[3]
CONFIG_DIR = ROOT / "configs"
DATA_DIR = ROOT / "data"
MODELS_DIR = ROOT / "models"
# Passage rapide (`make experiments --rapide`) : peu de tirages, dans un dossier à part. Il vérifie que toute
# la chaîne fonctionne, sans jamais toucher aux résultats publiés.
QUICK = os.environ.get("SUNSHARE_RAPIDE") == "1"
RESULTS_DIR = ROOT / "experiments" / ("rapide" if QUICK else "results")


# Valeurs permises. Une faute de frappe (« coordonnee ») arrête la simulation au chargement, au lieu de
# changer son comportement en silence et de fausser les résultats.
Season = Literal["ete", "automne", "hiver", "printemps", "fin_hiver"]
Sky = Literal["clair", "nuageux", "mixte"]
MarketMechanism = Literal["aucun", "centralise", "enchere", "bilateral", "consensus"]  # M0 à M4
FlexibilityStrategy = Literal["habitude", "tarif", "isole", "coordonne", "centralise"]
StoragePolicyName = Literal["aucune", "B0", "B1", "B2", "B3", "B3-PD", "centralise"]
ReserveRule = Literal["aucune", "prevision", "fourchette"]
SolidarityMechanism = Literal["aucun", "prix_social", "don", "batterie", "complet"]
CheatKind = Literal["non_livraison", "faux_surplus", "discrete", "intermittente", "a_deux"]
ForecastMethod = Literal["naif", "local", "federe", "centralise", "parfait"]
Mind = Literal["joueur", "regles", "isolee"]
Income = Literal["modeste", "moyen", "aise"]
ServiceKind = Literal["commerce", "ecole", "sante", "pompe"]
BuildingKind = Literal["maison", "commerce", "ecole", "sante", "pompe"]


class Section(BaseModel):
    """Section de configuration : refuse toute clé ou valeur inconnue pour détecter les fautes de frappe."""

    model_config = ConfigDict(extra="forbid")


class SimulationCfg(Section):
    seed: int
    days: int
    step_minutes: int
    day_start_hour: int
    weekday_of_first_day: int


class SiteCfg(Section):
    name: str
    latitude: float
    longitude: float
    altitude_m: float
    utc_offset_h: int
    timezone: str


class WeatherCfg(Section):
    season: Season
    sky: Sky
    temp_offset_c: float
    cloud_noise: float


class SolarCfg(Section):
    performance_loss: float
    inverter_efficiency: float
    gamma_pdc: float
    tilt_deg: float
    orientations: dict[str, float]


class MoveCfg(Section):
    """Usages de la plage [start, end[ dont une part passe à l'heure `to`, sur la même durée."""

    start: float
    end: float
    to: float
    share: float


class FastingCfg(Section):
    active: bool
    known: bool
    moves: list[MoveCfg]


class LoadsCfg(Section):
    activity_shift_minutes: int
    ac_threshold_c: float
    ac_full_c: float
    essential_share: float
    essential_cap_kw: float
    medical_fridge_kw: float
    shop_hours: list[list[float]]
    school_hours: list[list[float]]
    fasting: FastingCfg


class ApplianceCfg(Section):
    power_kw: float
    steps: int
    earliest: float
    deadline: float
    habit_start: float
    interruptible: bool


class AppliancesCfg(Section):
    chauffe_eau_soir: ApplianceCfg
    chauffe_eau_matin: ApplianceCfg
    lave_linge: ApplianceCfg
    voiture: ApplianceCfg
    voiture_jour: ApplianceCfg
    pompe_citerne: ApplianceCfg
    washer_probability: float
    habit_jitter_minutes: int


class BatteryCfg(Section):
    round_trip_efficiency: float
    min_soc: float
    initial_soc: float
    power_per_kwh: float
    pack_cost_usd_per_kwh: float
    usd_to_mad: float
    cycle_life: int

    @property
    def wear_cost(self) -> float:
        """Coût d'usure en DH par kWh déchargé : prix du pack / nombre de cycles (P7)."""
        return self.pack_cost_usd_per_kwh * self.usd_to_mad / self.cycle_life


class CommunityBatteryCfg(Section):
    enabled: bool
    capacity_kwh: float
    power_kw: float
    island_reserve_soc: float


class TransformerCfg(Section):
    capacity_kw: float
    alert_ratio: float
    lookahead_h: float
    cfp_cooldown_steps: int
    congestion_coefficient: float
    fail_hour: float | None


class MarketCfg(Section):
    mechanism: MarketMechanism
    bid_discount: float
    seller_margin: float
    neighbours: int
    bilateral_rounds: int
    consensus_rounds: int
    consensus_step: float
    fail_hour: float | None


class FlexibilityCfg(Section):
    strategy: FlexibilityStrategy
    inconvenience_dh_per_kwh: float
    delay_cost_dh_per_kwh_h: float
    smoothing_dh_per_kwh: float | None  # None : pas de lissage


class StorageCfg(Section):
    policy: StoragePolicyName
    grid_charge: bool
    reserve: ReserveRule


class SolidarityCfg(Section):
    mechanism: SolidarityMechanism
    social_price_dh_per_kwh: float
    social_quota: float
    effort_threshold_pct: float | None  # None : foyers aidés selon une liste fixe
    battery_share_others: float
    donation_share: float


class TrustCfg(Section):
    enabled: bool
    learning_rate: float
    threshold: float
    tolerance: float
    exclusion_steps: int
    penalty_factor: float
    meter_error: float
    incident_probability: float


class CheatersCfg(Section):
    count: int
    kinds: list[CheatKind]
    draw: int
    withheld_share: float
    cheat_probability: float
    phantom_kw: float
    start_hour: float


class BlackoutCfg(Section):
    islanding: bool
    start_hour: float | None
    duration_h: float
    day: int
    aggregator_fails: bool
    comfort_min_soc: float


class PrivacyCfg(Section):
    order_step_kwh: float
    street_orders: bool


class TakeoverCfg(Section):
    enabled: bool
    patience_steps: int
    desk_patience_steps: int
    ping_tries: int
    election_rounds: int
    vote_tries: int
    announce_tries: int


class AggregatorCfg(Section):
    fail_hour: float | None
    overload_penalty: float
    replan_every_h: float | None


class HumansCfg(Section):
    enabled: bool
    adhesion: float
    reaction_delay_steps: int
    forget_probability: float
    player: str | None
    mind: Mind


class ForecastingCfg(Section):
    method: ForecastMethod
    pv_error: float
    pv_error_hours: float | None


class NetworkCfg(Section):
    loss_probability: float
    latency_ms: float
    retries: int  # envois supplémentaires tant qu'aucun accusé n'est revenu (0 : pas d'accusé)


class RLCfg(Section):
    alpha: float
    gamma: float
    epsilon_start: float
    epsilon_min: float
    training_episodes: int
    soc_levels: int
    alpha_min: float
    alpha_half_visits: float
    outlook_edges: list[float]
    outage_probability: float
    outage_penalty: float


class TariffCfg(Section):
    name: str
    base_dh_per_kwh: float
    off_peak_ratio: float
    peak_ratio: float
    off_peak_hours: list[float]
    peak_hours: list[float]
    buyback_peak: float
    buyback_off_peak: float
    export_cap_share: float


class EnvironmentCfg(Section):
    grid_kgco2_per_kwh: float


class HouseholdCfg(Section):
    base_kwh_day: float
    pv_probability: float
    pv_kwp: list[float]
    battery_probability: float
    battery_kwh: list[float]
    ev_probability: float
    heater_probability: float
    ac_kw: float
    priority_probability: float
    monthly_income_dh: float


class ServiceCfg(Section):
    base_kwh_day: float
    pv_kwp: float
    battery_kwh: float
    vital_kw: float = 0.0


class NeighborhoodCfg(Section):
    name: str
    columns: int
    layout_seed: int = 7
    buildings: dict[BuildingKind, int]
    income_shares: dict[Income, float]


class EquipmentCfg(Section):
    pv: bool
    battery: bool


class ConfigurationCfg(Section):
    code: str
    title: str
    shows: str


class ScenarioCfg(Section):
    name: str
    title: str
    problems: list[str]
    summary: str


class Settings(Section):
    """Toute la configuration d'une simulation, validée."""

    simulation: SimulationCfg
    site: SiteCfg
    weather: WeatherCfg
    solar: SolarCfg
    loads: LoadsCfg
    appliances: AppliancesCfg
    battery: BatteryCfg
    community_battery: CommunityBatteryCfg
    transformer: TransformerCfg
    market: MarketCfg
    flexibility: FlexibilityCfg
    storage: StorageCfg
    solidarity: SolidarityCfg
    trust: TrustCfg
    cheaters: CheatersCfg
    blackout: BlackoutCfg
    privacy: PrivacyCfg
    aggregator: AggregatorCfg
    takeover: TakeoverCfg
    humans: HumansCfg
    forecasting: ForecastingCfg
    network: NetworkCfg
    rl: RLCfg
    tariff: TariffCfg
    environment: EnvironmentCfg
    households: dict[Income, HouseholdCfg]
    ev_home_daytime_probability: float
    medical_fridge_probability: float
    solidarity_volunteer_probability: float
    services: dict[ServiceKind, ServiceCfg]
    neighborhood: NeighborhoodCfg
    equipment: EquipmentCfg
    configuration: ConfigurationCfg
    scenario: ScenarioCfg

    @property
    def dt_h(self) -> float:
        """Durée d'un pas en heures (0,25 h) : énergie (kWh) = puissance (kW) x dt_h."""
        return self.simulation.step_minutes / 60.0

    @property
    def steps_per_day(self) -> int:
        return 24 * 60 // self.simulation.step_minutes


def deep_merge(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    """Fusionne deux dictionnaires imbriqués ; les valeurs de `extra` l'emportent."""
    merged = copy.deepcopy(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


@lru_cache(maxsize=64)
def _read_yaml(path: Path) -> dict[str, Any]:
    """Lit un YAML (mis en cache : les campagnes relisent souvent les mêmes fichiers)."""
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def available(kind: str) -> list[str]:
    """Noms disponibles dans un sous-dossier de configs (ex. `available("scenarios")`)."""
    return sorted(p.stem for p in (CONFIG_DIR / kind).glob("*.yaml"))


def _named_file(kind: str, name: str, label: str) -> Path:
    """Fichier d'un sous-dossier de configs. Seuls les noms du catalogue passent, jamais un chemin."""
    names = available(kind)
    if name not in names:
        raise ValueError(f"{label} « {name} » : nom inconnu (choix possibles : {', '.join(names)})")
    return CONFIG_DIR / kind / f"{name}.yaml"


def load_settings(
    configuration: str = "C6",
    scenario: str = "journee_ete_ensoleillee",
    neighborhood: str = "petit",
    overrides: dict[str, Any] | None = None,
) -> Settings:
    """Construit la configuration complète d'une simulation.

    Paramètres : codes des fichiers YAML, plus des surcharges ponctuelles, par exemple
    `{"simulation": {"seed": 3}}`.
    """
    merged = _read_yaml(CONFIG_DIR / "default.yaml")
    for part in (
        CONFIG_DIR / "tariffs" / "maroc_82_21.yaml",
        _named_file("neighborhoods", neighborhood, "quartier"),
        _named_file("scenarios", scenario, "scénario"),
        _named_file("configurations", configuration, "configuration"),
    ):
        merged = deep_merge(merged, _read_yaml(part))
    return Settings.model_validate(deep_merge(merged, overrides or {}))
