"""M2 — Enchère double : le cœur du partage entre voisins.

Résout P1 — surplus solaire gaspillé. Vendeurs et acheteurs déposent leurs ordres dans un carnet
commun : c'est un TABLEAU NOIR [Cours SMA — interaction indirecte, blackboard]. Personne ne négocie
face à face ; chacun lit et écrit au même endroit. Négociation COMPÉTITIVE, plusieurs-à-plusieurs.

Principe de l'enchère double à prix uniforme :
    1. offres triées par prix croissant, demandes par prix décroissant ;
    2. on apparie tant que l'acheteur marginal accepte de payer au moins le prix du vendeur marginal ;
    3. prix d'équilibre p* = (prix du dernier vendeur servi + prix du dernier acheteur servi) / 2 ;
    4. tout le monde échange à p*, encadré par [prix de rachat réglementé, tarif du réseau].
Conséquence : un vendeur gagne plus qu'en injectant, un acheteur paie moins qu'au réseau.
"""

from __future__ import annotations

from collections.abc import Callable

from sunshare.market.orders import EPSILON, Clearing, Order, Trade


def clear_double_auction(
    orders: list[Order],
    floor: float,
    ceiling: float,
    distance: Callable[[str, str], float] | None = None,
) -> Clearing:
    """Calcule le prix d'équilibre et l'appariement.

    Paramètres : ordres du pas, plancher et plafond du prix (DH/kWh), et une distance entre agents
    pour marier de préférence des voisins de la même rue (flux plus courts, plus lisibles).
    """
    asks = sorted((o for o in orders if o.side == "vente" and o.kwh > EPSILON), key=lambda o: o.limit_price)
    bids = sorted((o for o in orders if o.side == "achat" and o.kwh > EPSILON), key=lambda o: -o.limit_price)
    result = Clearing(supply_kwh=sum(o.kwh for o in asks), demand_kwh=sum(o.kwh for o in bids))

    sold: dict[int, float] = {}
    bought: dict[int, float] = {}
    i = j = 0
    marginal: tuple[float, float] | None = None
    ask_left = asks[0].kwh if asks else 0.0
    bid_left = bids[0].kwh if bids else 0.0
    while i < len(asks) and j < len(bids) and bids[j].limit_price >= asks[i].limit_price:
        kwh = min(ask_left, bid_left)
        sold[i] = sold.get(i, 0.0) + kwh
        bought[j] = bought.get(j, 0.0) + kwh
        marginal = (asks[i].limit_price, bids[j].limit_price)
        ask_left, bid_left = ask_left - kwh, bid_left - kwh
        if ask_left <= EPSILON:
            i += 1
            ask_left = asks[i].kwh if i < len(asks) else 0.0
        if bid_left <= EPSILON:
            j += 1
            bid_left = bids[j].kwh if j < len(bids) else 0.0
    if marginal is None:
        return result

    result.price = min(ceiling, max(floor, sum(marginal) / 2))
    sellers = _total_by_agent(asks, sold)
    buyers = _total_by_agent(bids, bought)
    result.trades = pair_neighbours(sellers, buyers, result.price, distance)
    return result


def _total_by_agent(orders: list[Order], quantities: dict[int, float]) -> dict[str, float]:
    """Additionne les quantités servies d'un même agent (il peut avoir déposé deux ordres)."""
    totals: dict[str, float] = {}
    for index, kwh in quantities.items():
        agent = orders[index].agent
        totals[agent] = totals.get(agent, 0.0) + kwh
    return totals


def pair_neighbours(
    sellers: dict[str, float],
    buyers: dict[str, float],
    price: float | Callable[[str, str], float | None],
    distance: Callable[[str, str], float] | None = None,
    kind: str = "p2p",
) -> list[Trade]:
    """Répartit les quantités en échanges vendeur -> acheteur, les plus proches d'abord.

    Le prix étant uniforme, l'appariement ne change pas les factures : il sert à savoir QUI s'engage
    envers QUI (nécessaire pour la réputation, P6) et à dessiner des flux courts.

    Sans prix uniforme (M4), `price` est une fonction (vendeur, acheteur) -> prix de la paire, ou None
    si les deux ne peuvent pas s'entendre.
    """
    remaining_sale, remaining_buy = dict(sellers), dict(buyers)
    pairs = [(s, b) for s in sellers for b in buyers if s != b]
    if distance is not None:
        pairs.sort(key=lambda pair: distance(*pair))
    trades = []
    left = min(sum(sellers.values()), sum(buyers.values()))
    for seller, buyer in pairs:
        if left <= EPSILON:
            break  # tout est servi : inutile de parcourir les paires éloignées
        kwh = min(remaining_sale[seller], remaining_buy[buyer])
        agreed = price(seller, buyer) if callable(price) else price
        if kwh > EPSILON and agreed is not None:
            trades.append(Trade(seller, buyer, kwh, agreed, kind))
            remaining_sale[seller] -= kwh
            remaining_buy[buyer] -= kwh
            left -= kwh
    return trades
