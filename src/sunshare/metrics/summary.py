"""Assemble tous les indicateurs d'une simulation dans un seul dictionnaire."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sunshare.metrics.co2 import co2_metrics
from sunshare.metrics.economics import comfort_metrics, economic_metrics
from sunshare.metrics.energy import energy_metrics
from sunshare.metrics.fairness import fairness_metrics
from sunshare.metrics.grid import communication_metrics, resilience_metrics, transformer_metrics
from sunshare.metrics.privacy import privacy_metrics

if TYPE_CHECKING:
    from sunshare.core.engine import NeighborhoodEngine


def summarize(model: NeighborhoodEngine) -> dict[str, float]:
    """Tous les indicateurs du §9.1 pour une simulation."""
    result: dict[str, float] = {}
    for compute in (
        energy_metrics, transformer_metrics, economic_metrics, fairness_metrics, privacy_metrics,
        co2_metrics, communication_metrics, comfort_metrics, resilience_metrics,
    ):  # fmt: skip
        result.update(compute(model.recorder))
    return result
