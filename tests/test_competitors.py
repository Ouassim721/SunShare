"""Concurrents de SunShare (A2) : comparaison à armes égales, sans connaissance de l'avenir (ADR-018)."""

from __future__ import annotations

import numpy as np
import pytest

from sunshare.core.config import load_settings
from sunshare.core.engine import NeighborhoodEngine, simulate
from sunshare.experiments.campaigns import read_plan
from sunshare.experiments.verifications import Trial, play
from sunshare.metrics.summary import summarize

SUMMER, WINTER = "journee_ete_ensoleillee", "journee_hiver_nuageuse"
NOW = 22  # 12 h 30 : au milieu d'une heure, pour attraper aussi une fuite à l'intérieur de l'heure


def decisions_until_now(configuration: str, other_future: bool) -> tuple[dict, dict]:
    """Flux exécutés avant NOW et créneaux prévus à cet instant, avec ou sans un autre avenir."""
    model = NeighborhoodEngine(load_settings(configuration, SUMMER))
    if other_future:  # le bulletin météo du matin, lui, est déjà publié : il ne change pas
        model.base_kw[:, NOW:] *= 1.8
        model.pv_kw[:, NOW:] *= 0.3
        assert np.shares_memory(model.base_kw, model.history_kw)
    while model.t < NOW:
        model.step()
    plans = {t.id: list(t.plan) for h in model.buildings for t in h.tasks}
    return {k: v[:NOW].copy() for k, v in model.recorder.flows.items()}, plans


@pytest.mark.parametrize("configuration", ["C2I", "C3R", "C6"])
def test_the_future_changes_no_past_decision(configuration):
    """Non-clairvoyance : une autre après-midi ne change rien à ce qui est décidé avant 12 h 30."""
    (flows, plans), (other_flows, other_plans) = (
        decisions_until_now(configuration, changed) for changed in (False, True)
    )
    for name in flows:
        np.testing.assert_array_equal(flows[name], other_flows[name], err_msg=name)
    assert plans == other_plans


def test_the_theoretical_limit_does_know_the_future():
    """Contrôle du test précédent : il détecte bien C3, qui connaît la journée."""
    (flows, plans), (other_flows, other_plans) = (decisions_until_now("C3", c) for c in (False, True))
    assert plans != other_plans or any((flows[k] != other_flows[k]).any() for k in flows)


@pytest.mark.parametrize("configuration", ["C1", "C2I", "C3R", "C3"])
def test_every_competitor_lives_the_same_day(configuration):
    """Même graine : même soleil, même consommation, mêmes besoins d'appareils, même bulletin météo."""
    ours, theirs = (NeighborhoodEngine(load_settings(c, SUMMER)) for c in ("C6", configuration))
    np.testing.assert_array_equal(ours.history_kw, theirs.history_kw)
    for a, b in zip(ours.specs, theirs.specs, strict=True):
        assert a.id == b.id and a.appliances == b.appliances
    if configuration != "C3":
        np.testing.assert_array_equal(ours.forecaster.pv_forecast_kw, theirs.forecaster.pv_forecast_kw)


def test_isolated_houses_share_nothing(run):
    """C2I : ni message, ni échange, ni batterie commune, ni aide."""
    model = run("C2I", SUMMER)
    assert model.bus.stats.total == 0 and not model.recorder.trades
    assert model.community_battery is None and not model.desk.tools
    nets = model.forecaster.nets
    homes = [i for i, s in enumerate(model.specs) if s.is_household]
    assert not np.array_equal(nets[homes[0]].weights[0], nets[homes[1]].weights[0])  # un modèle par foyer
    school = next(i for i, s in enumerate(model.specs) if s.kind == "ecole")
    assert not nets[school].weights[2].any()  # sans données d'apprentissage : seulement son habitude


def test_only_forecast_errors_separate_the_two_centralised_versions():
    """Avec une prévision parfaite, l'IA centralisée réaliste retrouve le coût de la limite théorique."""
    limit = summarize(simulate("C3", SUMMER))["cout_total_dh_j"]
    perfect = summarize(simulate("C3R", SUMMER, forecasting={"method": "parfait"}))["cout_total_dh_j"]
    assert perfect == pytest.approx(limit, rel=0.02)


def test_the_realistic_centre_sees_raw_data_and_respects_comfort(metrics):
    for scenario in (SUMMER, WINTER):
        result = metrics("C3R", scenario)
        assert result["donnees_brutes_ko"] > 0
        assert result["confort_respecte_pct"] == 100
        assert result["surcharge_h"] == 0


