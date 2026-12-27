"""Protocole de l'enchère double (M2) en trois phases de messages (P1).

    maisons  --PROPOSE(quantité, prix limite)-->  carnet d'ordres
    carnet   --ACCEPT_PROPOSAL / REJECT_PROPOSAL-->  maisons
    vendeur  --COMMIT(échange)-->  acheteur          (engagement vérifié par le compteur)

Chaque phase se termine par `bus.drain()` : délai borné, jamais de blocage. Un COMMIT perdu annule
simplement l'échange : les deux maisons se rabattent sur le réseau (repli sûr, §12.2).

Si le carnet ne répond plus, ceux qui attendent négocient entre voisins, puis élisent un nouvel hôte
(coordination/election.py).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sunshare.communication.acl import Ontology, Performative
from sunshare.communication.protocols.bilateral_cnp import run_bilateral_negotiation
from sunshare.coordination.election import MARKET, run_election, still_silent
from sunshare.market.orders import Clearing
from sunshare.privacy.defenses import hold_street_session, round_down

if TYPE_CHECKING:
    from sunshare.agents.base import EnergyAgent, StepContext
    from sunshare.core.engine import NeighborhoodEngine


def run_double_auction(model: NeighborhoodEngine, ctx: StepContext) -> Clearing:
    """Joue une séance de marché complète et renvoie son résultat ; relaie le carnet s'il ne répond plus."""
    result, traders = hold_session(model, ctx, model.trading_agents)
    if not model.settings.takeover.enabled:
        return result
    quiet = [a for a in traders if not a.hears(MARKET) and not _has_deal(a)]
    silent = still_silent(model, MARKET, quiet) if quiet else []
    if not silent:
        return result
    worried = [a for a in silent if a.watches[MARKET].silence >= model.settings.takeover.patience_steps]
    if worried:
        run_election(model, MARKET, worried)
    informed = [a for a in silent if a.hears(MARKET)]
    if informed:
        result = result.plus(hold_session(model, ctx, informed)[0])
    alone = [a for a in silent if not a.hears(MARKET)]
    if alone:  # pas encore de remplaçant : on négocie entre voisins
        result = result.plus(run_bilateral_negotiation(model, ctx, alone))
    return result


def hold_session(
    model: NeighborhoodEngine, ctx: StepContext, agents: list[EnergyAgent]
) -> tuple[Clearing, list[EnergyAgent]]:
    """Chaque agent écrit au carnet qu'il connaît ; tout carnet en service calcule son équilibre.

    Il n'y en a qu'un, sauf pendant le bref moment où un ancien hôte n'a pas encore appris qu'il est remplacé.
    Un ordre n'est déposé qu'à un seul endroit : la même énergie n'est donc jamais vendue deux fois.
    """
    if model.settings.privacy.street_orders:
        return hold_street_session(model, ctx, agents)
    traders = []
    for market in model.markets:
        market.board.clear()
        market.warn_rival()
    for agent in agents:
        orders = agent.make_orders(ctx)
        if orders:
            traders.append(agent)
        for order in orders:
            content = {
                "side": order.side,
                "kwh": round_down(order.kwh, model.settings.privacy.order_step_kwh),
                "price": order.limit_price,
                "purpose": order.purpose,
            }
            agent.send(agent.message(Performative.PROPOSE, agent.host_of(MARKET), Ontology.MARKET, content))
    model.bus.drain()
    result = Clearing()
    for market in model.markets:
        part, answers = market.clear(ctx)
        market.send_all(answers)
        model.bus.drain()  # les vendeurs répondent par COMMIT (ou CANCEL)
        result = result.plus(part)
    return result, traders


def _has_deal(agent: EnergyAgent) -> bool:
    """Un vendeur s'est engagé auprès de moi : le carnet a donc fonctionné."""
    return any(trade.kind == "p2p" for trade in agent.commitments.values())
