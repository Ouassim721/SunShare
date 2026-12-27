"""Serveur web de SunShare : API REST + WebSocket (F14).

    python -m sunshare.api.server            ->  http://localhost:8000

- REST      : contenus fixes (actes, chaîne des problèmes, résultats fédérés, carte de politique...) ;
- WebSocket : une simulation par navigateur connecté. L'interface envoie des commandes (jouer, pause,
  aller à 13 h, couper le réseau...) et reçoit l'état du quartier à chaque pas.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import logging
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from sunshare.api import results
from sunshare.api.game import Game
from sunshare.api.session import PANELS, Session
from sunshare.core.config import ROOT

DIST = ROOT / "frontend" / "dist"
MAX_STEPS_PER_SECOND = 8.0
SPEED_CHECK_S = 0.1  # délai maximal avant qu'un changement de vitesse agisse


def ignore_lost_connection(loop: asyncio.AbstractEventLoop, context: dict) -> None:
    """Tait une seule erreur, sans effet : fermer une connexion que le navigateur a déjà coupée.

    Sous Windows, asyncio l'affiche comme une panne (WinError 10054) quand une page se ferme. Toute
    autre erreur suit le chemin normal et reste visible.
    """
    closing = "_call_connection_lost" in context.get("message", "")
    if closing and isinstance(context.get("exception"), ConnectionResetError):
        return
    loop.default_exception_handler(context)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Au démarrage du serveur : installe le filtre ci-dessus."""
    asyncio.get_running_loop().set_exception_handler(ignore_lost_connection)
    yield


app = FastAPI(
    title="SunShare",
    description="Quartier solaire intelligent — API de démonstration",
    lifespan=lifespan,
)
app.get("/api/story")(results.story)
app.get("/api/catalogue")(results.catalogue)
app.get("/api/federated")(results.federated)
app.get("/api/policy")(results.policy_map)
app.get("/api/lexicon")(results.lexicon)
app.get("/api/tutorial")(results.tutorial)
app.get("/api/evidence")(results.evidence)
app.get("/api/graph")(results.graph)
app.get("/api/complexity")(results.complexity)
app.get("/api/privacy")(results.privacy)
app.get("/api/gossip")(results.gossip)
app.get("/api/households")(results.households)
app.get("/api/uncertainty")(results.uncertainty)
app.get("/api/cheating")(results.cheating)
app.get("/api/ramadan")(results.ramadan)


@app.get("/api/chain")
def get_chain() -> list[dict]:
    return results.problem_chain()


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


def explain(error: Exception) -> str:
    """Erreur lisible pour l'écran : ni chemin du disque, ni détail du code (gardés dans le journal)."""
    if isinstance(error, ValidationError):
        first = error.errors()[0]
        return f"{'.'.join(map(str, first['loc']))} : valeur refusée ({first['msg']})"
    if isinstance(error, OSError):
        return f"fichier introuvable : {Path(error.filename or 'inconnu').name}"
    if isinstance(error, ValueError):
        return str(error)
    return "ordre incomplet, ou impossible à ce moment"


