"""Toutes les commandes du projet, au même endroit (remplace `make`, absent de Windows).

    make <commande>                  (make.bat sous Windows, Makefile ailleurs)
    python tools/tasks.py <commande>

Le script fonctionne avec n'importe quel Python 3.11+ : il se relance dans l'environnement .venv.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = os.name == "nt"
PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
FRONTEND = ROOT / "frontend"
NPM = shutil.which("npm") or "npm"
ENV = {**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": str(ROOT / "src")}


def run(*command: object, cwd: Path = ROOT, check: bool = True) -> int:
    """Exécute une commande en l'affichant ; s'arrête au premier échec."""
    words = [str(c) for c in command]
    print("\n> " + " ".join(words), flush=True)
    code = subprocess.run(words, cwd=cwd, env=ENV).returncode
    if check and code:
        sys.exit(code)
    return code


def module(name: str, *arguments: object) -> int:
    return run(PYTHON, "-m", name, *arguments)


def setup() -> None:
    """Installe tout DANS le dossier du projet : .venv, node_modules, interface compilée."""
    if not PYTHON.exists():
        run(sys.executable, "-m", "venv", ROOT / ".venv")
    run(PYTHON, "-m", "pip", "install", "--quiet", "-e", ".[dev,ml,spade]")
    build()


def build() -> None:
    """Compile l'interface (frontend/dist)."""
    if not (FRONTEND / "node_modules").exists():
        run(NPM, "ci", "--no-fund", "--no-audit", cwd=FRONTEND)
    run(NPM, "run", "build", cwd=FRONTEND)


def data() -> None:
    """Télécharge et prépare les données (PVGIS, UCI) ; inutile pour la démo, déjà fournie."""
    run(PYTHON, "tools/prepare_data.py", *sys.argv[2:])


def train() -> None:
    """Entraîne les prévisions (dont le fédéré) puis les politiques de batterie."""
    module("sunshare.learning.forecasting.evaluate")
    module("sunshare.learning.rl.train")


def test() -> None:
    """Vérifie le style puis lance tous les tests, en parallèle."""
    module("ruff", "check", "src", "tests", "tools")
    module("pytest", "-q", "-n", "6")


def demo() -> None:
    """Lance la démo et ouvre le navigateur sur l'acte 1."""
    if not (FRONTEND / "dist" / "index.html").exists():
        build()
    port = next(p for p in range(8000, 8020) if not _busy(p))
    server = subprocess.Popen(
        [str(PYTHON), "-m", "sunshare.api.server", "--port", str(port)], cwd=ROOT, env=ENV
    )
    url = f"http://localhost:{port}"
    for _ in range(150):
        if _busy(port) or server.poll() is not None:
            break
        time.sleep(0.2)
    print(f"\nSunShare : {url}   (Ctrl+C pour arrêter)")
    webbrowser.open(url)
    try:
        server.wait()
    except KeyboardInterrupt:
        server.terminate()


def replay() -> None:
    """Fabrique demo_hors_ligne.html, la démo de secours sans serveur."""
    run(PYTHON, "tools/make_replay.py")


EXPERIMENTS = (  # evidence lit les autres résultats : elle vient après eux
    "campaigns", "objectives", "comparisons", "ablation", "privacy_attack", "decentralised_learning", "household_data", "uncertainty", "ramadan", "graph_study", "complexity", "sensitivity",
    "runner_ray", "sizing_tune", "verifications", "cheating", "evidence", "spade_demo", "plots",
)  # fmt: skip


def experiments() -> None:
    """Régénère tous les résultats et toutes les figures ; `--rapide` vérifie la chaîne en moins de 10 min."""
    folder = ROOT / "experiments" / "results"
    if "--rapide" in sys.argv:  # dossier à part : les résultats publiés ne bougent pas
        ENV["SUNSHARE_RAPIDE"] = "1"
        published, folder = folder, ROOT / "experiments" / "rapide"
        for name in ("forecasting", "rl"):  # écrits par `make train`, seulement lus ici
            shutil.copytree(published / name, folder / name, dirs_exist_ok=True)
    durations = {}
    for name in EXPERIMENTS:
        start = time.perf_counter()
        module(f"sunshare.experiments.{name}")
        durations[name] = round(time.perf_counter() - start)
    facts = {"etapes_s": durations, "total_min": round(sum(durations.values()) / 60)}
    (folder / "durees.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
    print(f"\nExpériences terminées en {facts['total_min']} min : {durations}")


def report() -> None:
    """Produit les rapports PDF datés (rapports/)."""
    run(PYTHON, "tools/make_report.py", *sys.argv[2:])


def spade() -> None:
    """Même quartier, vrais messages XMPP : compare SPADE et le bus local."""
    module("sunshare.experiments.spade_demo")


def captures() -> None:
    """Refait les captures d'écran de docs/images (teste aussi l'interface)."""
    run(PYTHON, "tools/screenshots.py")


def _busy(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(0.2)
        return probe.connect_ex(("127.0.0.1", port)) == 0


COMMANDS = {
    "setup": setup, "demo": demo, "run": demo, "test": test, "train": train, "experiments": experiments,
    "report": report, "replay": replay, "spade": spade, "data": data, "build": build, "captures": captures,
}  # fmt: skip


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("Commandes :")
        for name, function in COMMANDS.items():
            print(f"  make {name:<12} {(function.__doc__ or '').splitlines()[0]}")
        return 0 if len(sys.argv) < 2 else 1
    COMMANDS[sys.argv[1]]()
    return 0


if __name__ == "__main__":
    sys.exit(main())
