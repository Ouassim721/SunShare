"""Pilotage de la demande : choisir l'heure des appareils flexibles (F7).

Résout P2 — pointe du soir : on déplace les usages vers le soleil de midi ou vers la nuit.
Crée P3 — effet rebond, quand tout le monde suit naïvement le même signal de prix (stratégie « tarif »).

Quatre stratégies :
- habitude  : chacun fait comme d'habitude (C0 à C2) ;
- tarif     : chacun choisit seul l'heure la moins chère du tarif public (C4) -> tous à 22 h pile ;
- isole     : chacun vise son propre soleil puis l'heure la moins chère, sans parler à personne (C2I) ;
- coordonne : on vise les heures où le QUARTIER a du soleil en trop, puis le transformateur
              négocie les créneaux restants (C5, C6).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from sunshare.communication.acl import Ontology, Performative

if TYPE_CHECKING:
    from sunshare.agents.house import HouseAgent


def plan_tasks(house: HouseAgent, strategy: str) -> None:
    """Planifie tous les appareils non commencés de la maison selon la stratégie."""
    now = house.model.t
    for task in house.tasks:
        if task.done_steps > 0 and not task.interruptible:
            continue  # une lessive commencée va jusqu'au bout
        if strategy == "tarif":
            task.plan = task.cheapest_plan(house.model.retail_by_step, now)
            task.reason = "tarif réduit"
        elif strategy == "isole":  # aucun bilan du quartier n'a été reçu : seul mon toit compte
            task.plan = task.cheapest_plan(expected_cost(house, task.power_kw), now)
            task.reason = "heure la moins chère pour moi"
        elif strategy == "coordonne":
            task.plan = task.cheapest_plan(expected_cost(house, task.power_kw), now)
            task.reason = "heure la moins chère pour le quartier"
            announce_plan(house, task)
        elif strategy == "habitude":
            task.plan = task.habit_plan(now)
            task.reason = "habitude"


def expected_cost(house: HouseAgent, power_kw: float) -> np.ndarray:
    """Coût attendu (DH/kWh) d'un appareil à chaque pas, selon les croyances de la maison.

    - mon propre surplus couvre l'appareil : l'énergie ne coûte que le rachat perdu ;
    - sinon, le quartier a du surplus : prix local bas ;
    - sinon : tarif du réseau.
    Un petit bonus attire vers les heures les plus ensoleillées, pour répartir les appareils.
    """
    model = house.model
    now, cost = model.t, model.retail_by_step.copy()
    buyback = model.settings.tariff.buyback_off_peak
    horizon = min(len(cost) - now, model.clock.steps_per_day)
    load, pv = model.forecaster.house(house.index, now, horizon)
    own_surplus = np.clip(pv - load, 0, None)
    street = np.asarray(house.beliefs.street_net_kw[:horizon] or np.zeros(horizon))
    street = np.pad(street, (0, horizon - len(street)))
    street_surplus = np.clip(-street, 0, None)  # net < 0 : le quartier produit plus qu'il ne consomme
    own_share = np.clip(own_surplus / power_kw, 0, 1)
    street_share = np.clip(street_surplus / power_kw, 0, 1) * (1 - own_share)
    future = cost[now : now + horizon]
    local = buyback + 0.15  # ordre de grandeur du prix local quand le soleil abonde
    blended = own_share * buyback + street_share * local + (1 - own_share - street_share) * future
    sunniest = max(street_surplus.max(), 1e-9)
    cost[now : now + horizon] = blended - 0.08 * street_surplus / sunniest
    return cost


def announce_plan(house: HouseAgent, task) -> None:
    """Informe le transformateur du créneau prévu : seule la puissance flexible est révélée."""
    content = {"task": task.id, "power_kw": task.power_kw, "plan": task.plan}
    house.send(house.message(Performative.INFORM, "transformateur", Ontology.FLEXIBILITY, content, "plans"))
