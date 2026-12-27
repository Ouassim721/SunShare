"""API : WebSocket, mode Histoire de bout en bout, jeu « Défiez l'IA » (F12, F14)."""

from __future__ import annotations

import asyncio
import json
import time

import pytest
from fastapi.testclient import TestClient

from sunshare.agents.base import Action
from sunshare.api import results
from sunshare.api.game import OPPONENTS, Game
from sunshare.api.server import app, ignore_lost_connection, lifespan
from sunshare.api.session import Session

client = TestClient(app)
STORY = results.story()


def send(ws, cmd: str, **arguments) -> None:
    ws.send_text(json.dumps({"cmd": cmd, **arguments}))


def receive(ws, kind: str) -> dict:
    """Lit les messages jusqu'à celui du type attendu."""
    for _ in range(400):
        message = json.loads(ws.receive_text())
        assert message["type"] != "error", message
        if message["type"] == kind:
            return message
    raise AssertionError(f"Aucun message {kind}")


def test_rest_endpoints():
    assert len(client.get("/api/story").json()["acts"]) == 8
    assert len(client.get("/api/catalogue").json()["configurations"]) == 10
    assert client.get("/api/federated").json()["available"]
    assert client.get("/api/policy").json()["available"]


@pytest.mark.parametrize(
    "act", [a for a in STORY["acts"] if not a.get("game")], ids=lambda a: f"acte{a['number']}"
)
def test_every_act_runs_from_start_to_end(act):
    """Mode Histoire : chaque acte, chaque variante et chaque moment clé s'affichent sans erreur."""
    for variant in act.get("variants") or [act]:
        with client.websocket_connect("/ws") as ws:
            send(ws, "panels", names=["market", "messages"])
            send(
                ws, "start", configuration=variant["configuration"], scenario=act.get("scenario", STORY["scenario"]), seed=STORY["seed"],
                reference=act["reference"], overrides=variant.get("overrides", {}),
            )  # fmt: skip
            assert receive(ws, "init")["configuration"]["code"] == variant["configuration"]
            receive(ws, "paused")
            for moment in act["moments"]:
                send(ws, "goto", hour=moment.get("hour"), event=moment.get("event"))
                state = receive(ws, "step")
                assert len(state["buildings"]) == 28
                receive(ws, "paused")


def test_live_blackout_and_house_card():
    with client.websocket_connect("/ws") as ws:
        send(ws, "start", configuration="C6")
        receive(ws, "paused")
        send(ws, "goto", hour=18)
        receive(ws, "paused")
        send(ws, "intervene", action="blackout", value=2)
        send(ws, "step")
        assert receive(ws, "step")["grid"] is False
        receive(ws, "paused")
        send(ws, "select", house="maison_01")
        card = receive(ws, "step")["card"]
        assert card["label"] and card["explanation"]


def test_playing_streams_steps():
    with client.websocket_connect("/ws") as ws:
        send(ws, "start", configuration="C5")
        receive(ws, "paused")
        send(ws, "speed", value=8)
        send(ws, "play")
        first, second = receive(ws, "step"), receive(ws, "step")
        assert second["step"] == first["step"] + 1
        send(ws, "pause")
        receive(ws, "paused")


def test_a_new_speed_acts_during_the_current_step():
    """À 1 minute par seconde, un pas dure 15 s : accélérer ne doit pas attendre sa fin."""
    with client.websocket_connect("/ws") as ws:
        send(ws, "start", configuration="C1")
        receive(ws, "paused")
        send(ws, "speed", value=1 / 15)
        send(ws, "play")
        receive(ws, "step")
        start = time.perf_counter()
        send(ws, "speed", value=8)
        receive(ws, "step")
        assert time.perf_counter() - start < 3
        send(ws, "pause")
        receive(ws, "paused")


def test_goto_stays_on_the_displayed_day():
    """Scénario de plusieurs jours : une heure désigne la journée affichée, pas la première (pas 0 à 95)."""
    session = Session()
    session.start("C2", overrides={"simulation": {"days": 3}})
    one_pm = 24  # position de 13 h dans la journée, qui commence à 7 h

    def shown() -> int:
        return session.model.t - 1

    while shown() < 2 * 96 + 10:  # troisième journée, 9 h 30
        session.advance()
    session.goto(hour=13)
    assert shown() == 2 * 96 + one_pm  # en avant
    session.goto(hour=8)
    assert shown() == 2 * 96 + 4  # en arrière, toujours la troisième journée
    session.goto(hour=6.75)
    assert session.finished
    session.goto(hour=13)
    assert shown() == 2 * 96 + one_pm  # simulation terminée : on revient dans la dernière journée


