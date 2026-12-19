"""Outils communs aux tests : simulations mises en cache pour ne pas les refaire dans chaque test."""

from __future__ import annotations

from functools import lru_cache

import pytest

from sunshare.core.engine import NeighborhoodEngine, simulate
from sunshare.metrics.summary import summarize


@lru_cache(maxsize=64)
def cached_run(configuration: str, scenario: str, seed: int = 1) -> NeighborhoodEngine:
    """Simule une fois chaque couple (configuration, scénario, graine)."""
    return simulate(configuration, scenario, simulation={"seed": seed})


@pytest.fixture
def run():
    return cached_run


@pytest.fixture
def metrics():
    return lambda *args, **kwargs: summarize(cached_run(*args, **kwargs))
