"""Le problème de la batterie, écrit comme un MDP (F6, §7.1 ; résout P7 — usure des batteries).

[Cours MDP] Un processus de décision markovien est un quintuplet (S, A, P, R, gamma) :

S (états)      : niveau de batterie (10) x heure (24) x soleil (3) x prix local (3) = 2 160 états.
A (actions)    : charger, décharger (pour soi), vendre (aux voisins), attendre.
P (transitions): le niveau suit la physique (rendement) ; l'heure avance de 1 ; le soleil et le prix
                 de l'heure suivante suivent les fréquences observées en simulation.
R (récompense) : ventes - achats - USURE par kWh sorti - pénalité si l'essentiel ne serait pas
                 couvert en cas de coupure (probabilité de panne x pénalité x manque).
gamma = 0,9    : par décision d'UNE HEURE. Dans 8 h, 1 DH compte encore 0,9^8 = 0,43 DH : assez pour
                 relier midi au soir. Avec une décision tous les quarts d'heure, il ne resterait que
                 0,9^32 = 0,03 : l'agent serait myope et ne garderait rien pour le soir.

Propriété de Markov : « le futur ne dépend que de l'état présent ». Sans l'HEURE dans l'état, elle
serait fausse : « batterie à moitié, pas de soleil » n'annonce pas la même suite à 6 h et à 20 h.

Pour qu'une seule politique serve à toutes les maisons, l'énergie est exprimée en FRACTION DE LA
CAPACITÉ de la batterie : un 5 kWh et un 12 kWh à moitié pleins sont dans le même état.
"""

from __future__ import annotations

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


def sun_level(ratio):
    """Soleil faible, moyen ou fort, rapporté à la puissance installée."""
    return np.searchsorted(SUN_EDGES, ratio)


def price_level(price):
    """Prix local bas, moyen ou haut."""
    return np.searchsorted(PRICE_EDGES, price)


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

    `rows` sélectionne des heures observées dans les traces ; tout est vectorisé.
    """
    net = tr.net[rows]  # (production - consommation) / capacité
    surplus, deficit = np.maximum(net, 0.0), np.maximum(-net, 0.0)
    charge = discharge = battery_sale = np.zeros_like(net)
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
        deficit = deficit - own_use
    new_soc = np.clip(soc + charge * eco.one_way_efficiency - discharge / eco.one_way_efficiency, 0.0, 1.0)
    uncovered = np.maximum(0.0, tr.essential[rows] - np.maximum(0.0, new_soc - eco.min_soc))
    reward = (
        (surplus - charge) * tr.surplus_value[rows]
        + battery_sale * tr.price[rows]
        - deficit * tr.buy_price[rows]
        - discharge * eco.wear_cost  # P7 : chaque kWh sorti use la batterie
        - uncovered * eco.outage_cost  # P8 : garder l'essentiel en réserve a de la valeur
        - TIE_BREAK * (ACTIONS[action] is not Action.WAIT)
    )
    return reward, new_soc


class BatteryMDP:
    """Modèle CONNU du problème : P et R estimés sur les traces, pour la programmation dynamique."""

    def __init__(self, traces: Traces, eco: Economics, levels: int = 10) -> None:
        self.shape = (levels, N_HOURS, N_SUN, N_PRICE)
        self.n_states = int(np.prod(self.shape))
        self.observed = np.zeros(self.n_states, dtype=bool)
        self.P, self.R = self._estimate(traces, eco, levels)

    def index(self, soc, hour, sun, price):
        """Numéro d'un état à partir de ses quatre composantes."""
        return np.ravel_multi_index((soc, hour, sun, price), self.shape)

    def _estimate(self, tr: Traces, eco: Economics, levels: int) -> tuple[list[csr_matrix], np.ndarray]:
        """P[a][s, s'] et R[s, a] : moyennes sur toutes les heures observées de chaque état.

        Le niveau d'arrivée tombe entre deux cases : la probabilité est partagée entre elles (sinon
        l'arrondi ferait apparaître ou disparaître de l'énergie).
        """
        rows = np.flatnonzero(tr.has_next)
        sun, price = sun_level(tr.sun[rows]), price_level(tr.price[rows])
        next_sun, next_price = sun_level(tr.sun[rows + 1]), price_level(tr.price[rows + 1])
        hour, next_hour = tr.hour[rows], (tr.hour[rows] + 1) % N_HOURS
        transitions, rewards = [], np.zeros((self.n_states, len(ACTIONS)))
        for a in range(len(ACTIONS)):
            origin, target, weight, gains = [], [], [], []
            for level in range(levels):
                soc = np.full(len(rows), (level + 0.5) / levels)
                reward, new_soc = hour_outcome(a, soc, tr, rows, eco)
                position = np.clip(new_soc * levels - 0.5, 0, levels - 1)
                low = np.floor(position).astype(int)
                high, share = np.minimum(low + 1, levels - 1), position - low
                origin.append(self.index(np.full(len(rows), level), hour, sun, price))
                target.append(self.index(low, next_hour, next_sun, next_price))
                weight.append(1 - share)
                origin.append(origin[-1])
                target.append(self.index(high, next_hour, next_sun, next_price))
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
