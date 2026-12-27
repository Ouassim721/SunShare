"""NeighborhoodEngine : le moteur du quartier, un modèle Mesa (pas de 15 min).

[Cours Architectures — Mesa] Le modèle contient les agents et l'environnement ; `step()` fait avancer
le quartier d'un quart d'heure, et le comportement collectif émerge des décisions individuelles.

Déroulé d'un pas (synchronisation, §12.2) :
    1. environnement  : heure, tarif, état du réseau ;
    2. intentions     : plans des appareils, appel à flexibilité du transformateur (P2, P3) ;
    3. perception     : soleil et consommation, décision de batterie (P7) ;
    4. négociation    : solidarité (P4) puis marché (P1), par messages ACL et délais bornés ;
    5. exécution      : flux physiques ; repli sûr = autoconsommation + réseau national ;
    6. vérification   : compteurs, paiements, réputation (P6) ;
    7. mesure         : indicateurs et conservation de l'énergie.
Pendant un blackout, les étapes 4 et 5 sont remplacées par l'îlotage (P8).
"""

from __future__ import annotations

import mesa
import numpy as np

from sunshare.agents.aggregator import AggregatorAgent
from sunshare.agents.base import EnergyAgent, StepContext
from sunshare.agents.cheater import CheaterAgent
from sunshare.agents.community_battery import CommunityBatteryAgent
from sunshare.agents.consumer import ConsumerAgent
from sunshare.agents.critical_load import CriticalLoadAgent
from sunshare.agents.grid_agent import GridAgent
from sunshare.agents.house import HouseAgent
from sunshare.agents.human_household import HumanHouseholdAgent
from sunshare.agents.human_player import EVERY_HOME, HumanPlayerAgent, RivalAgent
from sunshare.agents.market_agent import MarketAgent
from sunshare.agents.service import ServiceAgent
from sunshare.agents.smart_meter import SmartMeterAgent
from sunshare.agents.transformer_agent import TransformerAgent
from sunshare.communication.bus import LocalBus, MessageBus
from sunshare.communication.network import ImperfectNetwork
from sunshare.communication.protocols.bilateral_cnp import run_bilateral_negotiation
from sunshare.communication.protocols.double_auction import run_double_auction
from sunshare.communication.protocols.flexibility_cfp import run_flexibility_round
from sunshare.communication.protocols.islanding import run_islanding
from sunshare.coordination.congestion_price import congestion_fee
from sunshare.coordination.election import DESK, MARKET, ROLES, TRANSFORMER, run_election, still_silent
from sunshare.coordination.storage_policies import make_storage_policy
from sunshare.core.clock import SimClock
from sunshare.core.config import Settings
from sunshare.core.events import EventLog
from sunshare.core.neighborhood import BuildingSpec, build_neighborhood
from sunshare.core.seeds import rng_for
from sunshare.energy.grid import NationalGrid
from sunshare.energy.loads import HISTORY_DAYS, build_base_load
from sunshare.energy.solar import build_weather
from sunshare.energy.transformer import Transformer
from sunshare.learning.forecasting.service import make_forecaster
from sunshare.market.consensus import run_consensus
from sunshare.market.no_market import run_no_market
from sunshare.market.orders import Clearing, Trade
from sunshare.metrics.recorder import Recorder
from sunshare.solidarity.desk import SolidarityDesk
from sunshare.trust.reputation import ReputationRegistry
from sunshare.trust.signatures import KeyRing

MARKETS = {  # mécanismes M0 à M4 ; M1 passe par l'agrégateur
    "aucun": run_no_market,
    "enchere": run_double_auction,
    "bilateral": run_bilateral_negotiation,
    "consensus": run_consensus,
}


