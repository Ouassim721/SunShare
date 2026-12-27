"""Relève d'un service commun en panne : détecter, élire un remplaçant, reprendre.

Résout le point fragile F4 : sans relève, la panne du carnet d'ordres, de l'agent transformateur ou du guichet
solidaire dure toute la journée. [Cours SMA — tolérance aux pannes ; systèmes distribués — algorithme d'élection de Bully]

    maison    --QUERY_IF(« es-tu là ? »)-->        hôte du service          (délai borné, quelques essais)
    maison    --QUERY_IF(« qui prend la suite ? »)--> maisons de rang supérieur
    supérieur --PROPOSE(« moi »)--> maison         ou INFORM(« je l'entends encore »)
    candidat  --REQUEST(mandat n)--> tous          (personne de plus haut rang n'a répondu)
    votant    --AGREE / REFUSE--> candidat         (une seule voix par scrutin)
    élu       --INFORM(adresse, mandat n)--> tous

Bully seul peut donner deux élus si des messages se perdent. On ajoute donc une majorité : deux candidats ne
peuvent pas réunir chacun plus de la moitié des voix du même scrutin. Un ancien hôte encore vivant (fausse
alerte) se retire dès qu'il apprend l'existence d'un mandat plus récent.

Tout le monde peut héberger un service, car il n'a pas de secret : sa règle est publique et son tableau se
vide à chaque pas. Une maison écartée pour triche, ou dont l'hébergement vient de tomber, n'est pas candidate.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from sunshare.communication.acl import ACLMessage, Ontology, Performative

if TYPE_CHECKING:
    from sunshare.agents.base import EnergyAgent
    from sunshare.core.engine import NeighborhoodEngine

MARKET, TRANSFORMER, DESK = "marche", "transformateur", "solidarite"
ROLES = (MARKET, TRANSFORMER, DESK)


@dataclass
class Watch:
    """Ce qu'une maison sait d'UN service commun. Chaque maison a sa propre vue, parfois en retard."""

    host: str  # adresse où j'écris
    term: int = 0  # mandat de cet hôte : le plus récent l'emporte
    heard: int = -1  # dernier pas où j'ai eu la preuve qu'il fonctionne
    silence: int = 0  # quarts d'heure d'affilée sans nouvelle
    waiting: int = 0  # quarts d'heure d'affilée où j'ai demandé de l'aide pour rien (guichet)
    unfit: bool = False  # mon propre hébergement est tombé : je ne suis plus candidat
    # Le scrutin en cours
    running: bool = False
    outranked: bool = False  # un voisin de rang supérieur prend la suite
    highest: int = 0  # plus grand mandat vu, accordé ou non
    ballot: str = ""  # dernier scrutin où j'ai voté...
    choice: str = ""  # ... et pour qui
    mandate: int = 0  # mandat que je brigue
    votes: set[str] = field(default_factory=set)
    answered: set[str] = field(default_factory=set)
    acks: set[str] = field(default_factory=set)


class Elector:
    """Comportement d'électeur, commun à tous les agents qui échangent de l'énergie."""

    def start_watching(self) -> None:
        self.watches = {role: Watch(role) for role in ROLES}

    def host_of(self, role: str) -> str:
        """Adresse du service, telle que JE la connais."""
        return self.watches[role].host

    def hear(self, sender: str) -> None:
        """Tout message d'un service prouve qu'il fonctionne."""
        for watch in self.watches.values():
            if sender == watch.host:
                watch.heard, watch.silence = self.model.t, 0

    def hears(self, role: str) -> bool:
        return self.watches[role].heard == self.model.t

    def can_host(self, role: str) -> bool:
        """Suis-je candidat ? Les maisons seulement, sauf tricheur écarté ou hébergement en panne."""
        trusted = self.model.trust.is_trusted(self.id, self.model.t)
        return self.rank >= 0 and trusted and not self.watches[role].unfit

    # --- Envois -----------------------------------------------------------------------------------

    def _election(self, performative: Performative, receiver: str, role: str, **content) -> None:
        content = {"role": role, **content}
        self.send(self.message(performative, receiver, Ontology.TAKEOVER, content, f"releve-{role}"))

    def ping(self, role: str) -> None:
        self._election(Performative.QUERY_IF, self.host_of(role), role)

    def call_superiors(self, role: str) -> None:
        """Bully : je préviens ceux qui passent avant moi."""
        self.watches[role].outranked = False
        for other in self.model.buildings:
            if other.rank > self.rank:
                self._election(Performative.QUERY_IF, other.id, role)

    def claim(self, role: str, ballot: str) -> None:
        """Personne au-dessus de moi n'a répondu : je me présente, et je vote pour moi."""
        watch = self.watches[role]
        watch.mandate = watch.highest = max(watch.highest, watch.term) + 1
        watch.votes, watch.answered = set(), {self.id}
        if watch.ballot != ballot:
            watch.votes, watch.ballot, watch.choice = {self.id}, ballot, self.id

    def ask_votes(self, role: str) -> None:
        """Demande sa voix à chaque agent qui n'a pas encore répondu."""
        watch = self.watches[role]
        for other in self.model.trading_agents:
            if other.id not in watch.answered:
                content = {"term": watch.mandate, "ballot": watch.ballot}
                self._election(Performative.REQUEST, other.id, role, **content)

    def announce(self, role: str, address: str, term: int, receivers: Iterable[str]) -> None:
        for receiver in receivers:
            self._election(Performative.INFORM, receiver, role, host=address, term=term, new=True)

    # --- Réactions --------------------------------------------------------------------------------

    def _what_i_know(self, message: ACLMessage, performative: Performative) -> ACLMessage:
        watch = self.watches[message.content["role"]]
        content = {"role": message.content["role"], "host": watch.host, "term": watch.term}
        return message.reply(performative, content)

    def on_releve_query_if(self, message: ACLMessage) -> list[ACLMessage]:
        """Un voisin de rang inférieur n'entend plus un service."""
        role = message.content["role"]
        if self.hears(role):
            return [self._what_i_know(message, Performative.INFORM)]
        if not self.can_host(role):
            return []
        self.watches[role].running = True
        return [message.reply(Performative.PROPOSE, {"role": role})]

    def on_releve_propose(self, message: ACLMessage) -> None:
        self.watches[message.content["role"]].outranked = True

    def on_releve_request(self, message: ACLMessage) -> list[ACLMessage]:
        """Un candidat demande ma voix : une seule par scrutin, et jamais contre un hôte que j'entends."""
        data = message.content
        watch = self.watches[data["role"]]
        trusted = self.model.trust.is_trusted(message.sender, self.model.t)
        fresh = data["term"] > max(watch.term, watch.highest) and data["ballot"] != watch.ballot
        again = data["ballot"] == watch.ballot and message.sender == watch.choice  # ma réponse s'était perdue
        if self.hears(data["role"]) or not trusted or not (fresh or again):
            answer = self._what_i_know(message, Performative.REFUSE)
            answer.content |= {"highest": watch.highest, "alive": self.hears(data["role"])}
            return [answer]
        watch.highest, watch.ballot, watch.choice = data["term"], data["ballot"], message.sender
        return [message.reply(Performative.AGREE, {"role": data["role"], "term": data["term"]})]

    def on_releve_agree(self, message: ACLMessage) -> None:
        watch = self.watches[message.content["role"]]
        if message.content.get("ack"):
            watch.acks.add(message.sender)
        elif message.content["term"] == watch.mandate:
            watch.votes.add(message.sender)
            watch.answered.add(message.sender)

    def on_releve_refuse(self, message: ACLMessage) -> None:
        data = message.content
        watch = self.watches[data["role"]]
        watch.highest = max(watch.highest, data["highest"])
        watch.answered.add(message.sender)
        if data["alive"]:
            self.learn(data["role"], data["host"], data["term"])

    def on_releve_inform(self, message: ACLMessage) -> list[ACLMessage]:
        """Un hôte fonctionne : ancien (réponse à ma question) ou nouvel élu."""
        data = message.content
        self.learn(data["role"], data["host"], data["term"])
        if not data.get("new"):
            return []
        return [message.reply(Performative.AGREE, {"role": data["role"], "term": data["term"], "ack": True})]

    def learn(self, role: str, host: str, term: int) -> None:
        """Adopte l'hôte annoncé, sauf si j'en connais un plus récent."""
        watch = self.watches[role]
        if term < watch.term:
            return
        watch.host, watch.term, watch.running = host, term, False
        watch.highest = max(watch.highest, term)
        watch.heard, watch.silence = self.model.t, 0


