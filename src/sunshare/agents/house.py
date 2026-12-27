"""HouseAgent : la maison-agent, cœur du système (F4).

Résout P1 (elle vend son surplus au lieu de le perdre), P2 (elle stocke et décale ses usages) et
participe à P3 (elle répond aux appels du transformateur).

[Cours SMA — agent HYBRIDE = réactif + cognitif]
- couche réactive : `settle()` (base.py) équilibre l'énergie sans réfléchir et protège le confort ;
- couche cognitive, de type BDI (forme classique, non nommée en cours) :
    * croyances  : prévisions de production, de consommation et de prix (`Beliefs`) ;
    * désirs     : facture minimale, confort, solidarité (préférences de l'habitant) ;
    * intentions : plan des appareils et décision de batterie pour les heures à venir.

Objet ou agent ? Le panneau solaire est un OBJET : il produit sans décider. La maison est un AGENT :
elle choisit quoi faire de cette énergie, même si personne ne lui demande rien (proactivité).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from sunshare.agents.base import Beliefs, EnergyAgent, StepContext, StorageDecision
from sunshare.communication.acl import ACLMessage, Performative
from sunshare.coordination.demand_response import announce_plan, plan_tasks
from sunshare.coordination.election import TRANSFORMER
from sunshare.coordination.reserve import hold_back
from sunshare.core.neighborhood import BuildingSpec
from sunshare.energy.appliances import FlexibleTask, daily_tasks
from sunshare.energy.battery import Battery
from sunshare.market.orders import EPSILON, Order

if TYPE_CHECKING:
    from sunshare.core.engine import NeighborhoodEngine


class HouseAgent(EnergyAgent):
    """Prosommateur : consomme, produit, stocke, vend, achète, décale et donne."""

    def __init__(self, model: NeighborhoodEngine, spec: BuildingSpec, index: int) -> None:
        cfg = model.settings.battery
        battery = Battery.create(cfg, spec.battery_kwh) if spec.battery_kwh > 0 else None
        super().__init__(model, spec.id, spec.label, battery)
        self.spec = spec
        self.index = index  # colonne de cette maison dans les séries du moteur
        self.rank = index
        self.beliefs = Beliefs()
        self.tasks: list[FlexibleTask] = []
        self.completed: list[FlexibleTask] = []
        self.comfort_failures = 0
        self._habit_dh: float | None = None  # coût d'une journée ordinaire au tarif du réseau
        self.base_kwh = 0.0
        self.flex_kwh = 0.0
        self.moved_tasks: dict[str, float] = {}  # tâche -> prix de flexibilité accepté (DH/kWh)

    # ------------------------------------------------------------------ 1. Perception et intentions

    def start_day(self, day: int) -> None:
        """Nouvelle journée : l'habitant a besoin de certains appareils, l'agent fait son plan."""
        self.tasks = [t for t in self.tasks if not t.finished]
        self.tasks += daily_tasks(self.model.settings, self.spec, day)
        self.plan_day()

    def plan_day(self) -> None:
        """Forme les intentions : à quelle heure lancer chaque appareil flexible ?"""
        plan_tasks(self, self.model.settings.flexibility.strategy)

    def perceive(self, ctx: StepContext) -> None:
        """Lit ses capteurs : soleil, consommation, appareils en marche."""
        self.pv_kwh = float(self.model.pv_kw[self.index, ctx.step]) * ctx.dt_h
        self.base_kwh = float(self.model.base_kw[self.index, ctx.step]) * ctx.dt_h
        # Pendant un blackout, les appareils flexibles attendent le retour du courant (P8).
        running = self.running_tasks(ctx.step) if ctx.grid_available else []
        self.flex_kwh = sum(t.power_kw for t in running) * ctx.dt_h
        self.load_kwh = self.base_kwh + self.flex_kwh

    def running_tasks(self, step: int) -> list[FlexibleTask]:
        """Appareils flexibles qui doivent tourner à ce pas."""
        return [t for t in self.tasks if not t.finished and step in t.plan]

    def decide_storage(self, ctx: StepContext) -> None:
        """Choisit l'action de batterie grâce à la politique active (B0 à B3)."""
        if self.battery is None:
            self.decision = StorageDecision()
        else:
            self.decision = hold_back(self, ctx, self.model.storage_policy.decide(self, ctx))

    def finish_step(self, ctx: StepContext) -> None:
        """Après exécution : avance les appareils, contrôle le confort, explique la décision."""
        for task in self.running_tasks(ctx.step) if ctx.grid_available else []:
            task.done_steps += 1
            if task.finished:
                self.completed.append(task)
        for task in self.tasks:
            if not task.finished and ctx.step + 1 == task.deadline:
                self.comfort_failures += 1  # eau froide, voiture non chargée...
                task.done_steps = task.steps_needed  # abandon : l'usage n'a plus de sens
        self.tasks = [t for t in self.tasks if not t.finished]

    def effort_pct(self) -> float:
        """Part de MA tranche de revenu dépensée en électricité : habitude d'hier, corrigée par la journée (P4).

        Calculée chez moi : le guichet reçoit ce pourcentage arrondi, jamais mon revenu ni ma facture.
        """
        model = self.model
        if self._habit_dh is None:
            steps = model.clock.steps_per_day
            yesterday = model.history_kw[self.index, -(steps + model.total_steps) :][:steps]
            self._habit_dh = float(yesterday @ model.retail_by_step[:steps]) * model.clock.dt_h
        days = 1 + model.t / model.clock.steps_per_day
        return 100 * max(0.0, self._habit_dh + self.ledger.bill) / days / (self.spec.income_dh / 30)

    # ------------------------------------------------------------------ 2. Marché (P1)

    def selling_price(self, ctx: StepContext) -> float:
        """Prix minimal pour le surplus solaire : un peu mieux que le rachat réglementé."""
        return ctx.buyback * (1 + self.model.settings.market.seller_margin * self.spec.patience)

    def battery_selling_price(self, ctx: StepContext) -> float:
        """Prix minimal pour vendre l'énergie stockée : usure + valeur de l'énergie perdue en pertes (P7)."""
        cfg = self.model.settings.battery
        return cfg.wear_cost + self.selling_price(ctx) / cfg.round_trip_efficiency

    def storage_value(self) -> float:
        """Prix maximal pour acheter de l'énergie à stocker : ce qu'elle évitera ce soir, moins l'usure."""
        cfg = self.model.settings.battery
        evening = self.model.grid.retail_price(self.model.settings.tariff.peak_hours[0])
        return 0.7 * (cfg.round_trip_efficiency * evening - cfg.wear_cost)  # 0,7 : marge de prudence

    def make_orders(self, ctx: StepContext) -> list[Order]:
        """Traduit la position de l'agent en ordres pour le carnet (quantité, prix limite)."""
        position, discount = self.position, self.model.settings.market.bid_discount
        need_price = ctx.retail * (1 - discount * self.spec.patience) + ctx.congestion_fee
        orders = [
            Order(self.id, "vente", position.surplus + position.phantom, self.selling_price(ctx), "surplus"),
            Order(self.id, "vente", position.battery_offer, self.battery_selling_price(ctx), "batterie"),
            Order(self.id, "achat", position.deficit, need_price, "charge"),
            Order(self.id, "achat", position.storage_wish, min(self.storage_value(), need_price), "stockage"),
        ]
        return [o for o in orders if o.kwh > EPSILON]

    # ------------------------------------------------------------------ 3. Flexibilité (P3)

    def on_flexibilite_inform(self, message: ACLMessage) -> None:
        """Le transformateur publie le bilan prévu du quartier (donnée agrégée, non intime)."""
        if "net_kw" in message.content:
            self.beliefs.street_net_kw = message.content["net_kw"]

    def on_flexibilite_request(self, message: ACLMessage) -> None:
        """L'IA centralisée impose des créneaux à mes appareils (C3R)."""
        for task in self.tasks:
            if task.id in message.content.get("plans", {}):
                task.plan = list(message.content["plans"][task.id])
                task.reason = "décidé par l'agrégateur"

    def accepts_control(self, task: FlexibleTask) -> bool:
        """Préférence de l'habitant : l'agent a-t-il le droit de déplacer cet appareil ?"""
        return task.interruptible or task.done_steps == 0

    def on_flexibilite_cfp(self, message: ACLMessage) -> list[ACLMessage]:
        """Le transformateur craint une surcharge : que puis-je décaler, et à quel prix ?"""
        start, end = message.content["start"], message.content["end"]
        cfg, now = self.model.settings.flexibility, self.model.t
        movable = []
        for task in self.tasks:
            inside = [s for s in task.plan if start <= s < end and s >= now]
            first = max(now, task.earliest)
            outside = max(0, task.deadline - first) - max(0, min(end, task.deadline) - max(start, first))
            if inside and outside >= task.remaining and self.accepts_control(task):
                movable.append((task, len(inside)))
        if not movable:
            return [message.reply(Performative.REFUSE)]
        power = sum(task.power_kw * n for task, n in movable) / (end - start)
        delay_h = (end - start) * self.model.ctx.dt_h
        price = self.spec.patience * (cfg.inconvenience_dh_per_kwh + cfg.delay_cost_dh_per_kwh_h * delay_h)
        offer = {"kw": round(power, 3), "price": round(price, 4), "tasks": [task.id for task, _ in movable]}
        return [message.reply(Performative.PROPOSE, offer)]

    def on_flexibilite_accept_proposal(self, message: ACLMessage) -> list[ACLMessage]:
        """Mon offre est retenue : je demande un nouveau créneau pour chaque appareil promis."""
        requests = []
        for task in self.tasks:
            if task.id in message.content["tasks"]:
                self.moved_tasks[task.id] = message.content["price"]
                requests.append(
                    message.reply(
                        Performative.REQUEST,
                        {
                            "task": task.id,
                            "power_kw": task.power_kw,
                            "steps": task.remaining,
                            "earliest": max(self.model.t, task.earliest),
                            "deadline": task.deadline,
                            "interruptible": task.interruptible,
                        },
                    )
                )
        return requests

    def on_flexibilite_agree(self, message: ACLMessage) -> None:
        """Créneau accordé : j'adopte le nouveau plan et je suis dédommagé."""
        for task in self.tasks:
            if task.id == message.content["task"] and message.content.get("smoothing"):
                task.plan = list(message.content["plan"])  # même prix pour moi : aucun dédommagement
                task.reason = "heure la moins chargée, au même prix"
            elif task.id == message.content["task"]:
                moved = len(set(task.plan) - set(message.content["plan"]))
                task.plan = list(message.content["plan"])
                task.reason = "créneau négocié avec le transformateur"
                energy = moved * task.power_kw * self.model.ctx.dt_h
                payment = energy * self.moved_tasks.pop(task.id, 0.0)
                self.ledger.flexibility_income += payment
                self.model.flexibility_paid_dh += payment
                self.model.flexibility_kwh += energy

    def learn(self, role: str, host: str, term: int) -> None:
        """Un nouvel agent transformateur ignore tout des plans : je lui redis les miens."""
        changed = host != self.host_of(role)
        super().learn(role, host, term)
        if changed and role == TRANSFORMER and self.host_of(role) == host:
            for task in self.tasks:
                if task.plan and not task.finished:
                    announce_plan(self, task)

    # ------------------------------------------------------------------ 4. Explicabilité

    def explain(self, ctx: StepContext) -> str:
        """Phrase en clair décrivant la décision du pas (affichée au clic sur la maison)."""
        parts = []
        sales = [t for t in self.model.trades if t.seller == self.id and t.delivered_kwh > 0.005]
        buys = [t for t in self.model.trades if t.buyer == self.id and t.delivered_kwh > 0.005]
        if sales:
            best = max(sales, key=lambda t: t.kwh)
            others = len(sales) - 1
            names = self.model.label_of(best.buyer) + (
                f" et {others} autre{'s' if others > 1 else ''}" if others else ""
            )
            total = sum(t.delivered_kwh for t in sales)
            verb = "Je donne" if best.kind == "don" else "Je vends"
            price = "" if best.kind == "don" else f" à {best.price:.2f} DH/kWh"
            why = (
                "ma batterie complète mon soleil"
                if self.flows.discharge > EPSILON
                else "je produis plus que je ne consomme"
            )
            parts.append(f"{verb} {total:.2f} kWh à {names}{price} car {why}")
        if buys:
            best = max(buys, key=lambda t: t.kwh)
            total = sum(t.delivered_kwh for t in buys)
            if best.price == 0:
                parts.append(
                    f"je reçois {total:.2f} kWh de soleil solidaire de {self.model.label_of(best.seller)}"
                )
            else:
                parts.append(
                    f"j'achète {total:.2f} kWh à {self.model.label_of(best.seller)} à {best.price:.2f} DH/kWh "
                    f"au lieu de {ctx.retail:.2f} au réseau"
                )
        if self.battery and self.flows.charge > 0.005:
            parts.append(f"je charge ma batterie ({self.battery.soc:.0%})")
        elif self.battery and self.flows.discharge > 0.005 and not sales:
            parts.append(f"j'utilise ma batterie ({self.battery.soc:.0%}) pour éviter le réseau")
        if self.flows.curtailed > 0.005:
            parts.append(f"je perds {self.flows.curtailed:.2f} kWh de soleil faute de preneur")
        if self.flows.grid_import > 0.005 and not buys:
            parts.append(f"j'achète {self.flows.grid_import:.2f} kWh au réseau à {ctx.retail:.2f} DH/kWh")
        if self.flows.unserved > 0.005:
            parts.append(f"il me manque {self.flows.unserved:.2f} kWh, je garde l'essentiel")
        moved = next((t for t in self.tasks if t.plan and t.reason != "habitude"), None)
        if moved:
            parts.append(
                f"prochain appareil : {moved.label} à {self.model.clock.label(moved.plan[0])} ({moved.reason})"
            )
        if not parts:
            return "Je suis à l'équilibre : ma production couvre ma consommation."
        text = re.sub(r"(?<=\d)\.(?=\d)", ",", " ; ".join(parts))  # virgule décimale
        return text[0].upper() + text[1:] + "."