class NeighborhoodEngine(mesa.Model):
    """Quartier complet : physique, agents, négociations et mesures."""

    def __init__(self, settings: Settings, bus: MessageBus | None = None) -> None:
        super().__init__(seed=settings.simulation.seed)
        self.settings = settings
        sim = settings.simulation
        self.clock = SimClock(sim.step_minutes, sim.day_start_hour, sim.weekday_of_first_day)
        self.total_steps = sim.days * self.clock.steps_per_day
        self.t = 0

        self._build_environment()
        self._build_communication(bus)
        self._build_agents()

        # État du pas courant, partagé avec les protocoles.
        self.open_trades: dict[int, Trade] = {}
        self.cancelled_trades: list[Trade] = []
        self.trades: list[Trade] = []
        self.clearing = Clearing()
        self.last_price = float(self.retail_by_step[0])  # dernier prix local connu (DH/kWh)
        self.street_net_kwh = 0.0
        self.island_vital_need = 0.0
        self.flexibility_paid_dh = 0.0
        self.flexibility_kwh = 0.0
        self.events = EventLog()
        self.recorder = Recorder(self)
        self.forecaster = make_forecaster(self)
        self.blackout_until: int | None = None
        self.ctx = self._make_context()

    # ------------------------------------------------------------------ Construction

    def _build_environment(self) -> None:
        """Séries physiques : météo, charge et soleil de chaque bâtiment, tarifs."""
        cfg, steps = self.settings, self.clock.steps_per_day
        self.specs: list[BuildingSpec] = build_neighborhood(cfg)
        self.weather = build_weather(cfg)
        self.history_kw = np.stack([build_base_load(cfg, s, self.weather.temp_c) for s in self.specs])
        self.base_kw = self.history_kw[:, HISTORY_DAYS * steps :]
        self.pv_kw = np.stack([s.pv_kwp * self.weather.pv_per_kwp[s.orientation][steps:] for s in self.specs])
        self.temp_c, self.cloud = self.weather.temp_c[steps:], self.weather.cloud[steps:]
        self.grid = NationalGrid(cfg.tariff)
        self.transformer = Transformer(cfg.transformer.capacity_kw)
        hours = [self.clock.hour(s) for s in range(self.total_steps)]
        self.retail_by_step = np.array([self.grid.retail_price(h) for h in hours])
        self.buyback_by_step = np.array([self.grid.buyback_price(h) for h in hours])

    def _build_communication(self, bus: MessageBus | None) -> None:
        """Transport des messages : en mémoire par défaut, SPADE pour la démonstration."""
        seed = self.settings.simulation.seed
        if bus is None:
            network = ImperfectNetwork(self.settings.network, rng_for(seed, "reseau"))
            keys = KeyRing(f"sunshare-{seed}") if self.settings.trust.enabled else None
            bus = LocalBus(network, keys)
        self.bus = bus

    def _build_agents(self) -> None:
        """Crée les agents du quartier et les inscrit à l'annuaire du bus."""
        cfg = self.settings
        self.trust = ReputationRegistry(cfg.trust)
        self._incident_rng = rng_for(cfg.simulation.seed, "incidents")
        self.cheaters = self._choose_cheaters()
        self.buildings: list[HouseAgent] = [self._make_building(i, s) for i, s in enumerate(self.specs)]
        self.community_battery = CommunityBatteryAgent(self) if cfg.community_battery.enabled else None
        self.transformer_agent = TransformerAgent(self, cfg.transformer)
        self.market = MarketAgent(self)
        self.markets = [self.market]  # carnets en service : un seul, sauf juste après une fausse alerte
        self.takeovers: list[dict] = []  # une ligne par relève réussie
        self.outage_steps = dict.fromkeys(ROLES, 0)  # pas sans service
        self.meter = SmartMeterAgent(self)
        self.grid_agent = GridAgent(self, "reseau", "Réseau national")
        self.desk = SolidarityDesk(self)
        self.aggregator = AggregatorAgent(self) if cfg.market.mechanism == "centralise" else None
        self.storage_policy = self.aggregator or make_storage_policy(
            cfg.storage.policy, cfg.storage.grid_charge
        )

        self.energy_agents: dict[str, EnergyAgent] = {a.id: a for a in self.buildings}
        if self.community_battery:
            self.energy_agents[self.community_battery.id] = self.community_battery
        self.trading_agents = list(self.energy_agents.values())
        services = [
            self.transformer_agent,
            self.market,
            self.meter,
            self.grid_agent,
            self.desk,
            self.aggregator,
        ]
        for agent in [*self.trading_agents, *services]:
            if agent:
                self._enroll(agent)
        self._positions = {s.id: (s.column, s.row) for s in self.specs}
        self._distances: dict[tuple[str, str], float] = {}  # calculées une seule fois

    def _enroll(self, agent) -> None:
        """Inscrit un agent à l'annuaire et lui remet sa clé de signature."""
        self.bus.register(agent.id, agent.receive)
        if self.bus.keys:
            agent.signer = self.bus.keys.signer(agent.id)
        # Mesa numérote les agents dans une table commune qui retient chaque modèle pour toujours : une campagne
        # finissait par remplir la mémoire. Cette numérotation ne nous sert pas.
        mesa.Agent._ids.pop(self, None)

    def _choose_cheaters(self) -> dict[str, str]:
        """Désigne les maisons malveillantes (P6) parmi celles qui ont des panneaux."""
        cfg = self.settings.cheaters
        candidates = [s.id for s in self.specs if s.is_household and s.pv_kwp > 0 and not s.priority]
        draw = [cfg.draw] if cfg.draw else []
        order = rng_for(self.settings.neighborhood.layout_seed, "tricheurs", *draw).permutation(
            len(candidates)
        )
        return {candidates[i]: cfg.kinds[n % len(cfg.kinds)] for n, i in enumerate(order[: cfg.count])}

    def _make_building(self, index: int, spec: BuildingSpec) -> HouseAgent:
        """Choisit la bonne classe d'agent pour un bâtiment."""
        humans = self.settings.humans
        if spec.id == humans.player or (humans.player == EVERY_HOME and spec.is_household):
            if humans.mind == "joueur":
                return HumanPlayerAgent(self, spec, index)
            return RivalAgent(self, spec, index, humans.mind)
        if spec.id in self.cheaters:
            return CheaterAgent(self, spec, index, self.cheaters[spec.id])
        if spec.kind in ("sante", "pompe"):
            return CriticalLoadAgent(self, spec, index)
        if spec.is_household and self.settings.humans.enabled:
            return HumanHouseholdAgent(self, spec, index)
        if spec.pv_kwp == 0 and spec.battery_kwh == 0:
            return ConsumerAgent(self, spec, index)
        return HouseAgent(self, spec, index)

    # ------------------------------------------------------------------ Un pas de simulation

    def step(self) -> None:
        """Avance d'un quart d'heure (voir le déroulé en tête de module)."""
        if self.t >= self.total_steps:
            self.running = False
            return
        self.bus.step = self.t
        self._update_grid_state()
        ctx = self.ctx = self._make_context()
        self._reset_step()
        self._form_intentions(ctx)
        self._perceive(ctx)
        if ctx.grid_available:
            self._negotiate(ctx)
            self._execute(ctx)
            self.meter.send_all(self.meter.verify(ctx))
            self.bus.drain()
        else:
            run_islanding(self, ctx)
            self.trades = [t for t in self.open_trades.values() if t.committed]
            for trade in self.trades:
                trade.delivered_kwh = trade.kwh
                self.energy_agents[trade.buyer].ledger.purchase_cost += trade.kwh * trade.price
                self.energy_agents[trade.seller].ledger.sale_income += trade.kwh * trade.price
        for house in self.buildings:
            house.finish_step(ctx)
        self._measure(ctx)
        self.markets = [m for m in self.markets if m.alive] or [self.market]
        for service in (self.market, self.transformer_agent, self.desk):
            self.outage_steps[service.role] += not service.alive
        self.t += 1

    def run(self) -> NeighborhoodEngine:
        """Simule jusqu'à la fin de la dernière journée."""
        while self.t < self.total_steps:
            self.step()
        return self

    def _make_context(self) -> StepContext:
        step = min(self.t, self.total_steps - 1)
        hour = self.clock.hour(step)
        cfg = self.settings.transformer
        coordinated = self.settings.flexibility.strategy == "coordonne" and self.transformer_agent.alive
        fee = congestion_fee(
            self.transformer.load_kw, cfg.capacity_kw, cfg.alert_ratio, cfg.congestion_coefficient
        )
        return StepContext(
            step=step, hour=hour, label=self.clock.label(step), dt_h=self.clock.dt_h,
            period=self.grid.period(hour), retail=self.grid.retail_price(hour),
            buyback=self.grid.buyback_price(hour), congestion_fee=fee if coordinated else 0.0,
            grid_available=self.grid.available,
        )  # fmt: skip

    def _reset_step(self) -> None:
        self.open_trades.clear()
        self.cancelled_trades.clear()
        self.trades = []
        self.clearing = Clearing()
        for agent in self.trading_agents:
            agent.begin_step()

    def _form_intentions(self, ctx: StepContext) -> None:
        """Plans de la journée, puis appel à flexibilité si une congestion approche."""
        coordinated = self.settings.flexibility.strategy == "coordonne"
        if self.clock.slot(ctx.step) == 0:
            day = self.clock.day(ctx.step)
            if coordinated:
                self._publish_morning_forecast(day)
            for house in self.buildings:
                house.start_day(day)
            self.bus.drain()  # les plans annoncés arrivent au transformateur
            if self.aggregator:
                self.aggregator.start_day(day)
        elif self.aggregator and ctx.grid_available:
            self.aggregator.replan(ctx)
        elif coordinated and ctx.grid_available and self.settings.takeover.enabled:
            self._notice_publications()
        if coordinated and ctx.grid_available:
            run_flexibility_round(self, ctx)

    def _publish_morning_forecast(self, day: int) -> None:
        """L'agent transformateur publie sa prévision ; s'il se tait, on le remplace avant de planifier."""
        self.transformer_agent.warn_rival()
        if self.transformer_agent.alive:
            self.transformer_agent.start_day(day)
            self.transformer_agent.send(self.transformer_agent.publish_forecast())
            self.bus.drain()
        if self.settings.takeover.enabled:
            silent = still_silent(self, TRANSFORMER, self.trading_agents)
            if silent:
                run_election(self, TRANSFORMER, silent)

    def _notice_publications(self) -> None:
        """À chaque pas, l'agent transformateur publie le supplément de prix. S'il manque, il est peut-être en panne."""
        if self.transformer_agent.alive:
            self.transformer_agent.warn_rival()
            self.bus.drain()
            return
        silent = still_silent(self, TRANSFORMER, self.trading_agents)
        patience = self.settings.takeover.patience_steps
        worried = [a for a in silent if a.watches[TRANSFORMER].silence >= patience]
        if worried:
            run_election(self, TRANSFORMER, worried)

    def _perceive(self, ctx: StepContext) -> None:
        for house in self.buildings:
            house.perceive(ctx)
        self.street_net_kwh = sum(h.pv_kwh - h.load_kwh for h in self.buildings)
        if ctx.grid_available:
            if self.aggregator:
                self.aggregator.correct(ctx)
            for agent in self.trading_agents:
                agent.decide_storage(ctx)
                agent.compute_position(ctx)

    def _negotiate(self, ctx: StepContext) -> None:
        """Solidarité d'abord (coopération), marché ensuite (compétition)."""
        if self.desk.tools:
            self.desk.run_round(ctx)
        if self.aggregator:
            self.clearing = self.aggregator.dispatch(ctx)
        else:
            self.clearing = MARKETS[self.settings.market.mechanism](self, ctx)
        self.last_price = ctx.retail if self.clearing.price is None else self.clearing.price
        self.trades = [t for t in self.open_trades.values() if t.committed]

    def _execute(self, ctx: StepContext) -> None:
        """Livraisons réelles, puis équilibre physique de chaque bâtiment."""
        promised = dict.fromkeys(self.energy_agents, 0.0)
        for trade in self.trades:
            promised[trade.seller] += trade.kwh
        bought, sold = dict.fromkeys(promised, 0.0), dict.fromkeys(promised, 0.0)
        ratios = {
            name: self.energy_agents[name].delivery_ratio(kwh) * self._incident(kwh)
            for name, kwh in promised.items()
        }
        for trade in self.trades:
            trade.delivered_kwh = trade.kwh * ratios[trade.seller]
            sold[trade.seller] += trade.delivered_kwh
            bought[trade.buyer] += trade.delivered_kwh
        for agent in self.trading_agents:
            allowance = self.grid.export_allowance(agent.id, agent.pv_kwh)
            flows = agent.settle(ctx, bought[agent.id], sold[agent.id], allowance)
            self.grid.record(agent.id, flows.pv, flows.grid_export)

    def _incident(self, promised_kwh: float) -> float:
        """Un vendeur honnête peut livrer moins que promis (nuage, four allumé) : un défaut n'est pas une preuve (A19)."""
        chance = self.settings.trust.incident_probability
        if chance == 0 or promised_kwh <= 0 or self._incident_rng.random() >= chance:
            return 1.0
        return float(self._incident_rng.uniform(0.3, 1.0))

    def _measure(self, ctx: StepContext) -> None:
        net_kwh = sum(a.flows.grid_import - a.flows.grid_export for a in self.trading_agents)
        was_overloaded = self.transformer.overloaded
        self.transformer.record(net_kwh / ctx.dt_h)
        if self.transformer.overloaded and not was_overloaded:
            text = f"Surcharge du transformateur : {self.transformer.load_kw:.0f} kW pour {self.transformer.capacity_kw:.0f} kW"
            self.events.add(ctx.step, "surcharge", text)
        self.recorder.record(ctx)

    # ------------------------------------------------------------------ Blackout (P8)

    def _update_grid_state(self) -> None:
        """Déclenche ou termine les pannes prévues par le scénario."""
        cfg, agg = self.settings.blackout, self.settings.aggregator
        slot, day = self.clock.slot(self.t), self.clock.day(self.t)
        if cfg.start_hour is not None and day == cfg.day and slot == self.clock.slot_of_hour(cfg.start_hour):
            self.start_blackout(cfg.duration_h)
            if cfg.aggregator_fails:
                self.fail_aggregator()
        if agg.fail_hour is not None and day == 0 and slot == self.clock.slot_of_hour(agg.fail_hour):
            self.fail_aggregator()
        for role, hour in (
            (MARKET, self.settings.market.fail_hour), (TRANSFORMER, self.settings.transformer.fail_hour),
        ):  # fmt: skip
            if hour is not None and day == 0 and slot == self.clock.slot_of_hour(hour):
                self.fail_service(role)
        if self.blackout_until is not None and self.t >= self.blackout_until:
            self.end_blackout()

    def start_blackout(self, duration_h: float) -> None:
        """Coupe le réseau national (aussi appelé en direct depuis l'interface)."""
        if not self.grid.available:
            return
        self.grid.available = False
        self.blackout_until = self.t + round(duration_h / self.clock.dt_h)
        self.events.add(self.t, "blackout", "Le réseau national est coupé : le quartier passe en mode îlot")
        self.grid_agent.send(self.grid_agent.announce(False))
        self.bus.drain()

    def end_blackout(self) -> None:
        """Retour du courant : les appareils en attente sont replanifiés."""
        self.grid.available = True
        self.blackout_until = None
        self.events.add(self.t, "blackout", "Le réseau national est rétabli")
        self.grid_agent.send(self.grid_agent.announce(True))
        self.bus.drain()
        for house in self.buildings:
            house.plan_day()
        self.bus.drain()

    def fail_aggregator(self) -> None:
        """Panne du serveur central (sans effet en P2P : il n'y en a pas)."""
        if self.aggregator and self.aggregator.alive:
            self.aggregator.fail(self.t)

    def fail_service(self, role: str) -> None:
        """Panne d'un service commun : carnet d'ordres (« marche »), agent transformateur ou guichet solidaire."""
        services = {a.role: a for a in (self.market, self.transformer_agent, self.desk)}
        if role == MARKET and self.settings.market.mechanism != "enchere":
            return  # pas de carnet d'ordres, donc rien à couper
        if services[role].alive:
            services[role].fail(self.t)

    def fail_busiest(self) -> None:
        """Coupe le nœud le plus chargé de cette architecture : le serveur central, ou le carnet d'ordres (A7, A10)."""
        if self.aggregator:
            self.fail_aggregator()
        else:
            self.fail_service(MARKET)

    def host_service(self, role: str, house: EnergyAgent, term: int) -> ServiceAgent:
        """Relance un service chez la maison élue (coordination/election.py)."""
        if role == MARKET:
            self.market = service = MarketAgent(self, house, term)
            self.markets.append(service)
        elif role == DESK:
            self.desk = service = SolidarityDesk(self, house, term)
        else:
            calls = self.transformer_agent.cfp_count  # le compteur d'appels mesure la journée, pas un hôte
            service = TransformerAgent(self, self.settings.transformer, house, term)
            self.transformer_agent, service.cfp_count = service, calls
        self._enroll(service)
        self.takeovers.append({"step": self.t, "service": role, "host": house.id, "term": term})
        self.events.add(self.t, "info", f"{service.label} : nouvel hôte élu, mandat {term}")
        return service

    @property
    def coordination_mode(self) -> str:
        """Qui répartit l'énergie en mode îlot ? p2p | centralise | aucune."""
        if not self.settings.blackout.islanding:
            return "aucune"
        if self.aggregator:
            return "centralise" if self.aggregator.alive else "aucune"
        return "p2p"

    # ------------------------------------------------------------------ Petits services aux agents

    @property
    def solidarity_uses_battery(self) -> bool:
        return "batterie_solidaire" in self.desk.tools

    def label_of(self, agent_id: str) -> str:
        for service in (self.market, self.transformer_agent, self.desk):
            if service.house and service.id == agent_id:
                return service.label
        agent = self.energy_agents.get(agent_id)
        return agent.label if agent else agent_id

    def distance(self, a: str, b: str) -> float:
        """Distance sur le plan ; changer de rue coûte plus cher (flux plus courts à l'écran)."""
        known = self._distances.get((a, b))
        if known is None:
            known = self._distances[a, b] = self._street_distance(a, b)
        return known

    def _street_distance(self, a: str, b: str) -> float:
        center = (
            self.settings.neighborhood.columns / 2,
            len(self.specs) / self.settings.neighborhood.columns / 2,
        )
        (xa, ya), (xb, yb) = self._positions.get(a, center), self._positions.get(b, center)
        return abs(xa - xb) + abs(ya - yb) + 2 * abs(ya // 2 - yb // 2)

    def planned_flex_kw(self, house: HouseAgent, start: int, count: int) -> np.ndarray:
        """Puissance des appareils flexibles déjà planifiés par une maison (kW)."""
        power = np.zeros(count)
        for task in house.tasks:
            for step in task.plan:
                if start <= step < start + count and not task.finished:
                    power[step - start] += task.power_kw
        return power

    def aggregate_forecast(self, start: int, count: int) -> np.ndarray:
        """Bilan prévu du quartier (kW) : mesure d'hier au transformateur moins le soleil annoncé."""
        load = sum(self.forecaster.load(i, start, count) for i in range(len(self.buildings)))
        return load - self.forecaster.pv_forecast_kw[:, start : start + count].sum(axis=0)

    def gossip_links(self, names: list[str], neighbours: int) -> np.ndarray:
        """Matrice de voisinage (lignes de somme 1) pour le consensus de prix M4."""
        size = len(names)
        links = np.eye(size)
        for i, a in enumerate(names):
            near = sorted(range(size), key=lambda j, a=a: self.distance(a, names[j]))[: neighbours + 1]
            for j in near:
                links[i, j] = links[j, i] = 1.0
        return links / links.sum(axis=1, keepdims=True)


def simulate(
    configuration: str, scenario: str, neighborhood: str = "petit", **overrides
) -> NeighborhoodEngine:
    """Raccourci : construit et simule un quartier, ex. `simulate("C6", "tricheurs")`."""
    from sunshare.core.config import load_settings

    return NeighborhoodEngine(load_settings(configuration, scenario, neighborhood, overrides)).run()
