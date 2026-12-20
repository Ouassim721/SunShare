"""M4 — Consensus de prix sans commissaire-priseur (COULD, P1 et P9).

[Cours Architectures — P2P / Gossip] Aucun nœud central : chaque maison a son estimation du prix et
de la tension locale ; elle « murmure » avec ses voisins et corrige.

    tension_i <- moyenne des tensions voisines            (moyenne par gossip)
    prix_i    <- moyenne des prix voisins + pas x tension_i
où la tension est (demande - offre) / échelle. Si la demande domine, le prix monte, sinon il baisse.
Après quelques tours, tous les prix sont proches : chacun décide alors seul s'il échange.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from sunshare.communication.acl import Ontology, Performative
from sunshare.market.double_auction import pair_neighbours
from sunshare.market.orders import EPSILON, Clearing, Order

if TYPE_CHECKING:
    from sunshare.agents.base import StepContext
    from sunshare.core.engine import NeighborhoodEngine


def gossip_price(
    orders: list[Order],
    links: np.ndarray,
    agents: list[str],
    floor: float,
    ceiling: float,
    rounds: int,
    step: float,
) -> np.ndarray:
    """Prix estimé par chaque agent après `rounds` tours. `links` : poids des voisins (lignes = 1)."""
    index = {agent: i for i, agent in enumerate(agents)}
    prices = np.full(len(agents), (floor + ceiling) / 2)
    scale = max(sum(o.kwh for o in orders) / 2, EPSILON)
    for _ in range(rounds):
        tension = np.zeros(len(agents))
        for order in orders:  # chacun révèle seulement s'il achèterait ou vendrait à SON prix courant
            price = prices[index[order.agent]]
            if order.side == "achat" and order.limit_price >= price:
                tension[index[order.agent]] += order.kwh
            elif order.side == "vente" and order.limit_price <= price:
                tension[index[order.agent]] -= order.kwh
        for _ in range(3):  # la tension se propage de proche en proche
            tension = links @ tension
        prices = links @ prices + step * np.clip(tension * len(agents) / scale, -1, 1) * (ceiling - floor)
        prices = prices.clip(floor, ceiling)
    return prices


def run_consensus(model: NeighborhoodEngine, ctx: StepContext) -> Clearing:
    """Séance de marché sans centre : prix par gossip, puis engagements directs entre voisins."""
    cfg, agents = model.settings.market, model.trading_agents
    orders = [
        o
        for a in agents
        for o in a.make_orders(ctx)
        if model.trust.is_trusted(a.id, ctx.step) or o.side == "achat"
    ]
    result = Clearing(
        supply_kwh=sum(o.kwh for o in orders if o.side == "vente"),
        demand_kwh=sum(o.kwh for o in orders if o.side == "achat"),
    )
    if not result.supply_kwh or not result.demand_kwh:
        return result
    names = [a.id for a in agents]
    links = model.gossip_links(names, cfg.neighbours)
    ceiling = ctx.retail + ctx.congestion_fee
    prices = gossip_price(
        orders, links, names, ctx.buyback, ceiling, cfg.consensus_rounds, cfg.consensus_step
    )
    # Chaque tour coûte un message INFORM par lien. Les valeurs sont calculées ci-dessus d'un bloc :
    # on envoie le dernier tour et on ajoute les précédents au compteur (mesure honnête de P9).
    model.bus.stats.total += (cfg.consensus_rounds - 1) * int((links > 0).sum() - len(agents))
    for i, agent in enumerate(agents):
        for j in np.flatnonzero(links[i]):
            if i != j:
                content = {"prix": round(float(prices[i]), 4), "tours": cfg.consensus_rounds}
                model.bus.send(
                    agent.message(Performative.INFORM, names[j], Ontology.MARKET, content, "gossip")
                )
    model.bus.drain()
    price = float(np.mean(prices))
    sellers, buyers = {}, {}
    for order in orders:
        mine = prices[names.index(order.agent)]
        if order.side == "vente" and order.limit_price <= mine:
            sellers[order.agent] = sellers.get(order.agent, 0.0) + order.kwh
        if order.side == "achat" and order.limit_price >= mine:
            buyers[order.agent] = buyers.get(order.agent, 0.0) + order.kwh
    result.trades = pair_neighbours(sellers, buyers, price, model.distance)
    result.price = price if result.trades else None
    for trade in result.trades:
        model.open_trades[trade.id] = trade
        seller = model.energy_agents[trade.seller]
        content = {"trade": trade.id, "kwh": trade.kwh}
        model.bus.send(seller.message(Performative.COMMIT, trade.buyer, Ontology.MARKET, content))
    model.bus.drain()
    return result
