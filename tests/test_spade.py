"""Transport XMPP : de vrais agents SPADE font les mêmes échanges que le bus local (F13)."""

from __future__ import annotations

import pytest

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
