"""Messages signés, réputation, indice de Gini."""

from __future__ import annotations

import numpy as np
import pytest

from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.core.config import load_settings
from sunshare.core.engine import NeighborhoodEngine, simulate
from sunshare.metrics.fairness import gini
from sunshare.trust.reputation import ReputationRegistry
from sunshare.trust.signatures import KeyRing


def make_message() -> ACLMessage:
    return ACLMessage(Performative.COMMIT, "maison_01", "maison_02", {"kwh": 1.5}, Ontology.MARKET, "c1")


def test_message_survives_json_round_trip():
    import json

    message = make_message()
    assert ACLMessage.from_dict(json.loads(json.dumps(message.to_dict()))) == message


def test_signature_detects_tampering():
    """Modifier la quantité promise ou usurper un nom invalide la signature."""
    keys, message = KeyRing("test"), make_message()
    message.signature = keys.signer("maison_01").sign(message)
    assert keys.verify(message)
    message.content["kwh"] = 99
    assert not keys.verify(message)
    stolen = make_message()
    stolen.signature = keys.signer("maison_01").sign(stolen)
    stolen.sender = "maison_03"
    assert not keys.verify(stolen)


def test_impersonation_is_rejected_by_the_bus():
    """Un tricheur qui parle au nom de maison_01 signe avec SA clé : le bus ignore le message (P6)."""
    model = NeighborhoodEngine(load_settings("C6", "tricheurs"))
    names = list(model.energy_agents)
    victim, target, cheater = names[0], names[1], model.energy_agents[next(iter(model.cheaters))]
    assert cheater.id not in (victim, target)
    received = []
    model.bus.handlers[target] = received.append

    def commit() -> ACLMessage:
        return ACLMessage(Performative.COMMIT, victim, target, {"trade": 1, "kwh": 1.5}, Ontology.MARKET, "c")

    cheater.send(commit())  # usurpation, signée avec la clé du tricheur
    model.bus.send(commit())  # usurpation sans signature, en s'adressant directement au bus
    model.bus.drain()
    assert received == []
    assert model.bus.stats.rejected == 2
    model.energy_agents[victim].send(commit())  # le vrai émetteur, lui, est entendu
    model.bus.drain()
    assert len(received) == 1
    assert model.bus.stats.rejected == 2


@pytest.mark.parametrize("mechanism", ["centralise", "enchere", "bilateral", "consensus"])
def test_honest_messages_are_never_rejected(mechanism):
    """Envois, réponses et diffusions : chaque agent signe tout ce qu'il dit, sur chaque marché et en îlot."""
    model = simulate("C6", "blackout_soir", market={"mechanism": mechanism})
    assert model.bus.keys is not None
    assert model.bus.stats.total > 0
    assert model.bus.stats.rejected == 0


def test_reputation_drops_then_excludes():
    registry = ReputationRegistry(load_settings("C6", "tricheurs").trust)
    assert registry.is_trusted("x", 0)
    for step in range(5):
        registry.update("x", 0.0, step)
    assert not registry.is_trusted("x", 5)
    registry.update("y", 1.0, 0)
    assert registry.is_trusted("y", 1)


def test_gini_known_values():
    assert gini(np.ones(10)) == pytest.approx(0)
    assert gini(np.array([0, 0, 0, 1])) == pytest.approx(0.75)


def test_money_is_conserved(run):
    """Les échanges déplacent l'argent entre voisins. Seuls deux flux relient le quartier à l'extérieur :
    le réseau national, et le dédommagement de flexibilité payé par le gestionnaire du transformateur."""
    for configuration, scenario in (
        ("C6", "tricheurs"),
        ("C5", "effet_rebond_22h"),
        ("C4", "effet_rebond_22h"),
    ):
        model = run(configuration, scenario)
        ledgers = [agent.ledger for agent in model.energy_agents.values()]
        network = sum(book.grid_cost - book.export_income for book in ledgers)
        assert sum(book.bill for book in ledgers) == pytest.approx(
            network - model.flexibility_paid_dh, abs=1e-6
        )
