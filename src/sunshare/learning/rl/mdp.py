"""Le problème de la batterie, écrit comme un MDP (F6, §7.1 ; résout P7 — usure des batteries).

[Cours MDP] Un processus de décision markovien est un quintuplet (S, A, P, R, gamma) :

S (états)      : niveau de batterie (10) x heure (24) x soleil (3) x prix local (3) = 2 160 états.
A (actions)    : charger, décharger (pour soi), vendre (aux voisins), attendre.
P (transitions): le niveau suit la physique (rendement) ; l'heure avance de 1 ; le soleil et le prix
                 de l'heure suivante suivent les fréquences observées en simulation.
R (récompense) : achats évités + ventes - surplus stocké au lieu d'être vendu - USURE par kWh sorti
                 - pénalité si l'essentiel ne serait pas couvert en cas de coupure (probabilité x manque).
                 Un kWh vendu à un voisin compte au tarif du réseau qu'il évite : la politique est jugée
                 sur le coût du QUARTIER, elle doit apprendre sur le même critère (ADR-020).
gamma = 0,99   : par décision d'UNE HEURE. Avec 0,9 (valeur du TP), 1 DH gagné dans 8 h ne comptait plus que
                 0,43 DH : la batterie se vidait le matin au lieu d'attendre la pointe du soir. Avec 0,99, il
                 compte 0,92 DH.

Propriété de Markov : « le futur ne dépend que de l'état présent ». Sans l'HEURE dans l'état, elle
serait fausse : « batterie à moitié, pas de soleil » n'annonce pas la même suite à 6 h et à 20 h.

Pour qu'une seule politique serve à toutes les maisons, l'énergie est exprimée en FRACTION DE LA
CAPACITÉ de la batterie : un 5 kWh et un 12 kWh à moitié pleins sont dans le même état.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix

from sunshare.agents.base import Action
from sunshare.core.config import Settings
from sunshare.learning.rl.traces import Traces

ACTIONS = (Action.CHARGE, Action.DISCHARGE, Action.SELL, Action.WAIT)
N_HOURS, N_SUN, N_PRICE = 24, 3, 3
SUN_LABELS = ("faible", "moyen", "fort")
PRICE_LABELS = ("bas", "moyen", "haut")
SUN_EDGES = (0.05, 0.35)  # production / puissance installée
PRICE_EDGES = (0.60, 0.95)  # prix local en DH/kWh
TIE_BREAK = 1e-6  # à gain égal, mieux vaut attendre que faire travailler la batterie


def soc_level(soc, levels: int):
    """Niveau discret de la batterie (0 = vide, levels - 1 = pleine)."""
    return np.clip((np.asarray(soc) * levels).astype(int), 0, levels - 1)


def between_levels(soc, levels: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Les deux niveaux qui encadrent une charge, et la part du plus haut.

    Un niveau représente le milieu de sa case. Sans ce partage, l'arrondi ferait apparaître ou disparaître de
    l'énergie : une petite décharge qui reste dans la même case semblerait gratuite.
    """
    position = np.clip(np.asarray(soc) * levels - 0.5, 0, levels - 1)
    low = np.floor(position).astype(int)
    return low, np.minimum(low + 1, levels - 1), position - low


def sun_level(ratio):
    """Soleil faible, moyen ou fort, rapporté à la puissance installée."""
    return np.searchsorted(SUN_EDGES, ratio)


def price_level(price):
    """Prix local bas, moyen ou haut."""
    return np.searchsorted(PRICE_EDGES, price)


def table_shape(levels: int, outlook_edges: Sequence[float] = ()) -> tuple[int, ...]:
    """Dimensions d'une table : batterie, heure, soleil, prix et, en option, soleil annoncé."""
    return (levels, N_HOURS, N_SUN, N_PRICE, *([len(outlook_edges) + 1] if outlook_edges else []))


def observed_state(tr: Traces, outlook_edges: Sequence[float] = ()) -> tuple[np.ndarray, ...]:
    """Tout l'état sauf la batterie, pour chaque heure des traces."""
    state = (tr.hour, sun_level(tr.sun), price_level(tr.price))
    return (*state, np.searchsorted(outlook_edges, tr.outlook)) if outlook_edges else state


@dataclass(frozen=True)
class Economics:
    """Paramètres physiques et économiques du MDP."""

    one_way_efficiency: float
    min_soc: float
    power_share: float  # énergie maximale par heure / capacité
    wear_cost: float
    outage_cost: float  # probabilité de panne par heure x pénalité (DH/kWh essentiel non couvert)

    @classmethod
    def from_settings(cls, settings: Settings) -> Economics:
        battery, rl = settings.battery, settings.rl
        return cls(
            one_way_efficiency=battery.round_trip_efficiency**0.5,
            min_soc=battery.min_soc,
            power_share=battery.power_per_kwh,
            wear_cost=battery.wear_cost,
            outage_cost=rl.outage_probability * rl.outage_penalty,
        )


