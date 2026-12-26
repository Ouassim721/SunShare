"""Statistiques des comparaisons : un écart est-il réel, ou dû au hasard des tirages ? (§9.2 ; A12)

Chaque variante vit les MÊMES journées (même graine). On compare donc graine par graine, sur les ÉCARTS :
la météo, qui fait varier le coût bien plus que la méthode, disparaît de la comparaison.

- intervalle de confiance à 95 % : bootstrap de la moyenne (on retire les graines au hasard, avec remise) ;
- test de Wilcoxon signé : sans supposer que les écarts suivent une loi normale ;
- correction de Holm : avec vingt comparaisons, une « réussite » sur vingt arrive par hasard à 5 % ;
- taille d'effet : moyenne des écarts divisée par leur écart-type (d de Cohen apparié), et corrélation
  bisériale de rang, de -1 (toujours plus petit) à +1 (toujours plus grand).

Règle de décision, écrite avant de lancer la campagne (ADR-019) : « gagne » ou « perd » seulement si
l'intervalle exclut 0 ET si la valeur p corrigée est sous le seuil ; sinon « égalité », c'est-à-dire
« aucune différence établie », et non « identiques ».
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np
import pandas as pd
import yaml
from scipy import stats

from sunshare.core.config import CONFIG_DIR
from sunshare.core.seeds import rng_for

WIN, TIE, LOSS = "gagne", "égalité", "perd"
NEGLIGIBLE = 1e-9  # en dessous, deux résultats sont le même nombre (arrondis de calcul)


@lru_cache(maxsize=1)
def rules() -> dict:
    """Confiance, seuil et nombre de rééchantillonnages (configs/experiments/comparaisons.yaml)."""
    text = (CONFIG_DIR / "experiments" / "comparaisons.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(text)


@dataclass(frozen=True)
class Comparison:
    """Écart apparié entre deux variantes : `mean` = première moins seconde."""

    pairs: int
    mean: float
    low: float
    high: float
    p: float
    effect: float  # d de Cohen apparié ; infini si l'écart est le même à chaque tirage
    rank_effect: float
    below: int  # tirages où la première est plus petite
    above: int
    p_holm: float = float("nan")  # rempli par `correct_family`

    def verdict(self, low_is_better: bool = True) -> str:
        """« gagne », « égalité » ou « perd », du point de vue de la première variante."""
        if np.isnan(self.p_holm):
            raise ValueError("corrigez d'abord la famille de tests (correct_family)")
        if self.low <= 0 <= self.high or self.p_holm >= rules()["seuil"]:
            return TIE
        return WIN if (self.mean < 0) == low_is_better else LOSS


@lru_cache(maxsize=64)
def _draws(size: int) -> np.ndarray:
    """Rééchantillonnages communs à toutes les mesures de même taille : reproductibles, calculés une fois."""
    return rng_for(0, "bootstrap", size).integers(0, size, (rules()["reechantillonnages"], size))


def mean_interval(values: Sequence[float] | np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Bornes de l'intervalle de confiance de la moyenne ; accepte une colonne ou un tableau (tirages en lignes)."""
    table = np.asarray(values, dtype=float)
    if len(table) < 2:
        return np.full(table.shape[1:], np.nan), np.full(table.shape[1:], np.nan)
    means = table[_draws(len(table))].mean(axis=1)
    tail = 100 * (1 - rules()["confiance"]) / 2
    return np.percentile(means, tail, axis=0), np.percentile(means, 100 - tail, axis=0)


def compare(first: pd.Series, second: pd.Series) -> Comparison:
    """Compare deux variantes graine par graine (séries indexées par la graine)."""
    if set(first.index) != set(second.index):
        raise ValueError("les deux variantes n'ont pas vécu les mêmes tirages")
    gap = (first - second.loc[first.index]).dropna().to_numpy(float, copy=True)
    if len(gap) < 2:
        raise ValueError("il faut au moins deux tirages communs")
    gap[np.abs(gap) < NEGLIGIBLE] = 0.0
    low, high = mean_interval(gap)
    moved = gap[gap != 0]
    p, rank_effect = 1.0, 0.0
    if len(moved):
        p = float(stats.wilcoxon(moved).pvalue)
        ranks = stats.rankdata(np.abs(moved))
        rank_effect = float((ranks[moved > 0].sum() - ranks[moved < 0].sum()) / ranks.sum())
    spread, mean = float(gap.std(ddof=1)), float(gap.mean())
    effect = mean / spread if spread > NEGLIGIBLE else float(np.sign(mean) * np.inf if mean else 0.0)
    return Comparison(len(gap), mean, float(low), float(high), p, effect, rank_effect,
                      int((gap < 0).sum()), int((gap > 0).sum()))  # fmt: skip


def holm(p_values: Sequence[float]) -> list[float]:
    """Correction de Holm : la plus petite valeur p est multipliée par le nombre de tests, etc."""
    count, corrected, previous = len(p_values), [0.0] * len(p_values), 0.0
    for rank, index in enumerate(np.argsort(p_values, kind="stable")):
        previous = max(previous, min(1.0, (count - rank) * p_values[index]))
        corrected[index] = previous
    return corrected


def correct_family(family: dict[str, Comparison]) -> dict[str, Comparison]:
    """Corrige ensemble toutes les comparaisons présentées ensemble."""
    corrected = holm([c.p for c in family.values()])
    return {name: replace(c, p_holm=p) for (name, c), p in zip(family.items(), corrected, strict=True)}
