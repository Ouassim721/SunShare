"""Îlotage : le quartier devient un micro-réseau autonome pendant un blackout (P8, F11).

[Cours SMA — négociation COOPÉRATIVE] Plus de marché : le but est commun, tenir jusqu'au retour du
courant. L'énergie rare est attribuée par PRIORITÉS négociées entre voisins :
    1. vital     : centre de santé, pompe à eau, réfrigérateurs de médicaments ;
    2. essentiel : réfrigérateur et éclairage de chaque foyer ;
    3. confort   : seulement s'il reste du soleil.

    demandeur --REQUEST(priorité, kWh)--> voisins      (du plus proche au plus lointain)
    voisin    --AGREE(kWh) / REFUSE--> demandeur
    demandeur --CANCEL(kWh en trop)--> voisin

Trois cas, selon l'architecture [Cours Architectures] :
- « p2p »        : les maisons s'entraident directement, aucun serveur n'est nécessaire ;
- « centralise » : l'agrégateur répartit... tant que son serveur répond ;
- « aucune »     : chacun pour soi. Les panneaux sans batterie se coupent d'eux-mêmes : un onduleur
                   raccordé au réseau doit s'arrêter quand le réseau tombe (IEEE 1547, anti-îlotage).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.market.double_auction import pair_neighbours
from sunshare.market.orders import EPSILON, Trade

if TYPE_CHECKING:
    from sunshare.agents.base import EnergyAgent, StepContext
    from sunshare.agents.community_battery import CommunityBatteryAgent
    from sunshare.core.engine import NeighborhoodEngine

TIERS = ("vital", "essentiel", "confort")
ASKED_PER_ROUND = 6  # voisins sollicités à la fois : évite d'inonder le réseau de messages (P9)
MORNING_HOUR = 9.0  # heure à partir de laquelle le soleil recharge de nouveau les batteries


@dataclass
class IslandState:
    """Situation d'un bâtiment pendant un pas d'îlotage (kWh)."""

    demand: dict[str, float] = field(default_factory=lambda: dict.fromkeys(TIERS, 0.0))
    missing: dict[str, float] = field(default_factory=lambda: dict.fromkeys(TIERS, 0.0))
    pv_left: float = 0.0  # soleil encore disponible
    battery_left: float = 0.0  # énergie que la batterie peut encore fournir à ce pas
    spare_energy: float = 0.0  # part de la batterie au-delà de la réserve vitale
    battery_used: float = 0.0
    given: float = 0.0
    received: float = 0.0


def split_demand(agent: EnergyAgent, cfg) -> dict[str, float]:
    """Répartit la charge non flexible entre vital, essentiel et confort."""
    load = agent.load_kwh
    if agent.spec.kind in ("sante", "pompe"):  # CriticalLoadAgent
        vital = agent.vital_kwh
        return {"vital": vital, "essentiel": load - vital, "confort": 0.0}
    vital = min(load, agent.spec.vital_kw * cfg.dt_h)
    essential = min(load - vital, cfg.loads.essential_share * load, cfg.loads.essential_cap_kw * cfg.dt_h)
    return {"vital": vital, "essentiel": essential, "confort": load - vital - essential}


def run_islanding(model: NeighborhoodEngine, ctx: StepContext) -> None:
    """Exécute un pas complet en mode îlot et remplit les flux de chaque bâtiment."""
    cfg, mode = model.settings, model.coordination_mode
    agents = [*model.buildings, *([model.community_battery] if model.community_battery else [])]
    steps_until_sun = int(((MORNING_HOUR - ctx.hour) % 24) / ctx.dt_h)

    for agent in agents:
        _serve_own_needs(agent, cfg, ctx, coordinated=mode != "aucune", steps_until_sun=steps_until_sun)
    model.island_vital_need = sum(a.island.demand["vital"] for a in agents)
    if model.community_battery:  # la batterie commune réserve de quoi tenir le vital jusqu'au matin
        _reserve_for_vital(model.community_battery, model.island_vital_need, steps_until_sun, mode)

    if mode == "p2p":
        # P9 — sobriété : la nuit, personne ne peut offrir de confort (soleil seulement) ; demander
        # quand même doublait presque le nombre de messages de l'îlotage.
        sunny = any(a.island.pv_left > EPSILON for a in agents)
        for tier in TIERS if sunny else TIERS[:2]:
            _peer_to_peer_round(model, agents, tier)
    elif mode == "centralise":
        for tier in TIERS:
            _central_round(model, agents, tier)

    for agent in agents:
        _execute(agent, ctx)


def _serve_own_needs(
    agent: EnergyAgent, cfg, ctx: StepContext, coordinated: bool, steps_until_sun: int
) -> None:
    """Chacun couvre d'abord ses propres besoins : soleil, puis batterie (jamais pour le confort si elle est basse)."""
    state = agent.island = IslandState()
    battery = agent.battery
    if agent is agent.model.community_battery:
        state.battery_left = battery.max_discharge(ctx.dt_h, battery.min_soc)
        return
    state.demand = split_demand(agent, cfg)
    state.missing = dict(state.demand)
    # Sans coordination ni batterie, l'onduleur se coupe : le soleil est perdu (anti-îlotage).
    state.pv_left = agent.pv_kwh if coordinated or battery else 0.0
    if battery:
        state.battery_left = battery.max_discharge(ctx.dt_h, battery.min_soc)
    comfortable = battery is not None and battery.soc > cfg.blackout.comfort_min_soc
    for tier in TIERS:
        from_sun = min(state.missing[tier], state.pv_left)
        state.pv_left -= from_sun
        state.missing[tier] -= from_sun
        if battery and (tier != "confort" or comfortable):
            from_battery = min(state.missing[tier], state.battery_left)
            state.battery_left -= from_battery
            state.battery_used += from_battery
            state.missing[tier] -= from_battery
    if battery:  # je garde de quoi tenir mes besoins essentiels jusqu'au prochain soleil
        own_need = (state.demand["vital"] + state.demand["essentiel"]) * steps_until_sun
        stored = battery.max_discharge(1000.0, battery.min_soc) - state.battery_used
        state.spare_energy = max(0.0, stored - own_need)


