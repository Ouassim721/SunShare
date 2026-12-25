"""Indicateurs économiques : factures, usure des batteries, triche (P6, P7 ; F15)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from sunshare.energy.battery import Battery
from sunshare.metrics.recorder import Recorder

if TYPE_CHECKING:
    from sunshare.core.engine import NeighborhoodEngine


def stored_energy_value(model: NeighborhoodEngine, battery: Battery) -> float:
    """Valeur (DH) de l'énergie gagnée ou perdue en batterie depuis le départ.

    Un kWh stocké vaut ce qu'il éviterait d'acheter maintenant, moins l'usure et les pertes pour le
    sortir. Sans l'usure, il suffirait de finir batterie pleine pour paraître économe. Même formule pour
    les indicateurs et pour le jeu « Défiez l'IA ».
    """
    price = float(model.retail_by_step[max(model.t - 1, 0)])
    worth = max(0.0, price - battery.wear_cost) * battery.one_way_efficiency
    return (battery.energy_kwh - battery.start_kwh) * worth


def economic_metrics(rec: Recorder) -> dict[str, float]:
    """Coûts du quartier en DH par jour (hypothèses de prix : configs/tariffs, docs/sources.md)."""
    model = rec.model
    days = max(model.t / model.clock.steps_per_day, 1e-9)
    agents = model.trading_agents
    owners = [a for a in model.buildings if a.battery]
    wear = sum(a.battery.wear_dh for a in agents if a.battery)
    stock = sum(stored_energy_value(model, a.battery) for a in agents if a.battery)
    grid_cost = sum(a.ledger.grid_cost - a.ledger.export_income for a in agents)
    prices = rec.price[~np.isnan(rec.price)]
    cheated = set(model.cheaters)
    victims = [a for a in agents if a.id not in cheated]
    return {
        "cout_reseau_dh_j": grid_cost / days,
        "usure_dh_j": wear / days,
        "cout_total_dh_j": (grid_cost + wear - stock) / days,
        "cycles_par_jour": float(np.mean([a.battery.equivalent_cycles for a in owners]) / days) if owners else 0.0,
        "prix_local_moyen": float(prices.mean()) if len(prices) else 0.0,
        "valeur_echangee_dh_j": sum(t.kwh * t.price for t in rec.trades) / days,
        "pertes_triche_dh_j": sum(a.ledger.cheat_loss for a in victims) / days,
        "gain_tricheurs_dh_j": sum(
            a.ledger.sale_income - a.ledger.penalties for a in agents if a.id in cheated
        ) / days,
        "solde_batterie_commune_dh_j": -model.community_battery.ledger.bill / days if model.community_battery else 0.0,
    }  # fmt: skip


def comfort_metrics(rec: Recorder) -> dict[str, float]:
    """Confort : part des usages flexibles terminés à temps (P10)."""
    failures = sum(h.comfort_failures for h in rec.model.buildings)
    done = sum(len(h.completed) for h in rec.model.buildings)
    return {
        "confort_respecte_pct": 100 * done / max(done + failures, 1),
        "usages_rates": failures / rec.days,
    }
