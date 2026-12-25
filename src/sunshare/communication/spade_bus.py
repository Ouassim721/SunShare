"""SpadeBus : les mêmes agents, mais de vrais agents SPADE qui dialoguent par XMPP (F13).

[Cours SMA / TP — SPADE] Chaque agent logique devient un agent SPADE avec sa propre adresse
(maison_01@localhost) et un comportement cyclique : recevoir un message, réagir, répondre. La logique
est inchangée : seul le facteur diffère (voir bus.py).

Serveur XMPP : Prosody dans Docker s'il écoute déjà sur le port de SunShare ; sinon, le serveur intégré
de SPADE (PyJabber) est démarré dans un processus à part, puis arrêté à la fin. Le port est 5322, et non
le 5222 habituel : on ne se branche donc pas par erreur sur le serveur d'un autre projet. La variable
d'environnement SUNSHARE_XMPP_PORT le change, ici comme dans docker-compose.yml.

Synchronisation : le moteur Mesa tourne dans le fil principal, les agents SPADE dans une boucle
asynchrone d'un autre fil. `drain` attend que tous les messages en vol soient traités, avec un délai
borné : un agent muet ne bloque jamais le quartier (repli sûr, §12.2).
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
import socket
import subprocess
import sys
import threading
import time

from sunshare.communication.acl import ACLMessage
from sunshare.communication.bus import MessageBus
from sunshare.communication.network import ImperfectNetwork
from sunshare.trust.signatures import KeyRing

HOST = "localhost"
PORT_VARIABLE, DEFAULT_PORT = "SUNSHARE_XMPP_PORT", 5322
PASSWORD = "sunshare-demo"  # comptes jetables d'un serveur local, en mémoire


def port_is_open(port: int) -> bool:
    """Un serveur XMPP écoute-t-il déjà ?"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def xmpp_port() -> int:
    """Port XMPP de SunShare : variable d'environnement, sinon valeur par défaut."""
    text = os.environ.get(PORT_VARIABLE) or str(DEFAULT_PORT)
    if not text.isdigit() or not 0 < int(text) < 65536:
        raise ValueError(f"{PORT_VARIABLE} = « {text} » : un numéro de port est attendu")
    return int(text)


def speaks_xmpp(port: int) -> bool:
    """Le programme qui écoute répond-il à une ouverture de flux XMPP ?"""
    hello = (
        f"<?xml version='1.0'?><stream:stream to='{HOST}' version='1.0' xmlns='jabber:client' "
        "xmlns:stream='http://etherx.jabber.org/streams'>"
    )
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=3) as s:
            s.sendall(hello.encode())
            return b"stream" in s.recv(1024)
    except OSError:
        return False


class XmppServer:
    """Utilise le serveur déjà présent (Docker) ou démarre celui de SPADE."""

    def __init__(self, port: int) -> None:
        self.port, self.process = port, None
        self.name = "Prosody (Docker) ou serveur déjà présent"
        if port_is_open(port):
            if not speaks_xmpp(port):
                raise ConnectionError(
                    f"Le port {port} est pris par un programme qui n'est pas un serveur XMPP. "
                    f"Choisissez-en un autre avec la variable {PORT_VARIABLE}."
                )
            return
        self.name = "PyJabber (intégré à SPADE)"
        command = [sys.executable, "-m", "spade.cli", "run", "--memory", "--client_port", str(port)]
        command += ["--server_port", str(port + 47)]
        quiet = subprocess.DEVNULL
        self.process = subprocess.Popen(
            command, stdout=quiet, stderr=quiet, start_new_session=sys.platform != "win32"
        )
        limit = time.monotonic() + 30
        while not port_is_open(port):
            if time.monotonic() > limit or self.process.poll() is not None:
                self.stop()
                raise ConnectionError(f"Le serveur XMPP n'a pas démarré sur le port {port}")
            time.sleep(0.2)

    def stop(self) -> None:
        """N'arrête que le serveur que nous avons démarré, avec ses processus enfants."""
        if self.process:
            if sys.platform == "win32":  # PyJabber crée des processus enfants : on arrête tout l'arbre
                command = ["taskkill", "/PID", str(self.process.pid), "/T", "/F"]
                subprocess.run(command, capture_output=True, check=False)
            else:
                os.killpg(self.process.pid, signal.SIGTERM)
            self.process.wait(timeout=10)
            self.process = None


