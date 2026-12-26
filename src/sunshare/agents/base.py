"""Socle commun des agents : contexte du pas, bilan d'énergie, facture et réception des messages.

[Cours SMA] Un agent est AUTONOME (il contrôle son état et ses actions), SITUÉ (il perçoit son
environnement) et SOCIAL (il communique par messages ACL). Ici, l'environnement est le moteur Mesa.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING

import mesa

from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.coordination.election import Elector
from sunshare.energy.battery import Battery
from sunshare.market.orders import EPSILON, Order, Trade

if TYPE_CHECKING:
    from sunshare.core.engine import NeighborhoodEngine
    from sunshare.trust.signatures import Signer


@dataclass(frozen=True)
class StepContext:
    """Informations publiques d'un pas de 15 min, visibles par tous les agents."""

    step: int
    hour: float
    label: str
    dt_h: float
    period: str  # creuse | pleine | pointe
    retail: float  # prix d'achat au réseau (DH/kWh)
    buyback: float  # prix de rachat réglementé (DH/kWh)
    congestion_fee: float  # supplément publié par le transformateur quand il approche sa limite (P3)
    grid_available: bool


class Action(StrEnum):
    """Actions possibles d'une batterie : ce sont aussi les actions A du MDP (§7.1)."""

    CHARGE = "charger"
    DISCHARGE = "decharger"
    SELL = "vendre"
    WAIT = "attendre"


@dataclass
class StorageDecision:
    """Décision de batterie pour le pas : une action, une limite éventuelle, une justification."""

    action: Action = Action.WAIT
    limit_kwh: float = float("inf")
    from_grid: bool = False  # autorise la recharge sur le réseau national
    reason: str = ""


@dataclass
class Position:
    """Ce que l'agent peut offrir ou demander à ses voisins pendant ce pas (kWh)."""

    surplus: float = 0.0  # solaire en trop
    battery_offer: float = 0.0  # énergie que la batterie accepte de vendre
    deficit: float = 0.0  # besoin non couvert
    storage_wish: float = 0.0  # énergie que la batterie aimerait acheter
    phantom: float = 0.0  # faux surplus annoncé (tricheurs seulement, P6)


@dataclass
class Flows:
    """Bilan d'énergie d'un bâtiment sur un pas (kWh).

    Conservation : pv + discharge + bought + grid_import
                   = load + charge + sold + grid_export + curtailed
    (load est l'énergie réellement servie ; unserved est la demande non satisfaite en blackout)
    """

    pv: float = 0.0
    load: float = 0.0
    charge: float = 0.0
    discharge: float = 0.0
    bought: float = 0.0
    sold: float = 0.0
    grid_import: float = 0.0
    grid_export: float = 0.0
    curtailed: float = 0.0
    unserved: float = 0.0

    def imbalance(self) -> float:
        """Écart de conservation : doit être nul (vérifié par les tests)."""
        inputs = self.pv + self.discharge + self.bought + self.grid_import
        outputs = self.load + self.charge + self.sold + self.grid_export + self.curtailed
        return inputs - outputs


@dataclass
class Ledger:
    """Comptes d'un bâtiment en DH."""

    grid_cost: float = 0.0
    purchase_cost: float = 0.0
    sale_income: float = 0.0
    export_income: float = 0.0
    flexibility_income: float = 0.0
    penalties: float = 0.0
    cheat_loss: float = 0.0  # payé mais jamais livré (P6)

    @property
    def bill(self) -> float:
        """Facture nette : négative si le foyer gagne plus qu'il ne dépense."""
        income = self.sale_income + self.export_income + self.flexibility_income
        return self.grid_cost + self.purchase_cost + self.penalties - income


