"""Verdict des objectifs D1 à D9, calculé à partir de la campagne (§2.3 et §9.2).

    python -m sunshare.experiments.objectives    ->  experiments/results/campaign/objectifs.json

Chaque variante est simulée sur les MÊMES graines (même météo, mêmes habitudes). On peut donc comparer
graine par graine. Un avantage est ÉTABLI si l'intervalle de confiance à 95 % de l'écart exclut zéro et si le
test de Wilcoxon, corrigé pour l'ensemble des tests de ce module (Holm), est sous 5 % (statistics.py, ADR-019).
"""

from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from sunshare.core.config import RESULTS_DIR
from sunshare.experiments.statistics import WIN, Comparison, compare, correct_family

CAMPAIGN = RESULTS_DIR / "campaign"
SUMMER, WINTER = "journee_ete_ensoleillee", "journee_hiver_nuageuse"
REACHED, PARTIAL, MISSED = "atteint", "partiellement atteint", "non atteint"


def fr(value: float, digits: int = 0) -> str:
    """Nombre à la française ; jamais de « -0 »."""
    exact = Decimal(repr(float(value))).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)  # 1,125 -> 1,13
    text = f"{exact:,.{digits}f}".replace(",", "\u202f").replace(".", ",")
    return text.lstrip("-") if not any(c in "123456789" for c in text) else text.replace("-", "−")


class Campaign:
    """Lecture des résultats : moyennes, écarts-types et duels graine par graine."""

    def __init__(self) -> None:
        self.runs = (
            pd.read_csv(CAMPAIGN / "runs.csv").set_index(["experience", "scenario", "variante"]).sort_index()
        )

    def series(self, experience: str, scenario: str, variant: str, key: str) -> pd.Series:
        """Une valeur par graine ; erreur claire si la variante ou l'indicateur n'existe pas."""
        part = self.runs.loc[(experience, scenario, variant)]
        values = part.set_index("graine")[key]
        if values.isna().all():
            raise KeyError(f"{key} n'est pas mesuré dans {experience}/{scenario}/{variant}")
        return values

    def scenarios(self, experience: str) -> list[str]:
        """Scénarios d'une expérience."""
        return list(self.runs.loc[experience].index.unique(level="scenario"))

    def compare(self, experience: str, scenario: str, first: str, second: str, key: str) -> Comparison:
        """Écart apparié entre deux variantes."""
        return compare(*(self.series(experience, scenario, v, key) for v in (first, second)))

    def mean(self, *where: str) -> float:
        return float(self.series(*where).mean())

    def show(self, *where: str, digits: int = 0) -> str:
        """« moyenne ± écart-type »."""
        values = self.series(*where)
        return f"{fr(values.mean(), digits)} ± {fr(values.std(), digits)}"

    def wins(
        self, experience: str, scenario: str, better: str, other: str, key: str, low: bool = True
    ) -> tuple[int, int]:
        """Nombre de graines où `better` l'emporte sur `other` (plus petit si `low`), et nombre de graines."""
        gap = self.series(experience, scenario, better, key) - self.series(experience, scenario, other, key)
        return int(((gap < -1e-9) if low else (gap > 1e-9)).sum()), len(gap)

    def duel(self, *args, **kwargs) -> str:
        won, total = self.wins(*args, **kwargs)
        return f"{won} tirages sur {total}"


_SOLIDARITY, _HUMANS = ("Les trois (C6)", "Sans solidarité"), "adhesion_humaine"
# Avantages à établir pour chaque objectif : (expérience, scénario, solution, référence, indicateur, petit = mieux).
# D5 compare des modèles et non des tirages ; D8 exige 100 % des besoins vitaux au pire tirage.
TESTS: dict[str, list[tuple[str, str, str, str, str, bool]]] = {
    "D1": [("configurations", s, "C6", "C1", "autoconsommation_pct", False) for s in (SUMMER, WINTER)],
    "D2": [("configurations", s, "C6", "C1", peak, True)
           for s in (SUMMER, WINTER) for peak in ("pointe_soir_kw", "pointe_jour_kw")],
    "D3": [("effet_rebond", "effet_rebond_22h", "C6", "C4", "surcharge_h", True)],
    "D4": [("solidarite", q, *_SOLIDARITY, "gini_effort", True) for q in ("quartier_inegal", "histoire_soutenance")]
    + [("solidarite", "quartier_inegal", "Les trois (C6)", "Statu quo (C1)", "facture_producteurs_dh_j", True)],
    "D6": [("triche", "tricheurs", "Avec réputation", "Sans réputation", "pertes_triche_dh_j", True)],
    "D7": [("batteries", f"usure_batteries ({season})", "B3 Q-Learning", rule, "cout_total_dh_j", True)
           for season in ("ete", "hiver") for rule in ("B0 immédiate", "B1 tarif", "B2 prévision")],
    "D9": [("humains", _HUMANS, "Agents", f"Humains {p} %", "facture_moyenne_dh_j", True) for p in (0, 30, 60)],
}  # fmt: skip


