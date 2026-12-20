"""Messages signés, réputation, indice de Gini."""

from __future__ import annotations

import numpy as np
import pytest

from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.core.config import load_settings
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
    message.signature = keys.sign(message)
    assert keys.verify(message)
    message.content["kwh"] = 99
    assert not keys.verify(message)
    stolen = make_message()
    stolen.signature = keys.sign(stolen)
    stolen.sender = "maison_03"
    assert not keys.verify(stolen)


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