def _reserve_for_vital(
    battery: CommunityBatteryAgent, vital_need: float, steps_until_sun: int, mode: str
) -> None:
    """Part de la batterie commune disponible pour l'essentiel, une fois le vital assuré jusqu'au matin."""
    stored = battery.battery.max_discharge(1000.0, battery.battery.min_soc)
    battery.island.spare_energy = max(0.0, stored - vital_need * steps_until_sun)
    if mode == "aucune":  # sans coordination, personne ne commande la batterie commune
        battery.island.battery_left = battery.island.spare_energy = 0.0


def available_for(state: IslandState, tier: str) -> float:
    """Ce qu'un agent accepte de donner selon la priorité de la demande (kWh).

    - vital : tout ce que je peux encore fournir ;
    - essentiel : mon soleil et la part de batterie au-delà de ma réserve ;
    - confort : mon soleil seulement.
    """
    if tier == "vital":
        return state.pv_left + state.battery_left
    if tier == "essentiel":
        return state.pv_left + min(state.battery_left, state.spare_energy)
    return state.pv_left


def give(state: IslandState, kwh: float) -> None:
    """Prélève d'abord sur le soleil, puis sur la batterie."""
    from_sun = min(state.pv_left, kwh)
    from_battery = kwh - from_sun
    state.pv_left -= from_sun
    state.battery_left -= from_battery
    state.battery_used += from_battery
    state.spare_energy = max(0.0, state.spare_energy - from_battery)
    state.given += kwh


def take_back(state: IslandState, kwh: float) -> None:
    """Annulation d'une partie d'un don (le demandeur avait reçu assez)."""
    to_battery = min(state.battery_used, kwh)
    state.battery_used -= to_battery
    state.battery_left += to_battery
    state.spare_energy += to_battery
    state.pv_left += kwh - to_battery
    state.given -= kwh


# --- Cas P2P : chaque agent demande à ses voisins, par petits groupes --------------------------------


