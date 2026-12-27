"""Fabrique la démo hors ligne : une seule page HTML, sans serveur ni connexion (secours du jour J).

    python tools/make_replay.py            ->  demo_hors_ligne.html (à ouvrir d'un double-clic)

On simule chaque acte avec la vraie Session de l'API, on enregistre tous les pas, puis on les embarque
dans l'interface compilée. L'interface se sert alors du lecteur hors ligne (frontend/src/api/connection.ts).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from sunshare.api import results
from sunshare.api.session import Session

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend" / "dist" / "offline"  # un seul fichier JavaScript, vue 3D comprise
OUTPUT = ROOT / "demo_hors_ligne.html"


def record(act: dict, variant: dict, story: dict) -> dict:
    """Enregistre une journée entière, pas par pas, comme si un navigateur la regardait."""
    session = Session()
    session.panels = {"market", "messages"}
    overrides = variant.get("overrides", {})
    init = session.start(
        variant["configuration"], act.get("scenario", story["scenario"]), seed=story["seed"],
        reference=act["reference"], overrides=overrides,
    )  # fmt: skip
    steps, first_cfp = [], 0
    while not session.finished:
        state = session.step()
        state["acl"] = state["acl"][:25]
        steps.append(state)
        if state["totals"]["cfp"] and not first_cfp:
            first_cfp = state["step"]
    scenario = act.get("scenario", story["scenario"])
    key = f"{variant['configuration']}|{scenario}|{json.dumps(overrides, separators=(',', ':'))}"
    return {"key": key, "init": init, "steps": steps, "cfp": first_cfp}


def inline(html: str, data: dict) -> str:
    """Intègre styles, script et données dans la page (aucun fichier à côté)."""
    css = next(DIST.glob("assets/*.css")).read_text(encoding="utf-8")
    [bundle] = DIST.glob("assets/*.js")  # plusieurs fichiers : la page hors ligne serait incomplète
    script = bundle.read_text(encoding="utf-8").replace("</script", "<\\/script")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=float).replace("</", "<\\/")
    # Le petit script du thème, écrit dans la page, est gardé : il évite l'éclair blanc.
    html = re.sub(r"<script[^>]*></script>|<link rel=\"(stylesheet|icon)\"[^>]*>", "", html)
    head, tail = html.split("</head>")
    body, end = tail.split("</body>")
    return (
        f"{head}<style>{css}</style></head>{body}"
        f"<script>window.__SUNSHARE__={payload}</script>"
        f'<script type="module">{script}</script></body>{end}'
    )


def main() -> int:
    if not (DIST / "index.html").exists():
        print("Interface non construite : lancez d'abord « make setup ».")
        return 1
    story = results.story()
    played = {**story, "acts": [a for a in story["acts"] if not a.get("game")]}  # le jeu exige le serveur
    days = [record(a, v, story) for a in played["acts"] for v in (a.get("variants") or [a])]
    rest = {
        "story": played,
        "catalogue": results.catalogue(),
        "federated": results.federated(),
        "policy": results.policy_map(),
        "policy?name=B3": results.policy_map("B3"),
        "chain": results.problem_chain(),
        "lexicon": results.lexicon(),
        "tutorial": results.tutorial(),
        "evidence": results.evidence(),
        "graph": results.graph(),
        "complexity": results.complexity(),
        "privacy": results.privacy(),
        "gossip": results.gossip(),
        "households": results.households(),
        "uncertainty": results.uncertainty(),
        "cheating": results.cheating(),
        "ramadan": results.ramadan(),
    }
    html = inline((DIST / "index.html").read_text(encoding="utf-8"), {"days": days, "rest": rest})
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"{OUTPUT.name} : {len(days)} journées, {OUTPUT.stat().st_size / 1e6:.1f} Mo")
    return 0


if __name__ == "__main__":
    sys.exit(main())