def test_play_until_stays_on_the_displayed_day():
    with client.websocket_connect("/ws") as ws:
        send(ws, "start", configuration="C2", overrides={"simulation": {"days": 2}})
        receive(ws, "paused")
        send(ws, "goto", hour=6.75)
        receive(ws, "paused")
        send(ws, "step")  # première heure de la deuxième journée
        assert receive(ws, "step")["step"] == 96
        receive(ws, "paused")
        send(ws, "speed", value=8)
        send(ws, "play", until=7.5)  # en avant : lecture
        assert receive(ws, "step")["step"] == 97
        receive(ws, "paused")
        send(ws, "play", until=7)  # moment déjà passé : retour, sans changer de journée
        assert receive(ws, "step")["step"] == 96


def test_unknown_command_is_reported():
    with client.websocket_connect("/ws") as ws:
        send(ws, "nimporte_quoi")
        assert json.loads(ws.receive_text())["type"] == "error"


@pytest.mark.parametrize("text", ["pas du json", "", "[1, 2]", "42", "null", '{"cmd": '])
def test_malformed_message_keeps_the_connection(text):
    with client.websocket_connect("/ws") as ws:
        ws.send_text(text)
        assert json.loads(ws.receive_text())["type"] == "error"
        send(ws, "start", configuration="C1")  # la connexion sert toujours
        receive(ws, "paused")


@pytest.mark.parametrize(
    "command",
    [
        {"cmd": "start", "scenario": "inexistant"},
        {"cmd": "start", "configuration": "C9"},
        {"cmd": "start", "neighborhood": "x"},
        {"cmd": "start", "overrides": {"flexibility": {"strategy": "coordonnee"}}},
        {"cmd": "start", "foo": 1},
        {"cmd": "step"},
        {"cmd": "speed"},
    ],
)
def test_errors_never_show_the_disk(command):
    """Le message aide l'utilisateur sans révéler de chemin ni de détail du code."""
    with client.websocket_connect("/ws") as ws:
        ws.send_text(json.dumps(command))
        answer = json.loads(ws.receive_text())
    assert answer["type"] == "error"
    for secret in ("\\", "/", ".yaml", ".py", "Errno", "NoneType", "Session.", "Player."):
        assert secret not in answer["text"]


def test_unknown_name_lists_the_choices():
    with pytest.raises(ValueError, match="scénario « inexistant » : nom inconnu .*tricheurs"):
        Session().start("C6", "inexistant")


@pytest.mark.parametrize("value", [0, -2, 0.1, "abc", float("inf"), float("nan")])
def test_impossible_blackout_is_refused(value):
    session = Session()
    session.start("C6")
    session.advance()
    with pytest.raises(ValueError):
        session.intervene("blackout", value)
    session.advance()
    assert session.model.grid.available


def test_blackout_lasts_as_long_as_asked():
    """Sans durée, celle de la configuration (6 h) ; sinon exactement la durée demandée."""
    for value, steps in ((None, 24), (2, 8), (0.25, 1)):
        session = Session()
        session.start("C6")
        session.intervene("blackout", value)
        cut = 0
        for _ in range(40):
            session.advance()
            cut += not session.model.ctx.grid_available
        assert cut == steps


def test_unknown_intervention_is_refused():
    session = Session()
    session.start("C6")
    with pytest.raises(ValueError, match="inconnue"):
        session.intervene("tempete")


def play_game(starts: dict[str, int], actions: list[str]) -> dict:
    """Joue une partie complète sans interface."""
    game = Game(Session())
    assert game.briefing()["rounds"] == len(actions)
    game.plan(starts)
    for action in actions:
        for _ in range(game.decide(action)):
            game.session.advance()
    return game.result()


def test_agent_beats_a_passive_player():
    """D9 : ne rien faire coûte plus cher que de laisser l'agent gérer ; et l'agent respecte le confort."""
    outcome = play_game({}, ["attendre"] * 8)
    assert outcome["winner"] == "agent"
    assert outcome["agent"]["comfort_failures"] == 0


def test_player_choices_matter():
    """Un bon joueur fait mieux qu'un joueur passif : le jeu récompense les décisions."""
    good = ["charger", "charger", "charger", "décharger", "vendre", "décharger", "attendre", "attendre"]
    good = [a.replace("é", "e") for a in good]
    assert play_game({}, good)["you"]["cost"] < play_game({}, ["attendre"] * 8)["you"]["cost"]


def test_hoarding_energy_is_not_a_winning_trick():
    """Garder sa batterie pleine jusqu'au matin ne suffit pas : l'énergie restante a une valeur juste."""
    assert play_game({}, ["charger"] * 8)["winner"] == "agent"


def test_the_winning_recipe_of_the_guide_works():
    """La recette donnée dans docs/guide_soutenance.md bat vraiment l'agent."""
    game = Game(Session())
    at_three_pm = (15 - 7) * 4
    starts = {t["id"]: min(t["latest"], max(t["earliest"], at_three_pm)) for t in game.briefing()["tasks"]}
    recipe = ["attendre", "charger", "charger", "attendre", "vendre", "decharger", "vendre", "attendre"]
    assert play_game(starts, recipe)["winner"] == "vous"


