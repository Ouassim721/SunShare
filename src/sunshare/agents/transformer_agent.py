"""TransformerAgent : gardien de la capacité du quartier (F7).

Résout P3 — effet rebond. [Cours SMA — agent COGNITIF] Il a des croyances (prévision de charge), un
but (rester sous la capacité) et il agit avant le problème : il lance un appel à flexibilité
[Cours SMA — négociation un-à-plusieurs, ici sous la forme d'un Contract Net] et attribue des créneaux.

Il ne voit que des puissances AGRÉGÉES et les créneaux flexibles annoncés : jamais la courbe intime
d'un foyer (P5).
"""

from __future__ import annotations

import numpy as np

from sunshare.agents.base import EnergyAgent, StepContext
from sunshare.agents.service import ServiceAgent
from sunshare.communication.acl import BROADCAST, ACLMessage, Ontology, Performative
from sunshare.coordination.charging_slots import allocate_slot, smooth_slot
from sunshare.coordination.election import TRANSFORMER
from sunshare.core.config import TransformerCfg


class TransformerAgent(ServiceAgent):
    """Prévoit la charge, lance les CFP, choisit les meilleures offres, attribue les créneaux."""

    def __init__(self, model, cfg: TransformerCfg, house: EnergyAgent | None = None, term: int = 0) -> None:
        super().__init__(model, TRANSFORMER, "Transformateur", house, term)
        self.cfg = cfg
        self.expected_base_kw = np.zeros(model.total_steps)  # hors appareils flexibles
        self.plans: dict[str, tuple[float, list[int]]] = {}  # tâche -> (kW, pas prévus)
        self.offers: list[ACLMessage] = []
        self.last_cfp_step = -99
        self.cfp_count = 0

    def open(self, model) -> None:
        """Nouvel hôte : il refait la prévision du jour à partir du compteur du transformateur, puis la publie.

        Le compteur est un appareil : il reste lisible par tous quand le programme tombe [HYP].
        """
        plans = dict(self.plans)  # déjà redits par les maisons
        self.start_day(model.clock.day(model.t))
        self.plans = plans
        self.send(self.publish_forecast())

    # --- Croyances ----------------------------------------------------------------------------

    def start_day(self, day: int) -> None:
        """Prévoit la journée : charge mesurée hier à la même heure, moins le soleil prévu aujourd'hui."""
        steps = self.model.clock.steps_per_day
        start = day * steps
        self.expected_base_kw[start : start + steps] = self.model.aggregate_forecast(start, steps)
        self.plans = {k: v for k, v in self.plans.items() if v[1] and v[1][-1] >= start}

    def publish_forecast(self) -> ACLMessage:
        """Publie le bilan prévu du quartier : une donnée collective, sans information sur un foyer."""
        now = self.model.t
        net = self.forecast()[now : now + self.model.clock.steps_per_day]
        content = {"net_kw": [round(float(x), 2) for x in net]}
        return self.message(Performative.INFORM, BROADCAST, Ontology.FLEXIBILITY, content, "prevision")

    def forecast(self) -> np.ndarray:
        """Charge nette prévue (kW) = base prévue + appareils flexibles annoncés."""
        total = self.expected_base_kw.copy()
        for power, plan in self.plans.values():
            total[[s for s in plan if s < len(total)]] += power
        return total

    def on_flexibilite_inform(self, message: ACLMessage) -> None:
        """Une maison annonce quand elle compte lancer un appareil."""
        data = message.content
        self.plans[data["task"]] = (data["power_kw"], list(data["plan"]))

    # --- Contract Net : appel, offres, attribution ------------------------------------------------

    def anticipate(self, ctx: StepContext) -> ACLMessage | None:
        """Surcharge prévue dans les prochaines heures ? Si oui, prépare un appel à flexibilité."""
        self.offers = []
        if ctx.step - self.last_cfp_step <= self.cfg.cfp_cooldown_steps:
            return None
        limit = self.cfg.alert_ratio * self.cfg.capacity_kw
        end = min(ctx.step + int(self.cfg.lookahead_h / ctx.dt_h), self.model.total_steps)
        window = self.forecast()[ctx.step : end]
        congested = np.flatnonzero(window > limit)
        if len(congested) == 0:
            return None
        first = int(congested[0])
        last = first
        while last + 1 < len(window) and window[last + 1] > limit:  # plage congestionnée d'un seul tenant
            last += 1
        self.excess_kw = float(window[first : last + 1].max() - limit)
        self.window = (ctx.step + first, ctx.step + last + 1)
        self.last_cfp_step = ctx.step
        self.cfp_count += 1
        content = {"start": self.window[0], "end": self.window[1], "kw": round(self.excess_kw, 1)}
        return self.message(Performative.CFP, BROADCAST, Ontology.FLEXIBILITY, content, "appel")

    def on_flexibilite_propose(self, message: ACLMessage) -> None:
        self.offers.append(message)

    def choose_offers(self) -> list[ACLMessage]:
        """Accepte les offres les moins chères jusqu'à couvrir l'excès, rejette les autres."""
        answers, covered = [], 0.0
        for offer in sorted(self.offers, key=lambda m: m.content["price"]):
            if covered < self.excess_kw:
                covered += offer.content["kw"]
                answers.append(offer.reply(Performative.ACCEPT_PROPOSAL, offer.content))
            else:
                answers.append(offer.reply(Performative.REJECT_PROPOSAL))
        return answers

    def on_flexibilite_request(self, message: ACLMessage) -> list[ACLMessage]:
        """Attribue un créneau au pas le moins chargé (remplissage de vallée), ou refuse."""
        data = message.content
        if "slots" in data:
            return [self._smooth(message)]
        previous = self.plans.pop(data["task"], None)
        limit = self.cfg.alert_ratio * self.cfg.capacity_kw
        plan = allocate_slot(
            self.forecast(), data["power_kw"], data["steps"], data["earliest"], data["deadline"],
            data["interruptible"], limit,
        )  # fmt: skip
        if plan is None:
            if previous:
                self.plans[data["task"]] = previous
            return [message.reply(Performative.REFUSE, {"task": data["task"]})]
        self.plans[data["task"]] = (data["power_kw"], plan)
        return [message.reply(Performative.AGREE, {"task": data["task"], "plan": plan})]

    def _smooth(self, message: ACLMessage) -> ACLMessage:
        """Lissage : le foyer propose des heures qui se valent, on lui donne la moins chargée.

        L'appel à flexibilité ne part qu'au-dessus du seuil d'alerte : un pic à 46 kW sur 63 passait inaperçu.
        """
        data = message.content
        self.plans.pop(data["task"], None)
        chosen = smooth_slot(self.forecast(), data["steps"], data["slots"], data["interruptible"])
        if chosen is None:
            return message.reply(Performative.REFUSE, {"task": data["task"]})
        plan = sorted(data["kept"] + chosen)
        self.plans[data["task"]] = (data["power_kw"], plan)
        return message.reply(Performative.AGREE, {"task": data["task"], "plan": plan, "smoothing": True})
