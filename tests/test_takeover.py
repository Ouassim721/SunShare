"""Relève d'un service commun : détection, élection d'un seul hôte, reprise (A10, F4)."""

from __future__ import annotations

import pytest

from sunshare.communication.acl import Performative
from sunshare.coordination.election import DESK, MARKET, TRANSFORMER, run_election
from sunshare.core.config import load_settings
from sunshare.core.engine import NeighborhoodEngine, simulate
from sunshare.experiments.verifications import Trial, play
from sunshare.metrics.summary import summarize

SUMMER, WINTER = "journee_ete_ensoleillee", "journee_hiver_nuageuse"
DEAD_DESK = {"agent": DESK, "hour": 7}


def at_noon(**overrides) -> NeighborhoodEngine:
    model = NeighborhoodEngine(load_settings("C6", SUMMER, overrides=overrides))
    while model.t < model.clock.slot_of_hour(12):
        model.step()
    return model


def open_ballots(model) -> dict[str, dict[str, set[str]]]:
    """Espionne les votes : scrutin -> candidat -> électeurs qui ont VRAIMENT accordé leur voix."""
    ballots: dict[str, dict[str, set[str]]] = {}
    for agent in model.trading_agents:

        def spy(message, agent=agent, original=agent.on_releve_request):
            answers = original(message)
            if answers and answers[0].performative == Performative.AGREE:
                ballot = ballots.setdefault(message.content["role"] + message.content["ballot"], {})
                ballot.setdefault(message.sender, {message.sender}).add(agent.id)
            return answers

        agent.on_releve_request = spy
    return ballots


@pytest.mark.parametrize("scenario", [SUMMER, WINTER])
def test_without_failure_the_takeover_changes_nothing(scenario):
    """Pas de panne : aucun centime d'écart. Seul coût : quelques « es-tu là ? » au guichet, moins de 4 %."""
    watched, usual = (summarize(simulate("C6", scenario, takeover={"enabled": on})) for on in (True, False))
    talk = {"messages", "messages_par_pas", "messages_releve", "accuses_reception"}
    assert {k: v for k, v in watched.items() if k not in talk} == pytest.approx(
        {k: v for k, v in usual.items() if k not in talk}, nan_ok=True
    )
    assert watched["messages"] - usual["messages"] == watched["messages_releve"] < 0.04 * usual["messages"]
    assert watched["releves"] == 0


@pytest.mark.parametrize("service, hour", [("market", 7), ("market", 12), ("transformer", 7)])
def test_the_cost_comes_back_close_to_a_normal_day(service, hour):
    """La relève efface presque tout le coût de la panne, sans toucher au confort."""
    usual = summarize(simulate("C6", SUMMER))
    failed, saved = (
        summarize(simulate("C6", SUMMER, takeover={"enabled": on}, **{service: {"fail_hour": hour}}))
        for on in (False, True)
    )
    loss, left = (x["cout_total_dh_j"] - usual["cout_total_dh_j"] for x in (failed, saved))
    assert loss > 10 and left < 0.1 * loss
    assert saved["releves"] == 1 and saved["confort_respecte_pct"] == 100
    assert saved["interruption_carnet_h"] + saved["interruption_transformateur_h"] <= 0.5


def test_modest_homes_are_helped_again_when_the_desk_fails():
    """Le guichet ne coûte rien au quartier quand il tombe : ce sont les foyers modestes qui paient."""
    usual, saved, failed = (
        summarize(play(Trial({}, "C6", SUMMER, {"takeover": {"enabled": on}}, dead=dead)))[
            "effort_modeste_pct"
        ]
        for on, dead in ((True, None), (True, DEAD_DESK), (False, DEAD_DESK))
    )
    assert failed - usual > 0.5 and saved - usual < 0.2 * (failed - usual)


def test_neighbours_trade_directly_until_the_new_host_is_ready():
    """Pendant la transition, des échanges ont lieu alors qu'aucun carnet ne fonctionne."""
    model = at_noon()
    model.fail_service(MARKET)
    model.step()
    assert not model.market.alive and not model.takeovers
    assert any(t.kind == "p2p" and t.committed for t in model.trades)
    model.step()
    assert model.market.alive and model.market.house and len(model.markets) == 1


