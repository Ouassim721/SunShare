"""Preuves et ablation : phrases fidèles aux données, valeur de Shapley exacte (A1, A9)."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from sunshare.core.config import RESULTS_DIR, load_settings
from sunshare.core.engine import simulate
from sunshare.experiments import ablation, evidence
from sunshare.experiments.evidence import (
    _curves,
    build,
    degradation_sentence,
    finish,
    read_plan,
    verdict_table,
)
from sunshare.experiments.objectives import Campaign
from sunshare.metrics.summary import summarize

SUMMER = "journee_ete_ensoleillee"
COST = "cout_total_dh_j"


class Unfavourable(Campaign):
    """Les vrais résultats, sauf que SunShare y coûte toujours 50 DH de plus que chacun."""

    def series(self, experience, scenario, variant, key):
        values = super().series(experience, scenario, variant, key)
        if key == COST and variant.startswith("C6"):
            others = [
                super(Unfavourable, self).series("concurrents", scenario, c, key) for c in ("C1", "C2", "C3R")
            ]
            return pd.concat(others, axis=1).max(axis=1) + 50
        return values


def test_unfavourable_results_give_unfavourable_sentences():
    """A1 : si les données disent que SunShare perd, la page dit que SunShare perd."""
    facts = build(Unfavourable(), read_plan())
    for day in facts["journees"]:
        assert "SunShare coûte plus cher que l'IA centralisée" in day["phrase"]
        assert all("coût total du quartier" in line["phrase"] for line in day["concurrents"])
    assert any("coût total du quartier : SunShare" in text for text in facts["pertes"])
    assert "cooperation" not in {c["cle"] for c in facts["causes"]}  # plus de gain, donc plus d'explication


def test_no_case_claims_a_win_when_the_interval_contains_zero():
    rows = verdict_table(Campaign(), read_plan())
    cases = [case for row in rows for case in row["cases"].values()]
    assert {c["verdict"] for c in cases} == {"gagne", "perd", "égalité"}
    for case in cases:
        low, high = case["intervalle"]
        assert case["verdict"] == "égalité" or not low <= 0 <= high


def test_at_least_one_defeat_is_always_visible():
    facts = build(Campaign(), read_plan())
    assert any("perd" in text or "parle beaucoup" in text for text in facts["pertes"])


def test_criteria_are_ordered_and_justified():
    plan = read_plan()
    assert "vital" in plan["criteres"][0]["cle"] and "messages" in plan["criteres"][-1]["cle"]
    assert all(len(rule["pourquoi"]) > 20 for rule in plan["criteres"])


def test_cumulative_cost_ends_at_the_published_cost():
    """La courbe finit au coût du réseau et de l'usure ; le coût publié en retire l'énergie restée en batterie."""
    kw, spent = _curves(("C6", SUMMER, 1, {}))
    result = summarize(simulate("C6", SUMMER, simulation={"seed": 1}))
    assert len(kw) == len(spent) == 96
    assert spent[-1] == pytest.approx(result["cout_reseau_dh_j"] + result["usure_dh_j"], abs=0.01)


def test_degradation_sentences_group_neighbouring_points():
    text = degradation_sentence("messages_vital", [0, 5, 20, 40], ["égalité", "égalité", "gagne", "perd"])
    assert (
        "De 0 à 5" in text
        and "à 20" in text
        and "à 40\u00a0% de messages perdus, SunShare résiste moins bien" in text
    )
    assert "tous les points" in degradation_sentence("panne_cout", [7, 9], ["gagne", "gagne"])


def game(worth) -> dict:
    return {team: np.array([worth(team)], dtype=float) for team in ablation.teams(["a", "b", "c"])}


def test_shapley_on_games_whose_answer_is_known():
    bricks = ["a", "b", "c"]
    # Somme simple : chacun garde ce qu'il apporte, et une brique inutile reçoit zéro.
    parts = ablation.shapley(game(lambda s: 3 * ("a" in s) + 1 * ("b" in s)), bricks)
    assert [round(float(parts[b][0]), 9) for b in bricks] == [3, 1, 0]
    # Le gant gauche (a) et deux gants droits : 2/3, 1/6, 1/6 (exemple classique).
    parts = ablation.shapley(game(lambda s: float("a" in s and len(s) > 1)), bricks)
    assert [float(parts[b][0]) for b in bricks] == pytest.approx([2 / 3, 1 / 6, 1 / 6])


def test_parts_add_up_to_the_whole_gap():
    """A9 : la somme des contributions est l'écart entre « aucune brique » et « toutes »."""
    facts = json.loads((RESULTS_DIR / "ablation" / "ablation.json").read_text(encoding="utf-8"))
    assert len(facts["lignes"]) == 8
    for line in facts["lignes"]:
        assert sum(p["part"] for p in line["parts"]) == pytest.approx(line["avec"] - line["sans"], abs=0.001)


def test_a_useless_or_harmful_brick_is_named():
    plan = {"scenarios": ["s"], "briques": {b: {"nom": b} for b in "ab"}, "tirages": 8, "seeds": 8,
            "indicateurs": {"k": {"nom": "K", "unite": "", "digits": 1}}}  # fmt: skip
    noise = np.random.default_rng(0).normal(0, 0.01, 8)
    worth = {"aucune": 10, "a": 5, "b": 12, "a+b": 7}
    runs = pd.DataFrame([{"scenario": "s", "variante": v, "graine": g, "k": w + noise[g] * len(v)}
                         for v, w in worth.items() for g in range(8)])  # fmt: skip
    parts = {p["brique"]: p["verdict"] for p in ablation.analyse(runs, plan)["lignes"][0]["parts"]}
    assert parts == {"a": "utile", "b": "nuisible"}


def test_no_brick_is_the_simple_rules_neighborhood():
    """Toutes les briques éteintes, SunShare redevient C2 : la cascade part d'un quartier connu."""
    jobs = {j.variant: j for j in ablation.make_jobs(ablation.read_plan()) if j.scenario == SUMMER}
    assert len(jobs) == 32 and not jobs["echanges+coordination+batterie+commune+prevision"].overrides
    bare = summarize(simulate("C6", SUMMER, **jobs["aucune"].overrides))
    assert bare[COST] == pytest.approx(summarize(simulate("C2", SUMMER))[COST])
    assert load_settings("C6", SUMMER).market.mechanism == "enchere"


def test_the_published_file_matches_the_campaign():
    """evidence.json n'est pas en retard sur la campagne."""
    facts = json.loads((evidence.FOLDER / "evidence.json").read_text(encoding="utf-8"))
    fresh = build(Campaign(), read_plan())
    assert facts["criteres"] == json.loads(json.dumps(fresh["criteres"]))
    fresh |= {k: facts[k] for k in ("courbes", "degradation")}
    assert facts["pertes"] == finish(fresh)["pertes"]
    assert len(facts["courbes"]) == 5 and len(facts["degradation"]) == 3
