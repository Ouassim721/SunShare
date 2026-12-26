"""Vie privée : masques exacts, attaque mesurée, bruit et garantie (A13)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from sunshare.core.config import load_settings
from sunshare.core.engine import NeighborhoodEngine, simulate
from sunshare.metrics.summary import summarize
from sunshare.privacy.attacker import Eavesdropper, attack, busy, ranking_score
from sunshare.privacy.defenses import clip_and_noise, epsilon, mask, round_down, unmask

SUMMER = "journee_ete_ensoleillee"


def test_masks_cancel_only_when_everybody_answers():
    members = ["a", "b", "c", "d"]
    values = {m: [0.25 * k, 1.5 - k, 0.0] for k, m in enumerate(members)}
    hidden = {m: mask(values[m], m, members, seed=1, step=3) for m in members}
    assert unmask(list(hidden.values())) == pytest.approx(np.sum(list(values.values()), axis=0))
    alone, incomplete = unmask([hidden["a"]]), unmask([hidden[m] for m in "abc"])
    assert np.abs(alone).min() > 1e3 and np.abs(incomplete).min() > 1e3  # du bruit, pas une quantité


def test_masks_change_at_every_step():
    first, second = (mask([1.0], "a", ["a", "b"], 1, step) for step in (0, 1))
    assert first != second


def test_the_order_book_never_sees_a_house():
    """Ordres regroupés : aucun message d'une maison au carnet ne porte de quantité lisible, ni son engagement."""
    model = NeighborhoodEngine(load_settings("C6", SUMMER, overrides={"privacy": {"street_orders": True}}))
    houses, sent = {h.id for h in model.buildings}, []
    send = model.bus.send
    model.bus.send = lambda m: (sent.append(m), send(m))
    model.run()
    market = [m for m in sent if m.sender in houses and str(m.ontology) == "marche"]
    assert market and all("kwh" not in m.content for m in market)
    assert any("masque" in m.content for m in market)


def test_grouping_costs_almost_nothing_and_keeps_the_physics():
    usual, grouped = (
        summarize(simulate("C6", SUMMER, privacy={"street_orders": on})) for on in (False, True)
    )
    assert grouped["cout_total_dh_j"] == pytest.approx(usual["cout_total_dh_j"], rel=0.05)
    assert grouped["confort_respecte_pct"] == 100
    assert grouped["energie_perdue_kwh"] == pytest.approx(usual["energie_perdue_kwh"], abs=2)


def test_a_cheater_is_still_excluded_when_orders_are_grouped():
    model = simulate("C6", "tricheurs", privacy={"street_orders": True})
    assert set(model.cheaters) & set(model.trust.first_exclusion)


def test_a_lost_order_silences_the_street_but_not_the_houses():
    noisy = simulate(
        "C6", SUMMER, privacy={"street_orders": True}, network={"loss_probability": 0.3, "retries": 0}
    )
    assert summarize(noisy)["confort_respecte_pct"] == 100


def test_rounding_never_promises_more():
    assert round_down(0.74, 0.25) == pytest.approx(0.5) and round_down(0.75, 0.25) == pytest.approx(0.75)
    assert round_down(0.7, 0.0) == 0.7


def test_the_attacker_reads_telemetry_and_guesses_from_orders():
    """Un seul jour suffit à voir l'ordre : horloge < ordres du marché < télémesure centrale."""
    errors = {}
    for code in ("C3R", "C6"):
        spy = Eavesdropper(NeighborhoodEngine(load_settings(code, SUMMER))).run()
        steps, load = spy.model.total_steps, spy.truth()
        houses, active = np.repeat(np.arange(len(load) // steps), steps), busy(load, steps)
        heard = attack(np.column_stack([spy.public(), spy.heard()]), load, active, houses)
        errors[code] = heard["erreur"].mean()
        errors["horloge"] = attack(spy.public(), load, active, houses)["erreur"].mean()
    assert errors["C3R"] < errors["C6"] < errors["horloge"]


def test_listening_changes_nothing():
    usual = summarize(simulate("C6", SUMMER))
    spied = summarize(Eavesdropper(NeighborhoodEngine(load_settings("C6", SUMMER))).run().model)
    assert spied == pytest.approx(usual, nan_ok=True)


def test_ranking_score():
    truth = np.array([False, False, True, True])
    assert ranking_score(np.array([0.1, 0.2, 0.8, 0.9]), truth) == 100
    assert ranking_score(np.array([0.9, 0.8, 0.2, 0.1]), truth) == 0


def test_updates_are_bounded_before_noise():
    rng = np.random.default_rng(0)
    assert np.linalg.norm(clip_and_noise(np.full(100, 3.0), 1.0, 0.0, rng)) == pytest.approx(1.0)
    small = np.full(4, 0.1)
    assert clip_and_noise(small, 1.0, 0.0, rng) == pytest.approx(small)


def test_epsilon_follows_the_noise():
    """Sans bruit, aucune garantie ; la formule est le minimum de la composition de Rényi sur l'ordre."""
    assert epsilon(0.0, 20, 1e-3) == math.inf
    assert epsilon(1.0, 20, 1e-3) > epsilon(2.0, 20, 1e-3) > epsilon(2.0, 10, 1e-3)
    orders = np.linspace(1.0001, 50, 200_000)
    searched = (orders * 2 * 20 / 4 + math.log(1e3) / (orders - 1)).min()
    assert epsilon(2.0, 20, 1e-3) == pytest.approx(searched, rel=1e-3)