def verdicts(c: Campaign) -> list[dict]:
    """Une ligne par objectif : verdict (règle écrite dans le code) et preuve chiffrée."""

    tests = {test: c.compare(*test[:5]) for tests in TESTS.values() for test in tests}
    results = correct_family({"|".join(map(str, test)): result for test, result in tests.items()})

    def shown(code: str) -> list[bool]:
        """Les avantages prévus pour cet objectif sont-ils établis, un par un ?"""
        return [
            results["|".join(map(str, test))].verdict(low_is_better=test[5]) == WIN for test in TESTS[code]
        ]

    rows = []

    def add(code: str, goal: str, verdict: str, proof: str) -> None:
        rows.append({"code": code, "goal": goal, "verdict": verdict, "proof": proof})

    use = "autoconsommation_pct"
    add("D1", "Le partage augmente l'usage local du soleil", REACHED if all(shown("D1")) else PARTIAL,
        f"Soleil utilisé sur place en été : {fr(c.mean('configurations', SUMMER, 'C1', use))} % (C1) "
        f"→ {fr(c.mean('configurations', SUMMER, 'C6', use))} % (C6) ; en hiver : "
        f"{fr(c.mean('configurations', WINTER, 'C1', use))} → {fr(c.mean('configurations', WINTER, 'C6', use))} %. "
        f"Mieux que C1 dans {c.duel('configurations', SUMMER, 'C6', 'C1', use, low=False)}.")  # fmt: skip

    peak, whole_day = "pointe_soir_kw", "pointe_jour_kw"
    add("D2", "Batteries et usages décalés aplatissent la pointe du soir", REACHED if all(shown("D2")) else PARTIAL,
        f"Pointe du soir en été : {fr(c.mean('configurations', SUMMER, 'C1', peak), 1)} → "
        f"{fr(c.mean('configurations', SUMMER, 'C6', peak), 1)} kW ; en hiver : "
        f"{fr(c.mean('configurations', WINTER, 'C1', peak), 1)} → "
        f"{fr(c.mean('configurations', WINTER, 'C6', peak), 1)} kW. Pointe sur 24 h : "
        f"{fr(c.mean('configurations', SUMMER, 'C1', whole_day), 1)} → {fr(c.mean('configurations', SUMMER, 'C6', whole_day), 1)} kW en été, "
        f"{fr(c.mean('configurations', WINTER, 'C1', whole_day), 1)} → {fr(c.mean('configurations', WINTER, 'C6', whole_day), 1)} kW en hiver.")  # fmt: skip

    rebound, over = "effet_rebond_22h", "surcharge_h"
    clean = c.series("effet_rebond", rebound, "C6", over).max() == 0
    add("D3", "La coordination supprime les surcharges du transformateur", REACHED if clean and all(shown("D3")) else PARTIAL,
        f"Soirée d'été avec beaucoup de voitures électriques, surcharge : {fr(c.mean('effet_rebond', rebound, 'C4', over), 2)} h par jour avec un partage naïf (C4), "
        f"{fr(c.mean('effet_rebond', rebound, 'C6', over), 2)} h avec la coordination (C6).")  # fmt: skip

    poor, off, on = "quartier_inegal", "Sans solidarité", "Les trois (C6)"
    demo, gini, effort = "histoire_soutenance", "gini_effort", "effort_modeste_pct"
    somewhere = any(
        c.mean("solidarite", q, on, gini) < c.mean("solidarite", q, off, gini) for q in (poor, demo)
    )
    add("D4", "La solidarité réduit les inégalités sans ruiner les producteurs",
        REACHED if all(shown("D4")) else PARTIAL if somewhere else MISSED,
        f"Quartier inégal : Gini de l'effort {fr(c.mean('solidarite', poor, off, gini), 2)} → "
        f"{fr(c.mean('solidarite', poor, on, gini), 2)} (baisse dans {c.duel('solidarite', poor, on, off, gini)}) ; "
        f"effort des foyers modestes {fr(c.mean('solidarite', poor, off, effort), 1)} → "
        f"{fr(c.mean('solidarite', poor, on, effort), 1)} % du revenu. Quartier de la démo : Gini "
        f"{fr(c.mean('solidarite', demo, off, gini), 3)} → {fr(c.mean('solidarite', demo, on, gini), 3)} "
        f"(baisse dans {c.duel('solidarite', demo, on, off, gini)}), effort des modestes "
        f"{fr(c.mean('solidarite', demo, off, effort), 1)} → {fr(c.mean('solidarite', demo, on, effort), 1)} %.")  # fmt: skip

    scores = pd.read_csv(RESULTS_DIR / "forecasting" / "scores.csv").set_index("methode")["mae_24h_pct"]
    fed, central = scores["Réseau fédéré (synchrone)"], scores["Réseau centralisé"]
    add("D5", "Le fédéré prédit presque aussi bien que le centralisé", REACHED if fed - central < 1 else PARTIAL,
        f"Erreur à 24 h : {fr(fed, 1)} % en fédéré, {fr(central, 1)} % en centralisé, "
        f"{fr(scores['Réseau local'], 1)} % chacun pour soi. Aucun octet de courbe ne sort des maisons.")  # fmt: skip

    loss = "pertes_triche_dh_j"
    before, after = (c.mean("triche", "tricheurs", v, loss) for v in ("Sans réputation", "Avec réputation"))
    add("D6", "La réputation neutralise les tricheurs", REACHED if after < 0.05 * before and all(shown("D6")) else PARTIAL,
        f"Pertes des voisins honnêtes : {fr(before, 1)} → {fr(after, 1)} DH par jour.")  # fmt: skip

    cost, hot, cold = "cout_total_dh_j", "usure_batteries (ete)", "usure_batteries (hiver)"
    learned = "B3 Q-Learning"
    add("D7", "La politique de batterie apprise bat les règles simples", REACHED if all(shown("D7")) else PARTIAL,
        f"Été : {fr(c.mean('batteries', hot, learned, cost), 1)} DH par jour contre "
        f"{fr(c.mean('batteries', hot, 'B1 tarif', cost), 1)} pour la meilleure règle (B1), gagnant dans "
        f"{c.duel('batteries', hot, learned, 'B1 tarif', cost)}. Hiver : "
        f"{fr(c.mean('batteries', cold, learned, cost), 1)} contre {fr(c.mean('batteries', cold, 'B1 tarif', cost), 1)}, "
        f"gagnant dans {c.duel('batteries', cold, learned, 'B1 tarif', cost)}.")  # fmt: skip

    night, vital = "blackout_soir", "vital_servi_pct"
    p2p = c.series("blackout", night, "C6, serveur en panne", vital).min()
    server = c.mean("blackout", night, "C3, serveur en panne", vital)
    add("D8", "Pendant un blackout, le pair à pair garde les charges vitales", REACHED if p2p > 99.9 else PARTIAL,
        f"Serveur central en panne : {fr(p2p)} % des besoins vitaux servis en pair à pair (pire tirage), "
        f"{fr(server, 1)} % en centralisé.")  # fmt: skip

    life, bill = "adhesion_humaine", "facture_moyenne_dh_j"
    people = [f"Humains {p} %" for p in (0, 30, 60, 100)]
    means = {v: c.mean("humains", life, v, bill) for v in (*people, "Agents")}
    add("D9", "Les agents font mieux que des foyers gérés à la main", REACHED if all(shown("D9")) else PARTIAL,
        f"Facture moyenne : {fr(means['Humains 0 %'], 2)} DH par jour sans conseil, "
        f"{fr(means['Humains 60 %'], 2)} si 60 % des conseils sont suivis, {fr(means['Agents'], 2)} avec les agents "
        f"(humains suivant tout : {fr(means['Humains 100 %'], 2)}).")  # fmt: skip
    return rows


def main() -> None:
    rows = verdicts(Campaign())
    (CAMPAIGN / "objectifs.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    for row in rows:
        print(f"{row['code']} {row['verdict']:<22} {row['proof']}")


if __name__ == "__main__":
    main()
