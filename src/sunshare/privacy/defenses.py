"""Trois défenses contre un curieux qui lit tous les messages (résout P5 — vie privée ; A13).

1. Arrondir les ordres : le carnet voit 0,25 kWh au lieu de 0,2374. Simple, mais on échange un peu moins.
2. Regrouper les ordres par rue : le carnet ne voit que la SOMME d'une rue. [Cours Architectures — P2P]
   Agrégation sécurisée [Bonawitz et al., 2017] : chaque paire de maisons partage un nombre au hasard ;
   l'une l'ajoute, l'autre le retire. Seul, un ordre masqué est du bruit ; dans la somme, tout s'annule.
   Le carnet annonce ensuite quelle PART de chaque catégorie est servie ; chacun l'applique chez soi.
3. Borner puis bruiter les paramètres envoyés à l'apprentissage fédéré [Dwork & Roth, 2014].
   Sans borne, aucune garantie ne se calcule : on dirait seulement « bruit ajouté ».

Hypothèse de la défense 2 : les compteurs scellés, déjà chargés de vérifier les livraisons, apparient les
maisons et gardent les quantités pour eux. Limite : si l'ordre d'une seule maison se perd, les masques de sa rue
ne s'annulent plus, et la rue entière passe son tour.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import log, sqrt
from typing import TYPE_CHECKING

import numpy as np

from sunshare.communication.acl import Ontology, Performative
from sunshare.coordination.election import MARKET
from sunshare.core.seeds import rng_for
from sunshare.market.double_auction import clear_double_auction, pair_neighbours
from sunshare.market.orders import EPSILON, Clearing, Order

if TYPE_CHECKING:
    from sunshare.agents.base import EnergyAgent, StepContext
    from sunshare.agents.market_agent import MarketAgent
    from sunshare.core.engine import NeighborhoodEngine

CATEGORIES = (("vente", "surplus"), ("vente", "batterie"), ("achat", "charge"), ("achat", "stockage"))
PRECISION = 1_000_000  # les masques s'annulent exactement sur des entiers : on compte en millionièmes


# --- 1. Arrondir -------------------------------------------------------------------------------------------------


def round_down(kwh: float, step_kwh: float) -> float:
    """Vers le bas : on ne promet jamais plus que ce que l'on a ; le reste passe par le réseau."""
    return kwh if step_kwh <= 0 else step_kwh * np.floor(kwh / step_kwh + 1e-9)


# --- 2. Regrouper par rue ------------------------------------------------------------------------------------------


def mask(values: Sequence[float], me: str, members: Sequence[str], seed: int, step: int) -> list[int]:
    """Vecteur masqué : illisible seul, exact une fois additionné à ceux de toute la rue."""
    total = np.array([round(v * PRECISION) for v in values], dtype=np.int64).view(np.uint64)
    for other in members:
        if other == me:
            continue
        first, second = sorted((me, other))
        noise = rng_for(seed, "masque", first, second, step).integers(0, 2**64, len(values), dtype=np.uint64)
        total = total + noise if me == first else total - noise  # modulo 2^64
    return [int(x) for x in total]


def unmask(vectors: Sequence[Sequence[int]]) -> np.ndarray:
    """Somme de la rue ; n'a de sens que si toutes les maisons ont répondu."""
    total = np.array(vectors, dtype=np.uint64).sum(axis=0, dtype=np.uint64)
    return total.view(np.int64) / PRECISION


def streets_of(model: NeighborhoodEngine) -> dict[str, list[EnergyAgent]]:
    """Membres de chaque rue ; la batterie commune n'a pas de vie privée et parle en clair."""
    streets: dict[str, list[EnergyAgent]] = {}
    for house in model.buildings:
        streets.setdefault(f"rue-{house.spec.street}", []).append(house)
    return streets


def hold_street_session(
    model: NeighborhoodEngine, ctx: StepContext, agents: list[EnergyAgent]
) -> tuple[Clearing, list[EnergyAgent]]:
    """Séance où le carnet ne voit que des rues. Chaque maison envoie un vecteur, même vide : se taire serait un indice."""
    orders = {a.id: _allowed(model, a, ctx) for a in agents}
    streets = {n: [h for h in members if h in agents] for n, members in streets_of(model).items()}
    for market in model.markets:
        market.board.clear()
        market.masked.clear()
        market.warn_rival()
    for name, members in streets.items():
        ids = [h.id for h in members]
        for house in members:
            vector = []
            for category in CATEGORIES:
                mine = [o for o in orders[house.id] if (o.side, o.purpose) == category]
                vector += [sum(o.kwh for o in mine), sum(o.kwh * o.limit_price for o in mine)]
            hidden = mask(vector, house.id, ids, model.settings.simulation.seed, ctx.step)
            content = {"rue": name, "masque": hidden}
            house.send(house.message(Performative.PROPOSE, house.host_of(MARKET), Ontology.MARKET, content))
    grouped = {h.id for members in streets.values() for h in members}
    for agent in agents:
        if agent.id not in grouped:
            for o in orders[agent.id]:
                content = {"side": o.side, "kwh": o.kwh, "price": o.limit_price, "purpose": o.purpose}
                agent.send(agent.message(Performative.PROPOSE, agent.host_of(MARKET), Ontology.MARKET, content))  # fmt: skip
    model.bus.drain()
    result = Clearing()
    for market in model.markets:
        result = result.plus(_clear_streets(model, market, ctx, streets, orders))
    return result, [a for a in agents if orders[a.id]]


