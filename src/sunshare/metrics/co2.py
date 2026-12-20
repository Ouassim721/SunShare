"""Indicateur environnemental : CO2 lié à l'électricité achetée au réseau (F15).

CO2 (kg) = énergie importée (kWh) x intensité carbone du réseau marocain (source : configs/tariffs).
L'énergie injectée évite aussi des émissions ailleurs : elle est déduite.
"""

from __future__ import annotations

from sunshare.metrics.recorder import Recorder


def co2_metrics(rec: Recorder) -> dict[str, float]:
    factor = rec.model.settings.environment.grid_kgco2_per_kwh
    days = max(rec.model.t / rec.model.clock.steps_per_day, 1e-9)
    net = rec.total("grid_import") - rec.total("grid_export")
    return {"co2_kg_j": net * factor / days}