def test_batteries_are_not_emptied_to_look_cheaper(run):
    """En fin de journée, l'IA centralisée rend les batteries à peu près comme elle les a trouvées."""
    batteries = [a.battery for a in run("C3R", SUMMER).trading_agents if a.battery]
    assert sum(b.energy_kwh for b in batteries) > 0.95 * sum(b.start_kwh for b in batteries)


@pytest.mark.parametrize("hour", [7, 12])
def test_the_busiest_node_can_fail_in_both_architectures(hour):
    """Pannes symétriques : l'agrégateur en C3R, le carnet d'ordres en C6. Les usages sont toujours rendus."""
    central = simulate("C3R", SUMMER, aggregator={"fail_hour": hour})
    peer = simulate("C6", SUMMER, market={"fail_hour": hour}, takeover={"enabled": False})
    failure = central.clock.slot_of_hour(hour)
    assert not central.aggregator.alive and not peer.market.alive
    assert np.isnan(peer.recorder.price[failure:]).all()
    assert summarize(central)["confort_respecte_pct"] == summarize(peer)["confort_respecte_pct"] == 100
    dead = {"agent": "marche", "hour": hour}
    same = summarize(play(Trial({}, "C6", SUMMER, {"takeover": {"enabled": False}}, dead=dead)))
    assert summarize(peer)["cout_total_dh_j"] == same["cout_total_dh_j"]


def test_a_peer_market_without_order_book_has_nothing_to_lose():
    """La négociation bilatérale n'a pas de carnet : la panne n'a aucun effet."""
    usual, failed = (
        simulate("C5", SUMMER, market={"mechanism": "bilateral", "fail_hour": hour}) for hour in (None, 12)
    )
    assert summarize(usual) == pytest.approx(summarize(failed), nan_ok=True)


def test_lost_messages_hurt_the_centre_too():
    """P9 : télémesure et consignes passent par le réseau ; le confort tient quand même."""
    usual, noisy = (
        summarize(simulate("C3R", SUMMER, network={"loss_probability": loss})) for loss in (0.0, 0.2)
    )
    assert noisy["messages_perdus"] > 0
    assert noisy["cout_total_dh_j"] > usual["cout_total_dh_j"]
    assert noisy["confort_respecte_pct"] == 100


def test_the_centre_gives_no_battery_order_to_a_house_without_one(run):
    """Une maison sans batterie reçoit « attendre, 0 kWh », jamais « décharge »."""
    model = run("C3R", SUMMER)
    without = {a.id for a in model.trading_agents if not a.battery}
    orders = [m.content for m in model.bus.history if m.receiver in without and "action" in m.content]
    assert orders and all(o == {"action": "attendre", "kwh": 0.0, "reseau": False} for o in orders)


def test_a_silent_network_leaves_every_house_alone():
    """Aucun message n'arrive : ni partage, ni créneau imposé, et chacun garde ses habitudes."""
    model = simulate("C3R", SUMMER, network={"loss_probability": 1.0})
    assert not model.recorder.trades and not model.aggregator.declared
    done = [t for h in model.buildings for t in h.completed]
    assert done and all(t.reason == "habitude" for t in done)
    assert summarize(model)["confort_respecte_pct"] == 100


def test_the_weather_error_can_drift_during_the_day():
    """Même ampleur d'erreur, mais variable dans la journée ; par défaut, rien ne change."""

    def error(hours: float | None, seed: int) -> np.ndarray:
        overrides = {"forecasting": {"pv_error_hours": hours}, "simulation": {"seed": seed}}
        model = NeighborhoodEngine(load_settings("C6", SUMMER, overrides=overrides))
        house = int(np.argmax(model.pv_kw.sum(axis=1)))
        sunny = model.pv_kw[house] > 0.1
        return model.forecaster.pv_forecast_kw[house][sunny] / model.pv_kw[house][sunny] - 1

    assert np.ptp(error(None, 1)) == pytest.approx(0, abs=1e-9)
    drifting = np.concatenate([error(3.0, seed) for seed in range(1, 31)])
    assert np.ptp(error(3.0, 1)) > 0.02
    assert drifting.std() == pytest.approx(0.12, rel=0.25)


def test_the_centre_is_tuned_on_seeds_never_used_to_compare():
    jobs = read_plan()
    tuning = {j.seed for j in jobs if j.experiment == "reglages_centralise"}
    assert tuning.isdisjoint({j.seed for j in jobs if j.experiment != "reglages_centralise"})
