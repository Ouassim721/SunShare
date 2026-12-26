"""Relance des messages perdus : réparer sans jamais traiter deux fois (A21)."""

from __future__ import annotations

import numpy as np
import pytest

from sunshare.communication.acl import ACLMessage, Ontology, Performative
from sunshare.communication.bus import LocalBus
from sunshare.communication.network import ImperfectNetwork
from sunshare.core.config import load_settings
from sunshare.core.engine import simulate
from sunshare.metrics.summary import summarize


class Scripted(ImperfectNetwork):
    """Réseau dont le sort de chaque envoi est écrit d'avance."""

    def __init__(self, fates: list[bool], retries: int = 3) -> None:
        network = load_settings(overrides={"network": {"retries": retries}}).network
        super().__init__(network, np.random.default_rng(0))
        self.fates = list(fates)

    def delivers(self) -> bool:
        return self.fates.pop(0)


def deliver(fates: list[bool], retries: int = 3) -> tuple[list[ACLMessage], LocalBus]:
    bus, seen = LocalBus(Scripted(fates, retries)), []
    bus.register("b", seen.append)
    bus.send(ACLMessage(Performative.INFORM, "a", "b", {}, Ontology.MARKET, "c"))
    bus.drain()
    assert not bus.network.fates  # tout le scénario a été joué
    return seen, bus


def test_a_lost_message_is_sent_again():
    seen, bus = deliver([False, True, True])
    assert len(seen) == 1 and bus.stats.resent == 1 and bus.stats.lost == 0 and bus.stats.total == 1


def test_a_message_received_twice_is_handled_once():
    """L'accusé se perd : l'émetteur renvoie, le destinataire reconnaît le doublon."""
    seen, bus = deliver([True, False, True, True])
    assert len(seen) == 1 and bus.stats.duplicates == 1 and bus.stats.acknowledged == 2


def test_the_number_of_tries_is_bounded():
    seen, bus = deliver([False] * 4)
    assert not seen and bus.stats.lost == 1 and bus.stats.resent == 3


@pytest.mark.parametrize(("fate", "received"), [(True, 1), (False, 0)])
def test_without_retries_nothing_is_acknowledged(fate, received):
    seen, bus = deliver([fate], retries=0)
    assert len(seen) == received and bus.stats.acknowledged == 0


def test_retries_repair_a_bad_network():
    """Un message sur cinq perdu : avec relance, la journée coûte presque le prix d'un réseau parfait."""
    day = "journee_ete_ensoleillee"
    perfect = summarize(simulate("C6", day))["cout_total_dh_j"]
    bad, repaired = (
        summarize(simulate("C6", day, network={"loss_probability": 0.2, "retries": n})) for n in (0, 3)
    )
    assert bad["cout_total_dh_j"] > 1.15 * perfect
    assert repaired["cout_total_dh_j"] < 1.05 * perfect
    assert repaired["messages_relances"] > 0 and repaired["accuses_reception"] > repaired["messages"]
