"""Démonstration SPADE : deux heures de marché P2P sur XMPP, comparées au bus local (F13 ; P1).

    python -m sunshare.experiments.spade_demo [--steps 8]

Les mêmes agents font les mêmes échanges ; seul le transport change. Le temps mesuré montre ce que
coûte une vraie communication réseau (P9), et pourquoi les campagnes utilisent le bus local.
"""

from __future__ import annotations

import argparse
import json
import time

from sunshare.communication.spade_bus import SpadeBus
from sunshare.core.config import RESULTS_DIR, load_settings
from sunshare.core.engine import NeighborhoodEngine
from sunshare.core.seeds import rng_for

START_STEP = 20  # midi : le moment où il y a du soleil à partager


def play(steps: int, spade: bool) -> dict:
    """Simule jusqu'à midi en mémoire, puis `steps` pas sur le transport demandé."""
    settings = load_settings("C5", "journee_ete_ensoleillee")
    model = NeighborhoodEngine(settings)
    while model.t < START_STEP:
        model.step()
    if spade:
        bus = SpadeBus(model.bus.network, model.bus.keys)
        bus.handlers = model.bus.handlers
        start = time.perf_counter()
        bus.start()
        print(
            f"{len(bus.handlers)} agents connectés en {time.perf_counter() - start:.1f} s — {bus.server.name}"
        )
        model.bus = bus
        model.recorder._messages_before = 0
    before = len(model.recorder.trades)
    sent = model.bus.stats.total
    start = time.perf_counter()
    for _ in range(steps):
        model.step()
    seconds = time.perf_counter() - start
    trades = model.recorder.trades[before:]
    result = {
        "transport": "SPADE (XMPP)" if spade else "Bus local",
        "pas": steps,
        "messages": model.bus.stats.total - sent,
        "echanges": len(trades),
        "kwh_echanges": round(sum(t.kwh for t in trades), 4),
        "ms_par_message": round(1000 * seconds / max(1, model.bus.stats.total - sent), 3),
        "secondes": round(seconds, 2),
        "delais_depasses": getattr(model.bus, "timeouts", 0),
    }
    if spade:
        sample = [m.to_dict() for m in list(model.bus.history)[-12:]]
        model.bus.close()
        result["exemple"] = sample
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Marché P2P sur de vrais agents SPADE")
    parser.add_argument("--steps", type=int, default=8, help="nombre de pas de 15 min")
    steps = parser.parse_args().steps
    local, xmpp = play(steps, spade=False), play(steps, spade=True)
    sample = xmpp.pop("exemple")
    for line in (local, xmpp):
        print(line)
    print("\nDerniers messages échangés sur XMPP :")
    for m in sample:
        print(f"  {m['sender']:>18} --{m['performative']}--> {m['receiver']:<18} ({m['ontology']})")
    folder = RESULTS_DIR / "spade"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "comparaison.json").write_text(
        json.dumps([local, xmpp], indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
