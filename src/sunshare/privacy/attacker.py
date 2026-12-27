"""Un curieux lit tout ce qui sort des maisons : que devine-t-il ? (P5 ; A13)

« 0 octet de donnée brute » ne veut pas dire « rien à deviner » : un foyer sans panneaux demande au marché
exactement ce qu'il consomme. On mesure donc la fuite au lieu de la déclarer.

L'attaquant est fort : il connaît le quartier (toits visibles, météo, heure) et il s'est entraîné sur d'autres
maisons dont il a la vraie courbe. On le compare au même attaquant qui n'écoute rien : la différence est la fuite.
[Cours Science des données — validation croisée par groupe : aucune maison n'est à la fois apprise et testée]
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.core.engine import NeighborhoodEngine

SIGNALS = ("achat_charge", "achat_stockage", "vente_surplus", "vente_batterie", "aide_demandee", "aide_offerte",
           "telemesure")  # fmt: skip
STREET = ("vente_surplus", "vente_batterie", "achat_charge", "achat_stockage")  # ordre des sommes d'une rue
LIGHTGBM = {"num_leaves": 31, "learning_rate": 0.08, "min_data_in_leaf": 40, "verbosity": -1, "seed": 0,
            "num_threads": 4, "deterministic": True, "force_row_wise": True}  # fmt: skip
TREES, FOLDS = 150, 5


class Eavesdropper:
    """Écoute le bus sans rien changer : une table (pas, maison, signal)."""

    def __init__(self, model: NeighborhoodEngine) -> None:
        self.model = model
        self.rank = {h.id: i for i, h in enumerate(model.buildings)}
        self.seen = np.zeros((model.total_steps, len(self.rank), len(SIGNALS)))
        self.plans: dict[int, dict[str, tuple[float, frozenset[int]]]] = defaultdict(dict)
        self.streets = np.zeros((model.total_steps, len(self.rank), len(STREET)))
        self.appliances = np.zeros((model.total_steps, len(self.rank)))
        self._powers: dict[str, float] = {}
        send = model.bus.send

        def listen(message: ACLMessage) -> None:
            self.note(message)
            send(message)

        model.bus.send = listen

    def run(self) -> Eavesdropper:
        """Joue la journée ; après chaque pas, retient les appareils annoncés pour ce pas."""
        model = self.model
        while model.t < model.total_steps:
            t = model.t
            model.step()
            for house, plans in self.plans.items():
                self.appliances[t, house] = sum(
                    p * model.clock.dt_h for p, steps in plans.values() if t in steps
                )
            self._sum_streets(t)
        return self

    def note(self, message: ACLMessage) -> None:
        """Range ce que dit un message sur la maison qui l'envoie (ou sur celle à qui l'on confirme un créneau)."""
        content, t = message.content, self.model.t
        house = self.rank.get(message.sender)
        if "power_kw" in content:
            self._powers[content["task"]] = content["power_kw"]
        if "plan" in content and content.get("task") in self._powers:
            owner = self.rank.get(message.receiver) if house is None else house
            if owner is not None:
                self.plans[owner][content["task"]] = (
                    self._powers[content["task"]],
                    frozenset(content["plan"]),
                )
        if house is None:
            return
        if message.ontology is Ontology.RAW_DATA:  # courbe ou télémesure : la charge est donnée telle quelle
            self._add(t, house, "telemesure", self.model.buildings[house].load_kwh)
        elif (
            message.ontology is Ontology.MARKET
            and message.performative is Performative.PROPOSE
            and "side" in content
        ):
            self._add(t, house, f"{content['side']}_{content['purpose']}", content["kwh"])
        elif message.ontology is Ontology.SOLIDARITY and message.performative is Performative.REQUEST:
            self._add(t, house, "aide_demandee", content.get("kwh", 0.0))
        elif message.ontology is Ontology.SOLIDARITY and message.performative is Performative.PROPOSE:
            self._add(t, house, "aide_offerte", content["kwh"])

    def _add(self, t: int, house: int, signal: str, kwh: float) -> None:
        self.seen[t, house, SIGNALS.index(signal)] += kwh

    def _sum_streets(self, t: int) -> None:
        """Ordres masqués : le carnet connaît la somme de la rue, et l'attaquant aussi."""
        from sunshare.privacy.defenses import unmask

        for vectors in self.model.market.masked.values():
            members = [self.rank[name] for name in vectors]
            self.streets[t, members] = unmask(list(vectors.values()))[::2] / len(members)

    # --- Tables pour l'apprentissage ----------------------------------------------------------------------------

    def public(self) -> np.ndarray:
        """Ce que tout le monde sait : l'heure, la météo, le type de bâtiment et son toit."""
        model = self.model
        steps = np.arange(model.total_steps)
        hours = np.array([model.clock.hour(int(s)) for s in steps])
        kinds = ("maison", "commerce", "ecole", "sante", "pompe")
        columns = []
        for house in model.buildings:
            spec = house.spec
            fixed = [spec.pv_kwp, float(spec.battery_kwh > 0), kinds.index(spec.kind)]
            moving = [hours, model.temp_c, model.pv_kw[self.rank[house.id]] * model.clock.dt_h]
            columns.append(np.column_stack([*moving, np.tile(fixed, (len(steps), 1))]))
        return np.concatenate(columns)

    def heard(self) -> np.ndarray:
        """Ce que disent les messages, au pas courant et aux quatre pas voisins."""
        parts = np.concatenate([self.seen, self.appliances[:, :, None], self.streets], axis=2)
        around = np.concatenate([np.roll(parts, k, axis=0) for k in (0, 1, 2, -1, -2)], axis=2)
        return around.transpose(1, 0, 2).reshape(-1, around.shape[2])

    def truth(self) -> np.ndarray:
        """La vraie consommation (kWh par pas), maison par maison."""
        return self.model.recorder.flows["load"][:, : len(self.rank)].T.ravel()


def busy(load: np.ndarray, steps: int) -> np.ndarray:
    """Le foyer est-il actif ? Oui quand il consomme plus que sa propre médiane du jour (indice de présence)."""
    table = load.reshape(-1, steps)
    return (table > np.median(table, axis=1, keepdims=True)).ravel()


def attack(
    features: np.ndarray, load: np.ndarray, active: np.ndarray, houses: np.ndarray
) -> dict[str, np.ndarray]:
    """Devine consommation et activité de maisons jamais vues ; renvoie l'erreur et l'estimation pour chaque ligne."""
    import lightgbm as lgb

    guess, chance = np.zeros(len(load)), np.zeros(len(load))
    for fold in range(FOLDS):
        test = houses % FOLDS == fold
        for target, out, objective in ((load, guess, "l1"), (active.astype(float), chance, "binary")):
            data = lgb.Dataset(features[~test], target[~test])
            out[test] = lgb.train(LIGHTGBM | {"objective": objective}, data, TREES).predict(features[test])
    return {"erreur": np.abs(guess.clip(min=0) - load), "chance": chance}


def ranking_score(chance: np.ndarray, truth: np.ndarray) -> float:
    """AUC : probabilité de classer un moment actif au-dessus d'un moment calme. 50 % = au hasard."""
    order = np.argsort(np.argsort(chance)) + 1.0
    positive, negative = truth.sum(), (~truth).sum()
    return float(100 * (order[truth].sum() - positive * (positive + 1) / 2) / (positive * negative))