# --- Déroulé des phases : chacune finit par `drain`, donc par un délai borné --------------------------------


def still_silent(model: NeighborhoodEngine, role: str, agents: list[EnergyAgent]) -> list[EnergyAgent]:
    """« Es-tu là ? » Un message perdu n'est pas une panne : on essaie plusieurs fois avant de s'inquiéter."""
    for _ in range(model.settings.takeover.ping_tries):
        agents = [a for a in agents if not a.hears(role)]
        if not agents:
            break
        for agent in agents:
            agent.ping(role)
        model.bus.drain()
    silent = [a for a in agents if not a.hears(role)]
    for agent in silent:
        agent.watches[role].silence += 1
    return silent


def run_election(model: NeighborhoodEngine, role: str, starters: list[EnergyAgent]) -> bool:
    """Bully, puis vote à la majorité. Renvoie True si un nouvel hôte a pris son service."""
    cfg, members = model.settings.takeover, model.trading_agents
    before = model.bus.stats.total
    for agent in members:
        agent.watches[role].running = agent in starters
    for attempt in range(cfg.election_rounds):
        called: set[str] = set()
        while callers := [a for a in members if a.watches[role].running and a.id not in called]:
            for agent in callers:
                called.add(agent.id)
                agent.call_superiors(role)
            model.bus.drain()
        candidates = [
            a for a in members
            if a.watches[role].running and not a.watches[role].outranked and a.can_host(role)
        ]  # fmt: skip
        ballot = f"{model.t}-{attempt}"
        for agent in candidates:
            agent.claim(role, ballot)
        for _ in range(cfg.vote_tries):
            for agent in candidates:
                agent.ask_votes(role)
            model.bus.drain()
        for agent in candidates:
            watch = agent.watches[role]
            if watch.running and len(watch.votes) > len(members) / 2:
                _take_office(model, role, agent)
                model.takeovers[-1]["messages"] = model.bus.stats.total - before
                return True
        if all(a.hears(role) for a in starters):
            return False  # fausse alerte : un voisin entend encore l'hôte
    return False


def _take_office(model: NeighborhoodEngine, role: str, house: EnergyAgent) -> None:
    """L'élu démarre le service chez lui, puis se fait connaître."""
    cfg, watch = model.settings.takeover, house.watches[role]
    former, term = watch.host, watch.mandate
    service = model.host_service(role, house, term)
    watch.acks = {house.id}
    house.learn(role, service.id, term)
    others = [a.id for a in model.trading_agents if a is not house]
    for _ in range(cfg.announce_tries):
        house.announce(role, service.id, term, [a for a in others if a not in watch.acks])
        model.bus.drain()
    service.rival = former
    service.open(model)
    model.bus.drain()