@pytest.mark.parametrize("loss", [0.0, 0.05, 0.2, 0.4])
def test_a_single_host_even_when_messages_are_lost(loss):
    """Dans aucun scrutin deux candidats n'obtiennent la majorité ; à la fin, un seul carnet fonctionne."""
    for seed in range(1, 7):
        model = at_noon(simulation={"seed": seed}, network={"loss_probability": loss, "retries": 0})
        ballots, half = open_ballots(model), len(model.trading_agents) / 2
        model.fail_service(MARKET)
        for _ in range(16):
            model.step()
        assert all(sum(len(v) > half for v in votes.values()) <= 1 for votes in ballots.values())
        assert model.market.alive
        assert sum(m.alive for m in model.markets) == 1
        assert sum(name.startswith(MARKET) for name in model.bus.handlers) == 1


@pytest.mark.parametrize("loss", [0.0, 0.3])
def test_everybody_can_start_the_election_at_once(loss):
    model = at_noon(network={"loss_probability": loss, "retries": 0})
    ballots, half = open_ballots(model), len(model.trading_agents) / 2
    model.fail_service(MARKET)
    assert run_election(model, MARKET, list(model.trading_agents))
    assert all(sum(len(v) > half for v in votes.values()) <= 1 for votes in ballots.values())
    assert model.takeovers[-1]["service"] == MARKET and model.market.alive
    assert sum(t["service"] == MARKET for t in model.takeovers) == 1
    if loss == 0:
        assert {a.host_of(MARKET) for a in model.trading_agents} == {model.market.id}


def test_a_false_alarm_does_not_replace_a_working_host():
    """Une maison inquiète à tort : ses voisins entendent encore le carnet, l'élection s'arrête."""
    model = at_noon()
    for agent in model.trading_agents[1:]:
        agent.watches[MARKET].heard = model.t
    assert not run_election(model, MARKET, [model.trading_agents[0]])
    assert model.market.house is None and not model.takeovers


def test_a_former_host_steps_down():
    """Remplacé par erreur, l'ancien hôte se retire quand il apprend le nouveau mandat."""
    model = at_noon()
    former = model.market
    assert run_election(model, MARKET, [model.trading_agents[0]])  # personne ne l'a entendu à ce pas
    assert former.alive and model.market is not former
    model.step()
    assert not former.alive and model.market.alive and model.markets == [model.market]


def test_the_new_host_can_fail_too():
    """Un élu en panne n'est plus candidat : la relève recommence chez un autre."""
    model = at_noon()
    model.fail_service(MARKET)
    model.step(), model.step()
    first = model.market.house
    model.fail_service(MARKET)
    model.step(), model.step()
    assert model.market.alive and model.market.house is not first
    assert [t["term"] for t in model.takeovers] == [1, 2]


def test_an_excluded_cheater_cannot_host():
    model = at_noon()
    best = max(model.buildings, key=lambda h: h.rank)
    while model.trust.is_trusted(best.id, model.t):
        model.trust.update(best.id, 0.0, model.t)
    model.fail_service(MARKET)
    model.step(), model.step()
    assert model.market.alive and model.market.house is not best


def test_the_new_transformer_agent_learns_the_plans_again():
    """Élu en cours de journée, il connaît la même charge prévue que l'ancien."""
    model = at_noon()
    before = model.transformer_agent.forecast()
    model.fail_service(TRANSFORMER)
    model.step(), model.step()
    agent = model.transformer_agent
    assert agent.alive and agent.house
    assert agent.forecast()[model.t + 4 :] == pytest.approx(before[model.t + 4 :])


@pytest.mark.spade
def test_same_election_on_both_transports():
    """Sur XMPP comme en mémoire : même élu, mêmes messages, mêmes échanges une fois le carnet relancé.

    La négociation entre voisins sert le premier arrivé : l'ordre d'arrivée la change un peu d'un réseau à l'autre.
    """
    pytest.importorskip("spade")
    from sunshare.communication.spade_bus import SpadeBus

    results = []
    for spade in (False, True):
        model = at_noon()
        if spade:
            bus = SpadeBus(model.bus.network, model.bus.keys, port=5422)  # pas celui de test_spade.py
            bus.handlers, bus.step = model.bus.handlers, model.bus.step
            model.bus = bus
            model.recorder._messages_before = 0
            bus.start()  # le carnet est connecté, puis il devient muet
        model.fail_service(MARKET)
        try:
            traded = []
            for _ in range(2):
                model.step()
                traded.append(round(sum(t.kwh for t in model.trades), 6))
            results.append((model.takeovers, model.market.id, traded))
            assert getattr(model.bus, "timeouts", 0) == 0
        finally:
            model.bus.close()
    (local, xmpp) = results
    assert local[:2] == xmpp[:2]
    assert local[2][0] == pytest.approx(xmpp[2][0], rel=0.05) and local[2][1] == xmpp[2][1] > 0