class Player:
    """Lecteur : exécute les commandes d'un navigateur et diffuse les pas au bon rythme."""

    def __init__(self, socket: WebSocket) -> None:
        self.socket = socket
        self.session = Session()
        self.game: Game | None = None
        self.speed = 4.0  # pas par seconde (4 = une heure simulée par seconde)
        self.task: asyncio.Task | None = None

    async def send(self, data: dict) -> None:
        await self.socket.send_text(json.dumps(data, ensure_ascii=False, default=float))

    async def send_state(self) -> None:
        """Renvoie l'état affiché puis signale l'arrêt de la lecture."""
        await self.send(self.session.view())
        await self.send({"type": "paused", "finished": self.session.finished})

    # --- Lecture ---------------------------------------------------------------------------------------

    async def play(self, steps: int | None = None) -> None:
        """Lance la lecture, pour toute la journée ou pour `steps` pas (jeu)."""
        await self.stop()
        self.task = asyncio.create_task(self._loop(steps))

    async def stop(self) -> None:
        if self.task:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
            self.task = None

    async def _loop(self, steps: int | None) -> None:
        played = 0
        while not self.session.finished and (steps is None or played < steps):
            start = asyncio.get_running_loop().time()
            await self.send(self.session.step())
            played += 1
            await self._hold(start)
        if self.game and played:
            await self.send(self.game.turn())
            if self.session.finished:
                await self.send(self.game.result())
        await self.send({"type": "paused", "finished": self.session.finished})

    async def _hold(self, start: float) -> None:
        """Attend la fin du pas commencé à `start` : rythme régulier, et une nouvelle vitesse agit aussitôt."""
        clock = asyncio.get_running_loop().time
        await asyncio.sleep(0)  # laisse toujours passer une commande, même si le calcul a pris tout le temps
        while (left := start + 1 / self.speed - clock()) > 0:
            await asyncio.sleep(min(left, SPEED_CHECK_S))

    # --- Commandes ---------------------------------------------------------------------------------------

    async def receive(self, text: str) -> None:
        """Décode un message ; s'il est mal formé, on le signale sans couper la connexion."""
        try:
            command = json.loads(text)
        except ValueError:
            command = None
        if isinstance(command, dict):
            await self.handle(command)
        else:
            await self.send({"type": "error", "text": "Message illisible : un objet JSON est attendu"})

    async def handle(self, command: dict) -> None:
        """Aiguille une commande de l'interface vers la méthode `do_<nom>`."""
        action = getattr(self, f"do_{command.pop('cmd', '')}", None)
        if action is None:
            await self.send({"type": "error", "text": "Commande inconnue"})
            return
        try:
            await action(**command)
        except (TypeError, ValueError, KeyError, AttributeError, FileNotFoundError) as error:
            logging.getLogger(__name__).warning("Commande refusée", exc_info=error)
            await self.send({"type": "error", "text": f"Commande refusée : {explain(error)}"})

    async def do_start(self, **request) -> None:
        await self.stop()
        self.game, self.session.selected = None, None
        await self.send(await asyncio.to_thread(self.session.start, **request))
        self.session.advance()
        await self.send_state()

    async def do_play(self, until: float | None = None) -> None:
        """Lecture jusqu'à la fin de la simulation, ou jusqu'à l'heure `until` de la journée affichée."""
        steps = None
        if until is not None:
            steps = self.session.step_of_hour(until) + 1 - self.session.model.t
            if steps <= 0:  # le moment est déjà passé : on revient en arrière
                await self.do_goto(hour=until)
                return
        await self.play(steps)

    async def do_pause(self) -> None:
        await self.stop()
        await self.send({"type": "paused", "finished": self.session.finished})

    async def do_step(self) -> None:
        await self.stop()
        if not self.session.finished:
            self.session.advance()
        await self.send_state()

    async def do_speed(self, value: float) -> None:
        self.speed = min(MAX_STEPS_PER_SECOND, max(1 / 60, float(value)))

    async def do_goto(self, hour: float | None = None, event: str | None = None) -> None:
        await self.stop()
        await asyncio.to_thread(self.session.goto, hour, event)
        await self.send_state()

    async def do_adjust(self, overrides: dict) -> None:
        await self.stop()
        await self.send(await asyncio.to_thread(self.session.adjust, overrides))
        await self.send_state()

    async def do_intervene(self, action: str, value: float | None = None) -> None:
        self.session.intervene(action, value)

    async def do_select(self, house: str | None = None) -> None:
        self.session.selected = house
        await self._refresh()

    async def do_panels(self, names: list[str]) -> None:
        self.session.panels = PANELS & set(names)
        await self._refresh()

    async def _refresh(self) -> None:
        if self.session.model and self.session.model.t > 0:
            await self.send(self.session.view())

    async def do_game(self, opponent: str = "sunshare", role: str = "maison") -> None:
        await self.stop()
        self.game = await asyncio.to_thread(Game, self.session, opponent, role)
        await self.send(self.game.init)
        await self.send(self.game.briefing())

    async def do_game_plan(self, starts: dict[str, int], spreads: dict[str, int] | None = None) -> None:
        chosen, wide = ({k: int(v) for k, v in d.items()} for d in (starts, spreads or {}))
        self.game.plan(chosen, wide)

    async def do_game_action(self, action: str) -> None:
        await self.play(self.game.decide(action))


@app.websocket("/ws")
async def websocket(socket: WebSocket) -> None:
    """Une connexion = un lecteur indépendant."""
    await socket.accept()
    player = Player(socket)
    with contextlib.suppress(WebSocketDisconnect):
        while True:
            await player.receive(await socket.receive_text())
    await player.stop()


if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="interface")
else:

    @app.get("/", response_class=HTMLResponse)
    def missing_interface() -> str:
        return "<h1>SunShare</h1><p>Interface non construite : lancez <code>make setup</code>.</p>"


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description="Serveur de démonstration SunShare")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