def _peer_to_peer_round(model: NeighborhoodEngine, agents: list[EnergyAgent], tier: str) -> None:
    """Un niveau de priorité : les demandeurs sollicitent leurs voisins, du plus proche au plus loin."""
    askers = [a for a in agents if a.island.missing[tier] > EPSILON]
    order = {
        a.id: sorted((b.id for b in agents if b is not a), key=lambda b, me=a.id: model.distance(me, b))
        for a in askers
    }
    for first in range(0, len(agents), ASKED_PER_ROUND):
        still = [a for a in askers if a.island.missing[tier] > EPSILON]
        if not still:
            return
        for asker in still:
            for neighbour in order[asker.id][first : first + ASKED_PER_ROUND]:
                content = {"priorite": tier, "kwh": asker.island.missing[tier]}
                topic = f"ilot-{asker.id}"
                model.bus.send(
                    asker.message(Performative.REQUEST, neighbour, Ontology.ISLANDING, content, topic)
                )
        model.bus.drain()


def answer_request(agent: EnergyAgent, message: ACLMessage) -> ACLMessage:
    """Réponse d'un voisin sollicité : AGREE avec une quantité, ou REFUSE."""
    tier = message.content["priorite"]
    kwh = min(message.content["kwh"], available_for(agent.island, tier))
    if kwh <= EPSILON:
        return message.reply(Performative.REFUSE)
    give(agent.island, kwh)
    return message.reply(Performative.AGREE, {"priorite": tier, "kwh": kwh})


def accept_help(agent: EnergyAgent, message: ACLMessage) -> list[ACLMessage]:
    """Le demandeur garde ce dont il a besoin et rend l'excédent au voisin."""
    tier, offered = message.content["priorite"], message.content["kwh"]
    kept = min(offered, agent.island.missing[tier])
    if kept > EPSILON:
        agent.island.missing[tier] -= kept
        agent.island.received += kept
        _record(agent.model, message.sender, agent.id, kept)
    extra = offered - kept
    return [message.reply(Performative.CANCEL, {"kwh": extra})] if extra > 0 else []


def _record(model: NeighborhoodEngine, giver: str, receiver: str, kwh: float) -> None:
    """Inscrit l'entraide comme un échange engagé, au prix social (aucun profit pendant une crise)."""
    price = model.settings.solidarity.social_price_dh_per_kwh
    trade = Trade(giver, receiver, kwh, price, "ilot", committed=True)
    model.open_trades[trade.id] = trade


# --- Cas centralisé : l'agrégateur répartit tout ------------------------------------------------------


def _central_round(model: NeighborhoodEngine, agents: list[EnergyAgent], tier: str) -> None:
    """Répartition par le serveur, au prorata des besoins de ce niveau de priorité."""
    needs = {a.id: a.island.missing[tier] for a in agents if a.island.missing[tier] > EPSILON}
    offers = {a.id: available_for(a.island, tier) for a in agents if available_for(a.island, tier) > EPSILON}
    total_need, total_offer = sum(needs.values()), sum(offers.values())
    if not needs or not offers:
        return
    used, served = min(1.0, total_need / total_offer), min(1.0, total_offer / total_need)
    sellers = {a: q * used for a, q in offers.items()}
    buyers = {a: q * served for a, q in needs.items()}
    for trade in pair_neighbours(sellers, buyers, 0.0, model.distance):
        giver, receiver = model.energy_agents[trade.seller], model.energy_agents[trade.buyer]
        give(giver.island, trade.kwh)
        receiver.island.missing[tier] -= trade.kwh
        receiver.island.received += trade.kwh
        _record(model, trade.seller, trade.buyer, trade.kwh)


# --- Exécution ----------------------------------------------------------------------------------------


def _execute(agent: EnergyAgent, ctx: StepContext) -> None:
    """Traduit l'entraide en flux physiques : ce qui reste de soleil recharge la batterie."""
    state, battery = agent.island, agent.battery
    unserved = sum(state.missing.values())
    from sunshare.agents.base import Flows  # import tardif : base.py importe déjà ce module

    flows = Flows(pv=agent.pv_kwh, load=agent.load_kwh - unserved, unserved=unserved)
    flows.bought, flows.sold = state.received, state.given
    flows.discharge = state.battery_used
    spare_sun = flows.pv + flows.discharge + flows.bought - flows.load - flows.sold
    if battery and spare_sun > EPSILON and flows.discharge <= EPSILON:
        flows.charge = min(spare_sun, battery.max_charge(ctx.dt_h))
        battery.charge(flows.charge)
    if battery and flows.discharge > EPSILON:
        battery.discharge(flows.discharge)
    flows.curtailed = max(0.0, spare_sun - flows.charge)
    agent.flows = flows