class SunAgent(mesa.Agent):
    """Agent communicant : reçoit des messages ACL et renvoie ses réponses.

    Le nom de la méthode appelée se déduit du message : un CFP sur la flexibilité appelle
    `on_flexibilite_cfp(message)`. Un agent ignore un message qu'il ne comprend pas.
    """

    def __init__(self, model: NeighborhoodEngine, agent_id: str, label: str) -> None:
        super().__init__(model)
        self.id = agent_id
        self.label = label
        self.signer: Signer | None = None  # ma clé, remise à l'inscription si la confiance est active (P6)

    def send(self, message: ACLMessage) -> None:
        """Signe avec MA clé puis expédie : un message au nom d'un autre sera rejeté par le bus (P6)."""
        bus = self.model.bus
        for copy in bus.unfold(message):
            if self.signer:
                copy.signature = self.signer.sign(copy)
            bus.send(copy)

    def send_all(self, messages: Iterable[ACLMessage]) -> None:
        for message in messages:
            self.send(message)

    def receive(self, message: ACLMessage) -> None:
        """Point d'entrée du bus : je réagis au message, puis j'expédie mes réponses."""
        self.send_all(self.handle(message))

    def handle(self, message: ACLMessage) -> list[ACLMessage]:
        """Aiguille un message vers la bonne méthode et renvoie les réponses à expédier."""
        name = f"on_{message.ontology}_{message.performative}".lower().replace("-", "_")
        reaction = getattr(self, name, None)
        return (reaction(message) or []) if reaction else []

    def message(
        self, performative: Performative, receiver: str, ontology: Ontology, content: dict, topic: str = ""
    ) -> ACLMessage:
        """Crée un message à mon nom, dans une conversation propre au pas courant."""
        conversation = f"{topic or ontology}-{self.model.t}"
        return ACLMessage(performative, self.id, receiver, content, ontology, conversation)


