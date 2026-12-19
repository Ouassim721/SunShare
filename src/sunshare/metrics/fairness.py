"""Indicateurs d'équité (P4 ; D4).

Indice de Gini [formule] : pour des valeurs triées x_1 <= ... <= x_n,
    G = (2 x somme_i i x_i) / (n x somme_i x_i) - (n + 1) / n
0 = tout le monde paie pareil ; 1 = une seule personne paie tout.

Quel montant comparer ? Trois lectures, toutes publiées :
- `gini_effort` (indicateur principal) : inégalité ENTRE CATÉGORIES de la part du revenu consacrée à
  l'électricité (taux d'effort, mesure usuelle de la précarité énergétique). C'est le Gini des trois
  barres affichées à l'écran, pondérées par le nombre de foyers ;
- `gini_factures` : Gini des factures brutes, foyer par foyer. ATTENTION, il est trompeur : les foyers
  modestes consomment peu et ont déjà les plus petites factures ; les aider AUGMENTE cet indice ;
- `gini_cout_kwh` : Gini du coût net de chaque kWh consommé.
Les factures négatives sont ramenées à 0 (le Gini n'est défini que pour des valeurs positives).
"""

from __future__ import annotations

import numpy as np

from sunshare.metrics.recorder import Recorder


def gini(values: np.ndarray) -> float:
    """Indice de Gini de valeurs positives (les valeurs négatives sont ramenées à 0)."""
    x = np.sort(np.clip(np.asarray(values, dtype=float), 0, None))
    n, total = len(x), x.sum()
    if n == 0 or total <= 0:
        return 0.0
    ranks = np.arange(1, n + 1)
    return float(2 * (ranks * x).sum() / (n * total) - (n + 1) / n)


def live_effort(model) -> dict[str, float]:
    """Taux d'effort par catégorie (% du revenu), facture en cours rapportée au temps écoulé."""
    days = max((model.t + 1) / model.clock.steps_per_day, 1e-9)
    effort: dict[str, list[float]] = {}
    for house in model.buildings:
        if house.spec.is_household:
            share = 100 * max(house.ledger.bill, 0.0) / days / (house.spec.income_dh / 30)
            effort.setdefault(house.spec.income, []).append(share)
    result = {name: float(np.mean(effort[name])) for name in ("modeste", "moyen", "aise") if name in effort}
    everyone = np.concatenate([np.full(len(effort[name]), value) for name, value in result.items()])
    return result | {"gini": gini(everyone)}


def fairness_metrics(rec: Recorder) -> dict[str, float]:
    """Factures par catégorie de revenu, Gini, énergie solidaire, gain des producteurs."""
    model = rec.model
    days = max(model.t / model.clock.steps_per_day, 1e-9)
    houses = [h for h in model.buildings if h.spec.is_household]
    bills = np.array([h.ledger.bill for h in houses]) / days
    loads = np.array([rec.flows["load"][:, h.index].sum() for h in houses]) / days
    unit_cost = bills / np.maximum(loads, 1e-9)
    income = np.array([h.spec.income for h in houses])
    priority = np.array([h.spec.priority for h in houses])
    producer = np.array([h.spec.pv_kwp > 0 for h in houses])
    daily_income = np.array([h.spec.income_dh for h in houses]) / 30
    solidarity = [t for t in rec.trades if t.kind in ("don", "social", "batterie_solidaire")]
    priority_ids = {h.id for h in houses if h.spec.priority}
    without_pv = {h.id for h in houses if h.spec.pv_kwp == 0}
    bought = [t for t in rec.trades if t.buyer in without_pv]
    effort = np.clip(bills, 0, None) / daily_income
    between = np.zeros(len(houses))  # chaque foyer remplacé par la moyenne de sa catégorie
    for category in set(income):
        between[income == category] = effort[income == category].mean()
    result = {
        "gini_effort": gini(between),
        "gini_cout_kwh": gini(unit_cost),
        "gini_factures": gini(bills),
        "facture_moyenne_dh_j": float(bills.mean()),
        "facture_prioritaires_dh_j": float(bills[priority].mean()) if priority.any() else 0.0,
        "cout_kwh_prioritaires": float(bills[priority].sum() / loads[priority].sum())
        if priority.any()
        else 0.0,
        "cout_kwh_producteurs": float(bills[producer].sum() / loads[producer].sum())
        if producer.any()
        else 0.0,
        "facture_producteurs_dh_j": float(bills[producer].mean()) if producer.any() else 0.0,
        "effort_prioritaires_pct": float(100 * (bills / daily_income)[priority].mean())
        if priority.any()
        else 0.0,
        "energie_solidaire_kwh": sum(t.kwh for t in solidarity if t.buyer in priority_ids) / days,
        "solaire_recu_sans_panneaux_pct": 100
        * sum(t.kwh for t in bought)
        / max(loads[~producer].sum() * days, 1e-9),
    }
    for category in ("modeste", "moyen", "aise"):
        mask = income == category
        result[f"effort_{category}_pct"] = float(100 * effort[mask].mean()) if mask.any() else 0.0
        result[f"facture_{category}_dh_j"] = float(bills[mask].mean()) if mask.any() else 0.0
        result[f"cout_kwh_{category}"] = float(bills[mask].sum() / loads[mask].sum()) if mask.any() else 0.0
    return result
