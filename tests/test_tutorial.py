"""Tutoriel : commandes réelles, missions faisables, textes complets (A4)."""

from __future__ import annotations

import importlib.util

import pytest

from sunshare.api import results
from sunshare.api.session import Session
from sunshare.core.config import ROOT, load_settings

TUTORIAL = results.tutorial()


def done(rule: dict, facts: dict) -> bool:
    """Même règle que frontend/src/tutorial/Tutorial.tsx : chaque fait est entre ses bornes."""
    return all(b.get("min", -1e9) <= facts[k] <= b.get("max", 1e9) for k, b in rule.items())


def test_every_command_exists():
    spec = importlib.util.spec_from_file_location("tasks", ROOT / "tools" / "tasks.py")
    tasks = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tasks)
    assert {c["commande"] for c in TUTORIAL["commandes"]} <= set(tasks.COMMANDS)
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert all(f" {c['commande']}" in makefile for c in TUTORIAL["commandes"])


def test_the_tour_has_about_ten_short_steps():
    assert 9 <= len(TUTORIAL["visite"]) <= 13
    for step in TUTORIAL["visite"]:
        sentences = [s for s in step["texte"].replace("…", "").split(".") if s.strip()]
        assert len(sentences) <= 2 and step["cible"] and step["titre"]


@pytest.mark.parametrize(
    "mission", [m for m in TUTORIAL["missions"] if "solution" in m], ids=lambda m: m["cle"]
)
def test_every_mission_can_be_done_and_is_not_already_done(mission):
    """La solution valide la mission ; le quartier de départ, joué sans rien faire, ne la valide pas."""
    solution, session = mission["solution"], Session()
    session.start(solution["configuration"], solution["scenario"], overrides=solution.get("overrides"))
    if "coupe" in solution:
        session.goto(solution["coupe"])
        session.intervene("fail_busiest")
    assert done(mission["valide"], session.goto(solution["jusqua"])["facts"])
    idle = Session()
    idle.start(mission["lance"]["configuration"], mission["lance"]["scenario"])
    assert not done(mission["valide"], idle.goto(6.75)["facts"])


def test_experiments_are_valid_days():
    for item in TUTORIAL["experiences"]:
        launch = item["lance"]
        load_settings(launch["configuration"], launch["scenario"], overrides=launch["overrides"])
        load_settings(launch["compare"], launch["scenario"])
        assert item["question"].endswith("?") and item["observer"] and item["explication"]


def test_a_setting_can_touch_only_the_first_neighborhood():
    """Expérience « 20 % de messages perdus » : le quartier de droite, lui, reçoit tout."""
    session = Session()
    session.start(
        "C6",
        "journee_ete_ensoleillee",
        overrides={"network": {"loss_probability": 0.2}},
        compare="C6",
        alone=True,
    )
    session.goto(12)
    assert session.model.bus.stats.lost > 0 == session.other.bus.stats.lost