def _allowed(model: NeighborhoodEngine, agent: EnergyAgent, ctx: StepContext) -> list[Order]:
    """Le compteur scellé ne signe pas la vente d'un vendeur exclu : le carnet, lui, ne pourrait plus le voir."""
    trusted = model.trust.is_trusted(agent.id, ctx.step)
    return [o for o in agent.make_orders(ctx) if trusted or o.side == "achat"]


def _clear_streets(
    model: NeighborhoodEngine, market: MarketAgent, ctx: StepContext, streets: dict[str, list[EnergyAgent]],
    orders: dict[str, list[Order]],
) -> Clearing:  # fmt: skip
    """Le carnet additionne, trouve le prix et publie une part servie par catégorie et par rue."""
    complete = [
        n for n, members in streets.items() if members and len(market.masked.get(n, {})) == len(members)
    ]
    board = [
        Order(f"{o.agent}|{o.side}|{o.purpose}", o.side, o.kwh, o.limit_price, o.purpose)
        for o in market.board
    ]
    alone = {o.agent for o in market.board}
    for name in complete:
        sums = unmask(list(market.masked[name].values()))
        for k, (side, purpose) in enumerate(CATEGORIES):
            kwh, value = sums[2 * k], sums[2 * k + 1]
            if kwh > EPSILON:
                board.append(Order(f"{name}|{side}|{purpose}", side, float(kwh), float(value / kwh), purpose))
    result = clear_double_auction(board, ctx.buyback, ctx.retail + ctx.congestion_fee)
    if result.price is None:
        return result
    served: dict[str, float] = {}
    for trade in result.trades:
        served[trade.seller] = served.get(trade.seller, 0.0) + trade.kwh
        served[trade.buyer] = served.get(trade.buyer, 0.0) + trade.kwh
    parts = {o.agent: min(1.0, served.get(o.agent, 0.0) / o.kwh) for o in board}

    # Chez soi : ma quantité x la part servie. Les compteurs apparient les voisins, comme d'habitude.
    group = {h.id: name for name in complete for h in streets[name]} | {a: a for a in alone}
    amounts: dict[str, dict[str, float]] = {"vente": {}, "achat": {}}
    for agent, name in group.items():
        for o in orders[agent]:
            kwh = o.kwh * parts.get(f"{name}|{o.side}|{o.purpose}", 0.0)
            amounts[o.side][agent] = amounts[o.side].get(agent, 0.0) + kwh
    result.trades = pair_neighbours(amounts["vente"], amounts["achat"], result.price, model.distance)
    for trade in result.trades:
        model.open_trades[trade.id] = trade
    public = {"price": result.price, "parts": parts}
    market.send_all([market.message(Performative.ACCEPT_PROPOSAL, a, Ontology.MARKET, public) for a in group])
    model.bus.drain()
    return result


# --- 3. Borner et bruiter les paramètres ---------------------------------------------------------------------------


def clip_and_noise(
    update: np.ndarray, bound: float, noise: float, rng: np.random.Generator
) -> np.ndarray:  # fmt: skip
    """Ramène l'envoi sous la norme `bound`, puis ajoute un bruit gaussien d'écart-type `noise` x `bound`."""
    norm = float(np.linalg.norm(update))
    clipped = update * min(1.0, bound / norm) if norm > 0 else update
    return clipped + rng.normal(0, noise * bound, update.shape) if noise > 0 else clipped


def epsilon(noise: float, rounds: int, delta: float) -> float:
    """Garantie (epsilon, delta) d'un foyer dont CHAQUE envoi est borné puis bruité chez lui, sur tous les tours.

    Deux envois bornés diffèrent d'au plus 2 x borne. Composition de Rényi [Mironov, 2017] du mécanisme gaussien :
    epsilon = a x r + ln(1/delta) / (a - 1) avec r = 2 x tours / bruit², au meilleur ordre a > 1.
    """
    if noise <= 0:
        return float("inf")
    rate = 2 * rounds / noise**2
    return rate + 2 * sqrt(rate * log(1 / delta))
