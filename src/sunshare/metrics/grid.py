"""Indicateurs du réseau de distribution et de la résilience (P3, P8, P9 ; D3, D8)."""

from __future__ import annotations

import numpy as np

from sunshare.metrics.recorder import Recorder


def transformer_metrics(rec: Recorder) -> dict[str, float]:
    """Surcharges du transformateur : durée, ampleur, taux de charge maximal (durées et énergies par jour)."""
    capacity, dt = rec.model.transformer.capacity_kw, rec.model.clock.dt_h
    excess = np.clip(np.abs(rec.transformer_kw) - capacity, 0, None)
    over = excess > 1e-6
    episodes = int(np.count_nonzero(over[1:] & ~over[:-1]) + (over[0] if len(over) else 0))
    return {
        "surcharge_h": float(over.sum() * dt / rec.days),
        "surcharge_episodes": episodes / rec.days,
        "surcharge_kwh": float(excess.sum() * dt / rec.days),
        "charge_max_pct": float(100 * np.abs(rec.transformer_kw).max() / capacity),
        "cfp_lances": rec.model.transformer_agent.cfp_count / rec.days,
        "flexibilite_kwh": rec.model.flexibility_kwh / rec.days,
        "flexibilite_dh": rec.model.flexibility_paid_dh / rec.days,
    }


def resilience_metrics(rec: Recorder) -> dict[str, float]:
    """Pendant le blackout : part des besoins vitaux servis, et énergie non servie par priorité.

    Les énergies sont par jour. `blackout_h` et `vital_heures_tenues` sont les durées de la panne elle-même ;
    `vital_premier_manque_h` est le temps écoulé avant le premier manque (la panne entière s'il n'y en a pas).
    """
    island = rec.island
    if not island.any():
        return {}
    need = rec.vital_need[island]
    served = need - rec.vital_missing[island]
    supplied = rec.vital_missing[island] < 1e-3 * np.maximum(need, 1e-9)
    return {
        "blackout_h": float(island.sum() * rec.model.clock.dt_h),
        "vital_servi_pct": float(100 * served.sum() / max(need.sum(), 1e-9)),
        "vital_heures_tenues": float(supplied.sum() * rec.model.clock.dt_h),
        "vital_premier_manque_h": float(
            (supplied.argmin() if not supplied.all() else len(supplied)) * rec.model.clock.dt_h
        ),
        "vital_non_servi_kwh": float(rec.vital_missing.sum() / rec.days),
        "essentiel_non_servi_kwh": float(rec.essential_missing.sum() / rec.days),
        "confort_non_servi_kwh": float(rec.comfort_missing.sum() / rec.days),
    }


def communication_metrics(rec: Recorder) -> dict[str, float]:
    """Coût de la communication (P9), par jour."""
    stats, model = rec.model.bus.stats, rec.model
    dt = model.clock.dt_h
    return {
        "messages": stats.total / rec.days,
        "messages_par_pas": stats.total / max(rec.model.t, 1),
        "messages_perdus": stats.lost / rec.days,
        "messages_relances": stats.resent / rec.days,
        "accuses_reception": stats.acknowledged / rec.days,
        "messages_rejetes": stats.rejected / rec.days,
        "releves": len(model.takeovers),  # sur toute la simulation, comme les durées qui suivent
        "messages_releve": stats.by_ontology.get("releve", 0),
        "interruption_carnet_h": model.outage_steps["marche"] * dt,
        "interruption_transformateur_h": model.outage_steps["transformateur"] * dt,
        "interruption_guichet_h": model.outage_steps["solidarite"] * dt,
    }
