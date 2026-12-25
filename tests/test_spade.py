"""Transport XMPP : de vrais agents SPADE font les mêmes échanges que le bus local (F13)."""

from __future__ import annotations

import socket

import pytest

from sunshare.communication.spade_bus import DEFAULT_PORT, PORT_VARIABLE, XmppServer, xmpp_port

pytest.importorskip("spade")


@pytest.mark.spade
def test_same_trades_on_both_transports():
    """Le marché de midi donne les mêmes échanges en mémoire et sur XMPP."""
    from sunshare.experiments.spade_demo import play

    local, xmpp = play(2, spade=False), play(2, spade=True)
    assert xmpp["delais_depasses"] == 0
    assert xmpp["messages"] == local["messages"]
    assert xmpp["echanges"] == local["echanges"] > 0
    assert xmpp["kwh_echanges"] == pytest.approx(local["kwh_echanges"], abs=1e-3)


def test_port_can_be_changed(monkeypatch):
    monkeypatch.delenv(PORT_VARIABLE, raising=False)
    assert xmpp_port() == DEFAULT_PORT != 5222  # 5222 : souvent pris par un autre projet
    monkeypatch.setenv(PORT_VARIABLE, "5400")
    assert xmpp_port() == 5400
    for wrong in ("abc", "0", "70000", "-5"):
        monkeypatch.setenv(PORT_VARIABLE, wrong)
        with pytest.raises(ValueError, match=PORT_VARIABLE):
            xmpp_port()


def test_port_taken_by_another_program_is_explained():
    """Un programme qui n'est pas un serveur XMPP occupe le port : message clair, pas de blocage."""
    with socket.create_server(("127.0.0.1", 0)) as other:
        with pytest.raises(ConnectionError, match=PORT_VARIABLE):
            XmppServer(other.getsockname()[1])
