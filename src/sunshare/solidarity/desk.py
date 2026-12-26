"""SolidarityDesk : le guichet qui met en relation donateurs et foyers aidés (P4).

[Cours SMA — tableau noir + négociation coopérative] Les foyers dont l'effort est trop élevé déposent une demande
(REQUEST), les producteurs une offre (PROPOSE) ; le guichet répartit au prorata des besoins, avec
une règle publique et identique pour tous (transparence, §11.2) : voir targeting.py.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sunshare.agents.base import StepContext
from sunshare.agents.service import ServiceAgent
from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.coordination.election import DESK, run_election, still_silent
from sunshare.market.double_auction import pair_neighbours
from sunshare.market.orders import EPSILON, Trade
from sunshare.solidarity.community_battery_policy import battery_support_kwh, learn_priority_need
from sunshare.solidarity.donation import donation_kwh
from sunshare.solidarity.social_price import social_kwh
from sunshare.solidarity.targeting import needs_help, request_kwh, request_weight, share_by_weight

if TYPE_CHECKING:
    from sunshare.agents.base import EnergyAgent
    from sunshare.agents.house import HouseAgent
    from sunshare.core.engine import NeighborhoodEngine

MECHANISMS = {  # quels outils chaque mécanisme utilise-t-il ?
    "aucun": set(),
    "prix_social": {"social"},
    "don": {"don"},
    "batterie": {"batterie_solidaire"},
    "complet": {"don", "social", "batterie_solidaire"},
}


class SolidarityDesk(ServiceAgent):
    """Guichet de solidarité."""

    def __init__(self, model: NeighborhoodEngine, house: EnergyAgent | None = None, term: int = 0) -> None:
        super().__init__(model, DESK, "Guichet solidaire", house, term)
        self.tools = MECHANISMS[model.settings.solidarity.mechanism]
        self.needs: dict[str, float] = {}
        self.weights: dict[str, float] = {}
        self.battery_share: dict[str, float] = {}  # part du besoin que la batterie commune peut couvrir
        self.offers: list[tuple[str, str, float, float]] = []  # (vendeur, type, kWh, prix)

    def on_solidarite_request(self, message: ACLMessage) -> None:
        data, cfg = message.content, self.model.settings
        self.needs[message.sender] = data["kwh"]
        self.weights[message.sender] = request_weight(data["effort_pct"], data["tranche"], cfg)
        first = cfg.solidarity.effort_threshold_pct is None or data["tranche"] == "modeste"
        self.battery_share[message.sender] = 1.0 if first else cfg.solidarity.battery_share_others

    def on_solidarite_propose(self, message: ACLMessage) -> None:
        data = message.content
        self.offers.append((message.sender, data["kind"], data["kwh"], data["price"]))

    def run_round(self, ctx: StepContext) -> None:
        """Un tour complet : demandes, offres, répartition, engagements."""
        self.needs.clear()
        self.offers.clear()
        self.warn_rival()
        askers = self._collect()
        self.model.bus.drain()
        by_seller: dict[str, list] = {}
        for trade in self._allocate():
            self.model.open_trades[trade.id] = trade
            by_seller.setdefault(trade.seller, []).append((trade.id, trade.buyer, trade.kwh))
        for seller, trades in by_seller.items():
            self.send(
                self.message(Performative.ACCEPT_PROPOSAL, seller, Ontology.SOLIDARITY, {"trades": trades})
            )
        self.model.bus.drain()
        if self.model.settings.takeover.enabled:
            self._notice_absence(askers)

    def _notice_absence(self, askers: list[HouseAgent]) -> None:
        """Ne rien recevoir est normal quand il n'y a rien à donner : on vérifie après 1 h, 2 h, 4 h... (F4)."""
        patience = self.model.settings.takeover.desk_patience_steps
        for house in askers:
            helped = any(t.kind != "p2p" for t in house.commitments.values())
            watch = house.watches[DESK]
            watch.waiting = 0 if helped else watch.waiting + 1
        moments = {patience * 2**k for k in range(6)}  # attente doublée à chaque fois : peu de messages (P9)
        worried = [h for h in askers if h.watches[DESK].waiting in moments]
        silent = still_silent(self.model, DESK, worried)
        if silent:
            run_election(self.model, DESK, silent)

    def _collect(self) -> list[HouseAgent]:
        """Les foyers à l'effort élevé demandent ; les autres producteurs et la batterie proposent."""
        askers = []
        model, cfg = self.model, self.model.settings.solidarity
        need = 0.0
        helped = {house.id for house in model.buildings if needs_help(house)}
        for house in model.buildings:
            asked = request_kwh(house, model.clock.dt_h) if house.id in helped else 0.0
            if asked > EPSILON:
                need += asked
                askers.append(house)
                content = {
                    "kwh": asked,
                    "effort_pct": round(house.effort_pct(), 1),
                    "tranche": house.spec.income,
                }
                house.send(
                    house.message(Performative.REQUEST, house.host_of(DESK), Ontology.SOLIDARITY, content)
                )
        battery = model.community_battery
        if battery:
            learn_priority_need(battery, need)
        for house in model.buildings:
            if house.id in helped or not model.trust.is_trusted(house.id, model.t):
                continue
            if "don" in self.tools:
                self._offer(house, "don", donation_kwh(house, cfg.donation_share), 0.0)
            if "social" in self.tools:
                self._offer(house, "social", social_kwh(house, cfg.social_quota), cfg.social_price_dh_per_kwh)
        if battery and "batterie_solidaire" in self.tools:
            self._offer(
                battery, "batterie_solidaire", battery_support_kwh(battery), cfg.social_price_dh_per_kwh
            )
        return askers

    def _offer(self, agent, kind: str, kwh: float, price: float) -> None:
        if kwh > EPSILON:
            content = {"kind": kind, "kwh": kwh, "price": price}
            agent.send(agent.message(Performative.PROPOSE, agent.host_of(DESK), Ontology.SOLIDARITY, content))

    def _allocate(self) -> list[Trade]:
        """Sert les besoins : dons d'abord, puis prix social, puis batterie ; au prorata de besoin x poids.

        Chaque mécanisme est traité comme un pot commun : les offres y sont versées dans l'ordre, puis
        réparties. On évite ainsi un engagement par couple (donateur, foyer) : moins de messages (P9).
        """
        trades: list[Trade] = []
        agents = self.model.energy_agents
        for tool in ("don", "social", "batterie_solidaire"):
            offers = [(seller, kwh, price) for seller, kind, kwh, price in self.offers if kind == tool]
            needs = dict(self.needs)
            if tool == "batterie_solidaire":
                needs = {buyer: need * self.battery_share[buyer] for buyer, need in needs.items()}
            total = sum(needs.values())
            given = min(sum(kwh for _, kwh, _ in offers), total)
            left, givers = given, {}
            for seller, kwh, _ in offers:
                part = min(kwh, left)
                left -= part
                if part > EPSILON:
                    givers[seller] = part
                    self._reserve(agents[seller], part)
                if tool == "don" and kwh - part > EPSILON:
                    trades += self._store_donation(seller, kwh - part)
            if given <= EPSILON:
                continue
            receivers = share_by_weight(given, needs, self.weights)
            for buyer, part in receivers.items():
                self.needs[buyer] -= part
                agents[buyer].position.deficit -= part
            trades += pair_neighbours(givers, receivers, offers[0][2], self.model.distance, tool)
        return trades

    def _store_donation(self, seller: str, kwh: float) -> list[Trade]:
        """Garde un don sans preneur dans la batterie communautaire, pour ce soir."""
        battery = self.model.community_battery
        if battery is None or "batterie_solidaire" not in self.tools:
            return []
        stored = min(kwh, battery.position.storage_wish)
        if stored <= EPSILON:
            return []
        battery.position.storage_wish -= stored
        self._reserve(self.model.energy_agents[seller], stored)
        return [Trade(seller, battery.id, stored, 0.0, "don")]

    @staticmethod
    def _reserve(seller, kwh: float) -> None:
        """Retire l'énergie promise de ce que le vendeur peut encore offrir au marché."""
        from_sun = min(seller.position.surplus, kwh)
        seller.position.surplus -= from_sun
        seller.position.battery_offer = max(0.0, seller.position.battery_offer - (kwh - from_sun))