class EnergyAgent(Elector, SunAgent):
    """Agent qui possède des flux d'énergie : maison, service ou batterie communautaire."""

    rank = -1  # rang à l'élection d'un remplaçant ; -1 : électeur, mais pas candidat

    def __init__(self, model: NeighborhoodEngine, agent_id: str, label: str, battery: Battery | None) -> None:
        super().__init__(model, agent_id, label)
        self.battery = battery
        self.decision = StorageDecision()
        self.position = Position()
        self.flows = Flows()
        self.ledger = Ledger()
        self.pv_kwh = 0.0
        self.load_kwh = 0.0
        self.deliverable_kwh = 0.0  # ce que l'agent peut VRAIMENT livrer à ce pas
        self.commitments: dict[int, Trade] = {}  # engagements reçus des vendeurs (COMMIT)
        self.proposals: list[ACLMessage] = []  # offres reçues en négociation bilatérale (M3)
        self.on_sale_kwh = 0.0  # stock encore disponible pendant une négociation bilatérale
        self.ask_price = 0.0  # prix minimal pendant cette négociation
        self.command: StorageDecision | None = None  # consigne reçue de l'IA centralisée (C3R)
        self.island: IslandState | None = None  # rempli seulement pendant un blackout
        self.start_watching()

    def receive(self, message: ACLMessage) -> None:
        self.hear(message.sender)
        super().receive(message)

    def begin_step(self) -> None:
        """Oublie les négociations du pas précédent."""
        self.commitments.clear()
        self.proposals.clear()

    # --- Ce que l'agent propose à ses voisins -------------------------------------------------

    def compute_position(self, ctx: StepContext) -> None:
        """Traduit la décision de batterie en surplus, besoins et souhaits (kWh)."""
        net = self.pv_kwh - self.load_kwh
        surplus, deficit = max(0.0, net), max(0.0, -net)
        position = Position()
        action, battery = self.decision.action, self.battery
        if battery and action is Action.CHARGE:
            wish = min(battery.max_charge(ctx.dt_h), self.decision.limit_kwh)
            stored = min(surplus, wish)  # mon propre soleil d'abord
            position.surplus = surplus - stored
            position.storage_wish = wish - stored
            position.deficit = deficit
        elif battery and action in (Action.DISCHARGE, Action.SELL):
            power = min(battery.max_discharge(ctx.dt_h, self.soc_floor), self.decision.limit_kwh)
            own_use = min(deficit, power)
            position.deficit = deficit - own_use
            position.surplus = surplus
            position.battery_offer = power - own_use if action is Action.SELL else 0.0
        else:
            position.surplus, position.deficit = surplus, deficit
        self.position = position
        self.deliverable_kwh = position.surplus + position.battery_offer

    @property
    def soc_floor(self) -> float:
        """Niveau sous lequel l'agent refuse de vider sa batterie."""
        return self.battery.min_soc if self.battery else 0.0

    # --- Exécution physique -------------------------------------------------------------------

    def settle(self, ctx: StepContext, bought: float, sold: float, export_allowance: float) -> Flows:
        """Exécute le pas : équilibre production, échanges, batterie et réseau.

        Couche RÉACTIVE [Cours SMA — agent hybride] : des règles simples, sans réflexion, qui
        garantissent que la charge est servie et qu'on ne jette pas d'énergie si on peut la stocker.
        """
        flows = Flows(pv=self.pv_kwh, load=self.load_kwh, bought=bought, sold=sold)
        balance = flows.pv + bought - flows.load - sold
        battery, decision = self.battery, self.decision
        charging = battery is not None and decision.action is Action.CHARGE
        room = min(battery.max_charge(ctx.dt_h), decision.limit_kwh) if charging else 0.0

        if balance >= 0:
            flows.charge = min(balance, room)
            balance -= flows.charge
            flows.grid_export = min(balance, export_allowance)
            balance -= flows.grid_export
            if battery and not charging:  # réflexe anti-gaspillage : stocker plutôt que perdre
                flows.charge = min(balance, battery.max_charge(ctx.dt_h))
                balance -= flows.charge
            flows.curtailed = balance
        else:
            need = -balance
            if battery and decision.action in (Action.DISCHARGE, Action.SELL):
                power = battery.max_discharge(ctx.dt_h, self.soc_floor)
                flows.discharge = min(need, power, decision.limit_kwh)
            flows.grid_import = need - flows.discharge
        if charging and decision.from_grid:  # recharge volontaire sur le réseau (règle B1 naïve)
            extra = room - flows.charge
            flows.charge += extra
            flows.grid_import += extra

        if battery:
            if flows.charge > EPSILON:
                battery.charge(flows.charge)
            if flows.discharge > EPSILON:
                battery.discharge(flows.discharge)
        self.flows = flows
        self.ledger.grid_cost += flows.grid_import * ctx.retail
        self.ledger.export_income += flows.grid_export * ctx.buyback
        return flows

    def delivery_ratio(self, promised_kwh: float) -> float:
        """Part réellement livrable de ce que l'agent a promis (1 pour un agent honnête)."""
        return 1.0 if promised_kwh <= self.deliverable_kwh + EPSILON else self.deliverable_kwh / promised_kwh

    # --- Marché : réactions communes à tous les vendeurs et acheteurs ----------------------------

    def make_orders(self, ctx: StepContext) -> list[Order]:
        """Ordres de l'agent pour le pas ; chaque type d'agent a sa stratégie de prix."""
        return []

    def on_marche_accept_proposal(self, message: ACLMessage) -> list[ACLMessage]:
        """Mon offre est retenue : je m'ENGAGE auprès de chaque acheteur [Cours SMA — COMMIT]."""
        if (
            "parts" in message.content
        ):  # ordres regroupés par rue : mon engagement ne dit pas la quantité (A13)
            mine = [t for t in self.model.open_trades.values() if t.seller == self.id and t.kind == "p2p"]
            return [
                self.message(Performative.COMMIT, t.buyer, Ontology.MARKET, {"trade": t.id}) for t in mine
            ]
        if "trades" in message.content:  # M2 : le carnet a déjà apparié les échanges
            return self._commit_all(message, Ontology.MARKET)
        # M3 : l'acheteur m'a choisi ; je réserve l'énergie si elle est encore là.
        kwh = min(self.on_sale_kwh, message.content["kwh"])
        if kwh <= EPSILON:
            return [message.reply(Performative.FAILURE, {"reason": "stock épuisé"})]
        self.on_sale_kwh -= kwh
        trade = Trade(self.id, message.sender, kwh, message.content["price"])
        self.model.open_trades[trade.id] = trade
        return [message.reply(Performative.COMMIT, {"trade": trade.id, "kwh": kwh})]

    def on_solidarite_accept_proposal(self, message: ACLMessage) -> list[ACLMessage]:
        """Mon don (ou ma vente à prix social) est attribué : je m'engage auprès du foyer aidé (P4)."""
        return self._commit_all(message, Ontology.SOLIDARITY)

    def _commit_all(self, message: ACLMessage, ontology: Ontology) -> list[ACLMessage]:
        return [
            self.message(Performative.COMMIT, buyer, ontology, {"trade": number, "kwh": kwh})
            for number, buyer, kwh in message.content["trades"]
        ]

    def on_marche_cfp(self, message: ACLMessage) -> list[ACLMessage]:
        """M3 (Contract Net) : un voisin manque d'énergie ; je propose un prix, ou je refuse."""
        highest = message.content["max_price"]
        if self.on_sale_kwh <= EPSILON or self.ask_price > highest:
            return [message.reply(Performative.REFUSE)]
        price = self.ask_price + 0.4 * (highest - self.ask_price)  # je demande 40 % du gain possible
        kwh = min(self.on_sale_kwh, message.content["kwh"])
        return [message.reply(Performative.PROPOSE, {"kwh": kwh, "price": round(price, 4)})]

    def on_marche_request(self, message: ACLMessage) -> None:
        """L'IA centralisée m'envoie sa consigne de batterie : j'obéis (C3R)."""
        if "action" in message.content:
            data = message.content
            limit = float("inf") if data["kwh"] is None else data["kwh"]
            self.command = StorageDecision(Action(data["action"]), limit, data["reseau"], "consigne centrale")

    def on_marche_propose(self, message: ACLMessage) -> None:
        self.proposals.append(message)

    def on_marche_cancel(self, message: ACLMessage) -> None:
        """Un vendeur se rétracte après coup : le compteur le comptera comme une non-livraison (P6)."""
        trade = self.model.open_trades.get(message.content["trade"])
        if trade:
            self.model.cancelled_trades.append(trade)

    def on_marche_commit(self, message: ACLMessage) -> None:
        """Un vendeur s'engage : j'enregistre sa promesse, le compteur la vérifiera."""
        trade = self.model.open_trades.get(message.content["trade"])
        if trade:
            trade.committed = True
            self.commitments[trade.id] = trade

    on_solidarite_commit = on_marche_commit

    # --- Entraide pendant un blackout (P8) : logique dans communication/protocols/islanding.py ----

    def on_ilotage_request(self, message: ACLMessage) -> list[ACLMessage]:
        """Un voisin manque d'énergie en mode îlot : j'accorde ce que je peux selon sa priorité."""
        return [answer_request(self, message)]

    def on_ilotage_agree(self, message: ACLMessage) -> list[ACLMessage]:
        return accept_help(self, message)

    def on_ilotage_cancel(self, message: ACLMessage) -> None:
        take_back(self.island, message.content["kwh"])


@dataclass
class Beliefs:
    """Croyances d'une maison (le B de BDI) : ce qu'elle pense savoir du monde."""

    load_forecast_kw: list[float] = field(default_factory=list)
    pv_forecast_kw: list[float] = field(default_factory=list)
    street_net_kw: list[float] = field(
        default_factory=list
    )  # bilan prévu du quartier, publié par le transformateur
    last_price: float | None = None


# Import en fin de module : le protocole d'îlotage a lui-même besoin des classes définies ci-dessus.
from sunshare.communication.protocols.islanding import (  # noqa: E402
    IslandState,
    accept_help,
    answer_request,
    take_back,
)
