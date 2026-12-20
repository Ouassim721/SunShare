"""API : WebSocket, mode Histoire de bout en bout, jeu « Défiez l'IA » (F12, F14)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from sunshare.api import results
from sunshare.api.game import Game
from sunshare.api.server import app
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
    assert len(client.get("/api/catalogue").json()["configurations"]) == 8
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


def test_unknown_command_is_reported():
    with client.websocket_connect("/ws") as ws:
        send(ws, "nimporte_quoi")
        assert json.loads(ws.receive_text())["type"] == "error"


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