def hour_outcome(action: int, soc, tr: Traces, rows, eco: Economics):
    """Une heure de vie de la batterie : (récompense en DH par kWh de capacité, nouveau niveau).

    La récompense est ce que la batterie rapporte par rapport à ne rien faire. Le reste de la facture ne dépend
    pas de l'action : l'y laisser ne changerait pas la meilleure politique, mais noierait le signal à apprendre.
    `rows` sélectionne des heures observées dans les traces ; tout est vectorisé.
    """
    net = tr.net[rows]  # (production - consommation) / capacité
    surplus, deficit = np.maximum(net, 0.0), np.maximum(-net, 0.0)
    charge = discharge = own_use = battery_sale = np.zeros_like(net)
    if ACTIONS[action] is Action.CHARGE:
        room = np.maximum(0.0, 1.0 - soc) / eco.one_way_efficiency
        charge = np.minimum(np.minimum(surplus, eco.power_share), room)
    elif ACTIONS[action] is not Action.WAIT:
        usable = np.maximum(0.0, soc - eco.min_soc) * eco.one_way_efficiency
        power = np.minimum(usable, eco.power_share)
        own_use = np.minimum(deficit, power)
        if ACTIONS[action] is Action.SELL:  # les voisins n'achètent qu'une part de ce qui est offert
            battery_sale = (power - own_use) * tr.sold_share[rows]
        discharge = own_use + battery_sale
    new_soc = np.clip(soc + charge * eco.one_way_efficiency - discharge / eco.one_way_efficiency, 0.0, 1.0)
    uncovered = np.maximum(0.0, tr.essential[rows] - np.maximum(0.0, new_soc - eco.min_soc))
    reward = (
        own_use * tr.buy_price[rows]  # achat évité
        - charge * tr.surplus_value[rows]  # surplus qui n'est pas vendu tout de suite
        + battery_sale * tr.sale_value[rows]
        - discharge * eco.wear_cost  # P7 : chaque kWh sorti use la batterie
        - uncovered * eco.outage_cost  # P8 : garder l'essentiel en réserve a de la valeur
        - TIE_BREAK * (ACTIONS[action] is not Action.WAIT)
    )
    return reward, new_soc


class BatteryMDP:
    """Modèle CONNU du problème : P et R estimés sur les traces, pour la programmation dynamique."""

    def __init__(
        self, traces: Traces, eco: Economics, levels: int = 10, outlook_edges: Sequence[float] = ()
    ) -> None:
        self.outlook_edges = outlook_edges
        self.shape = table_shape(levels, outlook_edges)
        self.n_states = int(np.prod(self.shape))
        self.observed = np.zeros(self.n_states, dtype=bool)
        self.P, self.R = self._estimate(traces, eco, levels)

    def index(self, *state):
        """Numéro d'un état à partir de ses composantes."""
        return np.ravel_multi_index(state, self.shape)

    def _estimate(self, tr: Traces, eco: Economics, levels: int) -> tuple[list[csr_matrix], np.ndarray]:
        """P[a][s, s'] et R[s, a] : moyennes sur toutes les heures observées de chaque état.

        Le niveau d'arrivée tombe entre deux cases : la probabilité est partagée entre elles.
        """
        rows = np.flatnonzero(tr.has_next)
        state = observed_state(tr, self.outlook_edges)
        now, after = [part[rows] for part in state], [part[rows + 1] for part in state]
        transitions, rewards = [], np.zeros((self.n_states, len(ACTIONS)))
        for a in range(len(ACTIONS)):
            origin, target, weight, gains = [], [], [], []
            for level in range(levels):
                soc = np.full(len(rows), (level + 0.5) / levels)
                reward, new_soc = hour_outcome(a, soc, tr, rows, eco)
                low, high, share = between_levels(new_soc, levels)
                origin.append(self.index(np.full(len(rows), level), *now))
                target.append(self.index(low, *after))
                weight.append(1 - share)
                origin.append(origin[-1])
                target.append(self.index(high, *after))
                weight.append(share)
                gains.append(reward)
            size = (self.n_states, self.n_states)
            places = (np.concatenate(origin), np.concatenate(target))
            counts = coo_matrix((np.concatenate(weight), places), shape=size).tocsr()
            visits = np.asarray(counts.sum(axis=1)).ravel()
            self.observed = visits > 0
            scale = np.divide(1.0, visits, out=np.zeros_like(visits), where=visits > 0)
            transitions.append(counts.multiply(scale[:, None]).tocsr())
            states = np.concatenate(origin[::2])
            rewards[:, a] = np.bincount(states, np.concatenate(gains), self.n_states) * scale
        return transitions, rewards