class SpadeBus(MessageBus):
    """Transport XMPP : un agent SPADE par agent du quartier."""

    def __init__(
        self,
        network: ImperfectNetwork,
        keys: KeyRing | None = None,
        port: int | None = None,
        timeout_s: float = 10.0,
    ) -> None:
        super().__init__(network, keys)
        logging.getLogger("slixmpp").setLevel(logging.ERROR)
        self.port = xmpp_port() if port is None else port
        self.server = XmppServer(self.port)
        self.timeout_s = timeout_s
        self.timeouts = 0  # nombre de phases interrompues par le délai
        self._behaviours: dict[str, object] = {}
        self._in_flight, self._idle = 0, threading.Condition()
        self._loop = asyncio.SelectorEventLoop()  # boucle requise par slixmpp sous Windows
        self._thread = threading.Thread(target=self._loop.run_forever, name="spade", daemon=True)
        self._thread.start()

    # --- Agents SPADE ------------------------------------------------------------------------------

    def start(self) -> None:
        """Connecte tous les agents inscrits (chacun crée son compte sur le serveur)."""
        missing = [name for name in self.handlers if name not in self._behaviours]
        if missing:
            asyncio.run_coroutine_threadsafe(self._connect(missing), self._loop).result(timeout=120)

    async def _connect(self, names: list[str]) -> None:
        from spade.agent import Agent
        from spade.behaviour import CyclicBehaviour
        from spade.container import Container

        bus = self
        Container().loop = asyncio.get_running_loop()

        class Mailbox(CyclicBehaviour):
            """Boîte aux lettres : recevoir -> comprendre -> réagir."""

            async def run(self) -> None:
                message = await self.receive(timeout=5)
                if message is None:
                    return
                try:
                    bus.dispatch(ACLMessage.from_dict(json.loads(message.body)))
                finally:
                    bus._arrived()

        async def connect(name: str) -> None:
            agent = Agent(f"{name}@{HOST}", PASSWORD, port=self.port)
            behaviour = Mailbox()
            agent.add_behaviour(behaviour)
            await agent.start(auto_register=True, timeout=30)
            self._behaviours[name] = behaviour

        await asyncio.gather(*[connect(name) for name in names])

    # --- Envoi et réception --------------------------------------------------------------------------

    def _transport(self, message: ACLMessage) -> None:
        self.start()
        with self._idle:
            self._in_flight += 1
        asyncio.run_coroutine_threadsafe(self._post(message), self._loop)

    async def _post(self, message: ACLMessage) -> None:
        """Écrit le message au format FIPA de SPADE et le confie au serveur XMPP."""
        from spade.message import Message

        parcel = Message(to=f"{message.receiver}@{HOST}", sender=f"{message.sender}@{HOST}")
        parcel.set_metadata("performative", str(message.performative).lower().replace("_", "-"))
        parcel.set_metadata("ontology", str(message.ontology))
        parcel.set_metadata("conversation-id", message.conversation_id)
        parcel.body = json.dumps(message.to_dict(), default=float)
        try:
            # SPADE court-circuite XMPP entre agents d'un même processus ; on force ici le passage par le
            # serveur, pour que la démonstration soit honnête.
            await self._behaviours[message.sender]._xmpp_send(parcel)
        except Exception:
            self._arrived()
            raise

    def _arrived(self) -> None:
        with self._idle:
            self._in_flight = max(0, self._in_flight - 1)
            if self._in_flight == 0:
                self._idle.notify_all()

    def drain(self) -> None:
        """Attend le calme ; après `timeout_s`, on continue sans les messages manquants."""
        with self._idle:
            if not self._idle.wait_for(lambda: self._in_flight == 0, timeout=self.timeout_s):
                self.timeouts += 1
                self.stats.lost += self._in_flight
                self._in_flight = 0

    def close(self) -> None:
        """Déconnecte les agents et arrête le serveur que nous avons démarré."""

        async def stop_all() -> None:
            await asyncio.gather(*[b.agent.stop() for b in self._behaviours.values()], return_exceptions=True)

        if self._behaviours:
            asyncio.run_coroutine_threadsafe(stop_all(), self._loop).result(timeout=30)
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=5)
        self.server.stop()
