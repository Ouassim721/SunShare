"""Appel à flexibilité du transformateur : un Contract Net contre l'effet rebond (P3).

Les plans coordonnés du matin (coordination/demand_response.py) évitent déjà l'essentiel du pic ; cet appel
négocie ce qui dépasse encore. Il devient nécessaire quand le transformateur est petit.

[Cours SMA — négociation un-à-plusieurs] Le Contract Net en est une forme classique, non nommée en cours.

    transformateur --CFP(« il me faut -15 kW entre 22 h et 23 h »)--> maisons
    maison         --PROPOSE(kW, prix) / REFUSE--> transformateur
    transformateur --ACCEPT_PROPOSAL / REJECT_PROPOSAL--> maison       (les moins chères d'abord)
    maison         --REQUEST(nouveau créneau)--> transformateur
    transformateur --AGREE(créneau) / REFUSE--> maison
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sunshare.agents.base import StepContext
    from sunshare.core.engine import NeighborhoodEngine


def run_flexibility_round(model: NeighborhoodEngine, ctx: StepContext) -> bool:
    """Lance un appel si une congestion est prévue. Renvoie True si un appel a eu lieu."""
    agent = model.transformer_agent
    call = agent.anticipate(ctx)
    if call is None:
        return False
    start, end = (model.clock.label(s) for s in agent.window)
    model.events.add(
        ctx.step, "flexibilite", f"Appel à flexibilité : -{agent.excess_kw:.0f} kW entre {start} et {end}"
    )
    agent.send(call)
    model.bus.drain()  # les offres arrivent
    agent.send_all(agent.choose_offers())
    model.bus.drain()  # REQUEST puis AGREE / REFUSE s'enchaînent
    return True