def play_against(opponent: str, role: str, spreads: int = 0) -> tuple[Game, list[dict], dict]:
    """Une partie raisonnable : charger la journée, vendre à la pointe, puis finir la nuit."""
    game = Game(Session(), opponent, role)
    tasks = game.briefing()["tasks"]
    starts = {t["id"]: min(t["latest"], max(t["earliest"], 20)) for t in tasks}  # midi
    game.plan(starts, {t["id"]: spreads for t in tasks})
    turns = []
    for action in ["charger"] * 3 + ["decharger", "vendre", "decharger", "decharger", "attendre"]:
        for _ in range(game.decide(action)):
            game.session.advance()
        turns.append(game.turn())
    return game, turns, game.result()


def test_the_three_opponents_get_better_and_better():
    """A17 : dans la même maison, règles simples et IA isolée paient plus cher que SunShare."""
    costs = {o: Game(Session(), o).agent_costs[-1] for o in OPPONENTS}
    assert costs["sunshare"] < min(costs["regles"], costs["isolee"])


def test_the_isolated_opponent_talks_to_nobody():
    game = Game(Session(), "isolee")
    trades = game.agent_model.recorder.trades
    assert trades and not [t for t in trades if game.house_id in (t.seller, t.buyer)]


def test_after_each_turn_the_player_knows_what_the_agent_would_have_done():
    game, turns, result = play_against("sunshare", "maison")
    assert [t["round"] for t in turns] == list(range(1, 9))
    assert all(
        t["advice"] in {a.value for a in Action} and t["reason"] and 0 < t["advice_pct"] <= 100 for t in turns
    )
    assert turns[-1]["you"] == result["you"]["cost"] and turns[-1]["agent"] == result["agent"]["cost"]
    nights = [d for p in game.owners for d in p.advice[72:80]]  # 1 h à 3 h : rien à stocker
    assert not any(d.action is Action.CHARGE for d in nights)


def test_the_chief_beats_simple_rules_but_pays_for_an_overload():
    _, _, wise = play_against("regles", "chef", spreads=20)
    assert wise["winner"] == "vous" and wise["you"]["penalty"] == 0
    game = Game(Session(), "sunshare", "chef")
    game.plan({t["id"]: 64 for t in game.briefing()["tasks"]})  # tout à 23 h, en même temps
    for _ in range(8):
        for _ in range(game.decide("attendre")):
            game.session.advance()
    hasty = game.result()
    assert hasty["you"]["penalty"] > 0 and hasty["winner"] == "agent"
    assert hasty["you"]["comfort_failures"] == 0


def test_an_unknown_opponent_is_refused():
    with pytest.raises(ValueError, match="inconnu"):
        Game(Session(), "robot")


def test_only_a_connection_closed_by_the_browser_is_silent(caplog):
    """Le filtre du serveur tait la coupure d'une page (Windows), et rien d'autre."""
    lost = "Exception in callback _ProactorBasePipeTransport._call_connection_lost(None)"

    async def report(message: str, error: Exception) -> None:
        async with lifespan(app):
            loop = asyncio.get_running_loop()
            assert loop.get_exception_handler() is ignore_lost_connection
            loop.call_exception_handler({"message": message, "exception": error})

    asyncio.run(report(lost, ConnectionResetError(10054, "coupée")))
    assert not caplog.records
    asyncio.run(report(lost, ValueError("vraie panne")))
    asyncio.run(report("autre tâche", ConnectionResetError(10054, "coupée")))
    assert len(caplog.records) == 2


def test_the_lexicon_comes_from_the_glossary():
    """A8 : une seule source de définitions, et chaque nom a la sienne."""
    entries = client.get("/api/lexicon").json()
    names = [n for e in entries for n in e["names"]]
    assert {"Gini", "Q-Learning", "CFP", "Pair à pair"} <= set(names) and len(names) == len(set(names))
    assert all(len(e["definition"]) > 15 for e in entries)


def test_the_proofs_page_reads_the_published_file():
    """A1 : l'API sert le fichier calculé, avec les neuf objectifs ; l'interface n'en déduit rien."""
    data = client.get("/api/evidence").json()
    assert data["available"] and data["tirages"] == 30 and len(data["objectifs"]) == 9
    assert {c["verdict"] for r in data["criteres"] for c in r["cases"].values()} >= {"gagne", "perd"}
    assert data["pertes"] and data["causes"]


def test_the_sun_of_the_3d_view_is_the_sun_of_safi():
    """A3 : au sud vers midi solaire, à l'est le matin, à l'ouest le soir, sous l'horizon la nuit."""
    session = Session()
    init = session.start("C6", "journee_ete_ensoleillee")
    azimuth, elevation = init["sun_azimuth"], init["sun_elevation"]
    assert len(azimuth) == len(elevation) == len(init["cloud"])
    top = max(range(len(elevation)), key=elevation.__getitem__)
    assert abs(azimuth[top] - 180) < 15 and 70 < elevation[top] < 85
    assert azimuth[4] < 120 and azimuth[44] > 240 and elevation[68] < 0  # 8 h, 18 h et minuit
    assert {b["azimuth"] for b in init["buildings"]} <= {140, 180, 220}
