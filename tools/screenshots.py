"""Captures de l'interface, acte par acte, pour le README et les rapports.

    python tools/screenshots.py [--only acte1 acte7] [--size 1600x900]

Le script démarre son propre serveur, pilote un vrai Chrome (Playwright), enregistre les images dans
docs/images/ et échoue si la page signale une erreur JavaScript : c'est aussi un test de bout en bout.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "docs" / "images"
PORT = 8011


def click(page: Page, name: str, exact: bool = False) -> None:
    page.get_by_role("button", name=name, exact=exact).first.click()


def wait_paused(page: Page, moment: str = "") -> None:
    """Attend l'heure annoncée par le moment choisi (« 13 h : ... »), puis la fin de la lecture."""
    hour = "6 h 45" if moment.startswith("Fin") else (re.match(r"\d+ h( \d+)?", moment) or [""])[0]
    if hour:
        script = "hour => document.querySelector('.clock')?.textContent.replace(/\\s+/g, ' ').trim() === hour"
        page.wait_for_function(script, arg=hour, timeout=60_000)
    else:  # « L'appel à flexibilité » : saut direct, sans heure connue d'avance
        page.wait_for_timeout(2_500)
    page.get_by_role("button", name="Lecture", exact=True).wait_for(timeout=60_000)
    page.wait_for_timeout(400)


def act(page: Page, number: int, moment: str | None = None, variant: str | None = None) -> None:
    page.locator(".story nav .act").nth(number - 1).click()
    page.wait_for_timeout(500)
    if variant:
        click(page, variant)
        page.wait_for_timeout(500)
    if moment:
        click(page, moment)
        wait_paused(page, moment)


def panel(page: Page, name: str, wait: int = 500) -> None:
    page.locator(".bottom nav").get_by_role("button", name=name).click()
    page.wait_for_timeout(wait)


def house(page: Page, label: str) -> None:
    page.locator(f'.tile[aria-label^="{label}"]').click()
    page.wait_for_timeout(400)


def game(page: Page) -> None:
    page.locator(".story nav .act").nth(7).click()
    page.get_by_role("button", name="Commencer la journée").wait_for()
    page.screenshot(path=IMAGES / "acte8_plan.png")
    click(page, "Commencer la journée")
    for choice in (
        "Charger",
        "Charger",
        "Charger",
        "Décharger",
        "Vendre",
        "Décharger",
        "Attendre",
        "Attendre",
    ):
        button = page.locator(".actions button", has_text=choice).first
        page.wait_for_function("() => !document.querySelector('.actions button')?.disabled", timeout=20_000)
        button.click()
        page.wait_for_timeout(300)
    page.get_by_text("Coût de la journée").wait_for(timeout=20_000)


SHOTS = {
    "acte1": lambda p: act(p, 1, "13 h"),
    "acte1_soir": lambda p: act(p, 1, "20 h"),
    "acte2": lambda p: act(p, 2, "13 h"),
    "acte2_rebond": lambda p: act(p, 2, "22 h"),
    "acte3": lambda p: act(p, 3, "L'appel"),
    "acte3_nuit": lambda p: act(p, 3, "22 h"),
    "acte4_dons": lambda p: act(p, 4, "13 h"),
    "acte4": lambda p: act(p, 4, "Fin de journée"),
    "acte5": lambda p: (act(p, 5, "13 h"), panel(p, "Apprentissage fédéré")),
    "acte6": lambda p: act(p, 6, "10 h 15"),
    "acte6_exclus": lambda p: act(p, 6, "11 h"),
    "acte7": lambda p: act(p, 7, "23 h"),
    "acte7_central": lambda p: act(p, 7, "23 h", "Centralisé"),
    "acte8": game,
    "bilan": lambda p: (click(p, "Bilan", exact=True), p.locator(".bilan").wait_for()),
    "fiche": lambda p: (act(p, 4, "20 h"), house(p, "Maison 10")),
    "marche": lambda p: (act(p, 3, "13 h"), panel(p, "Marché")),
    "messages": lambda p: (act(p, 3, "L'appel"), panel(p, "Messages")),
    "politique": lambda p: (act(p, 4, "13 h"), panel(p, "Politique")),
    "chaine": lambda p: (
        act(p, 1, "13 h"),
        panel(p, "Chaîne"),
        p.locator(".chain li").first.wait_for(timeout=60_000),
    ),
    "controles": lambda p: (act(p, 1, "13 h"), panel(p, "Contrôles")),
    "partage": lambda p: split_screen(p),
}


def split_screen(page: Page) -> None:
    panel(page, "Contrôles")
    page.get_by_label("Configuration").select_option("C1")
    page.get_by_label("Écran partagé").select_option("C6")
    click(page, "Lancer cette journée")
    page.wait_for_timeout(900)
    page.get_by_label("Fermer le panneau").click()
    click(page, "Lecture", exact=True)
    page.wait_for_timeout(6500)
    click(page, "Pause", exact=True)
    page.wait_for_timeout(400)


def main() -> int:
    parser = argparse.ArgumentParser(description="Captures de l'interface")
    parser.add_argument("--only", nargs="*", default=list(SHOTS))
    parser.add_argument("--size", default="1600x900")
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    width, height = map(int, args.size.split("x"))
    IMAGES.mkdir(parents=True, exist_ok=True)
    url = f"http://127.0.0.1:{args.port}"
    server = subprocess.Popen(
        [sys.executable, "-m", "sunshare.api.server", "--port", str(args.port)], cwd=ROOT
    )
    errors: list[str] = []
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(f"{url}/api/health", timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            for name in args.only:
                page = browser.new_page(viewport={"width": width, "height": height})
                page.on("pageerror", lambda e, n=name: errors.append(f"{n} : {e}"))
                page.on("console", lambda m, n=name: m.type == "error" and errors.append(f"{n} : {m.text}"))
                try:
                    page.goto(url)
                    page.locator(".story").wait_for()
                    page.wait_for_timeout(400)
                    SHOTS[name](page)
                    page.screenshot(path=IMAGES / f"{name}.png")
                    print("capture", name, flush=True)
                except Exception as error:  # noqa: BLE001 (on veut la liste complète des échecs)
                    errors.append(f"{name} : {str(error).splitlines()[0]}")
                    page.screenshot(path=IMAGES / f"_echec_{name}.png")
                page.close()
            browser.close()
    finally:
        server.terminate()
    for error in errors:
        print("ERREUR", error)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
