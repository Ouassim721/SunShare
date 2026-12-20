"""Indicateurs d'énergie : autoconsommation, pertes, pointe du soir (P1, P2 ; D1, D2)."""

from __future__ import annotations

import numpy as np

from sunshare.core.clock import in_window
from sunshare.metrics.recorder import Recorder


def energy_metrics(rec: Recorder) -> dict[str, float]:
    """Calcule les indicateurs d'énergie du quartier, en kWh par jour.

    Taux d'autoconsommation locale = (soleil - injecté - perdu) / soleil : part du soleil utilisée
    dans le quartier (chez soi, en batterie ou chez un voisin), au sens du compteur.
    """
    model = rec.model
    pv, export, lost = rec.per_day("pv"), rec.per_day("grid_export"), rec.per_day("curtailed")
    load, imported = rec.per_day("load"), rec.per_day("grid_import")
    bought_local = sum(t.kwh for t in rec.trades) / rec.days
    evening = [
        in_window(model.clock.hour(s), model.settings.tariff.peak_hours) for s in range(model.total_steps)
    ]
    evening_kw = rec.transformer_kw[np.array(evening)]
    return {
        "solaire_kwh": pv,
        "consommation_kwh": load,
        "autoconsommation_pct": 100 * (pv - export - lost) / pv if pv > 0 else 0.0,
        "energie_perdue_kwh": lost,
        "energie_perdue_pct": 100 * lost / pv if pv > 0 else 0.0,
        "injection_kwh": export,
        "import_reseau_kwh": imported,
        "echange_local_kwh": bought_local,
        "autonomie_pct": 100 * (1 - imported / load) if load > 0 else 0.0,
        "pointe_soir_kw": float(evening_kw.max()),
        "moyenne_soir_kw": float(evening_kw.mean()),
        "pointe_jour_kw": float(rec.transformer_kw.max()),
        "creux_kw": float(rec.transformer_kw.min()),
    }


def conservation_error(rec: Recorder) -> float:
    """Plus grand écart de bilan (kWh) : entrées - sorties, sur tous les pas et bâtiments. Doit être ~0."""
    f = rec.flows
    inputs = f["pv"] + f["discharge"] + f["bought"] + f["grid_import"]
    outputs = f["load"] + f["charge"] + f["sold"] + f["grid_export"] + f["curtailed"]
    return float(np.abs(inputs - outputs).max())
