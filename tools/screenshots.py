"""Captures de l'interface, acte par acte, pour le README, les rapports et le guide de l'interface.

    python tools/screenshots.py [--only acte1 guide/plan] [--size 1600x900] [--out docs/images/sombre] [--theme sombre]

Les captures `guide/...` sont deux fois plus fines, recadrées sur une zone et numérotées : les numéros
sont posés d'après la position réelle des éléments dans la page, puis expliqués dans le guide.

Le niveau de lecture est « expert » par défaut : les rapports et le guide citent les codes affichés.

Le script démarre son propre serveur, pilote un vrai Chrome (Playwright), enregistre les images dans
docs/images/ (ou dans --out) et échoue si la page signale une erreur JavaScript : c'est aussi un test de bout en bout.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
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


def space(page: Page, address: str) -> None:
    """Change d'espace : « preuves », « concepts/federe », « laboratoire »..."""
    page.evaluate("address => { location.hash = '/' + address }", address)
    page.locator(".page h2, .settings").first.wait_for()
    page.wait_for_timeout(700)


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
    "acte5": lambda p: (act(p, 5, "13 h"), space(p, "concepts/federe")),
    "acte6": lambda p: act(p, 6, "10 h 15"),
    "acte6_exclus": lambda p: act(p, 6, "11 h"),
    "acte7": lambda p: act(p, 7, "23 h"),
    "acte7_central": lambda p: act(p, 7, "23 h", "Centralisé"),
    "acte8": game,
    "bilan": lambda p: (click(p, "Bilan", exact=True), p.locator(".bilan").wait_for()),
    "fiche": lambda p: (act(p, 4, "20 h"), house(p, "Maison 10")),
    "marche": lambda p: (act(p, 3, "13 h"), panel(p, "Marché")),
    "messages": lambda p: (act(p, 3, "L'appel"), panel(p, "Messages")),
    "politique": lambda p: space(p, "concepts/batterie"),
    "chaine": lambda p: (space(p, "concepts/chaine"), p.locator(".chain li").first.wait_for(timeout=60_000)),
    "preuves": lambda p: (space(p, "preuves"), p.locator(".proofs").first.wait_for()),
    "graphe": lambda p: (space(p, "concepts/graphe"), p.locator(".network").first.wait_for()),
    "complexite": lambda p: (space(p, "concepts/complexite"), p.locator(".complexity").wait_for()),
    "laboratoire": lambda p: (act(p, 1, "13 h"), space(p, "laboratoire")),
    "partage": lambda p: split_screen(p),
}


# --- Captures numérotées du guide de l'interface ---------------------------------------------------------

INK, WHITE = "#191919", "#ffffff"
GUIDE_SCALE = 2  # pixels d'image par pixel d'écran : texte net une fois imprimé


@dataclass
class Shot:
    """Ce qu'une capture du guide garde (`clip`, en pixels d'écran) et les numéros à y poser."""

    clip: dict | None = None
    zones: list[tuple[int, dict]] = field(default_factory=list)  # numéro, rectangle entouré
    # numéro, point visé, position de la pastille
    points: list[tuple[int, float, float, float, float]] = field(default_factory=list)
    # ordonnée (écran) où couper une capture trop haute, remise en deux colonnes
    split: float | None = None


def box(page: Page, selector: str, nth: int = 0) -> dict:
    found = page.locator(selector).nth(nth).bounding_box()
    if found is None:
        raise ValueError(f"élément introuvable : {selector}")
    return found


def union(*boxes: dict, margin: float = 0) -> dict:
    left = min(b["x"] for b in boxes) - margin
    top = min(b["y"] for b in boxes) - margin
    right = max(b["x"] + b["width"] for b in boxes) + margin
    bottom = max(b["y"] + b["height"] for b in boxes) + margin
    return {
        "x": max(0, left),
        "y": max(0, top),
        "width": right - max(0, left),
        "height": bottom - max(0, top),
    }


def widen(clip: dict, viewport: dict, margin: float = 16) -> dict:
    """Un peu d'air autour de la zone recadrée, pour les pastilles du bord."""
    x, y = max(0, clip["x"] - margin), max(0, clip["y"] - margin)
    right = min(viewport["width"], clip["x"] + clip["width"] + margin)
    bottom = min(viewport["height"], clip["y"] + clip["height"] + margin)
    return {"x": x, "y": y, "width": right - x, "height": bottom - y}


def annotate(path: Path, shot: Shot) -> None:
    """Entoure les zones et pose des pastilles numérotées (noir et blanc : aucune couleur de l'énergie)."""
    image = Image.open(path).convert("RGB")
    draw = ImageDraw.Draw(image)
    k = GUIDE_SCALE
    origin = shot.clip or {"x": 0, "y": 0}
    font = ImageFont.truetype("segoeuib.ttf", 12 * k)
    radius = 10 * k
    pad = 6  # le cadre passe à côté du texte, jamais dessus

    def at(x: float, y: float) -> tuple[float, float]:
        return (x - origin["x"]) * k, (y - origin["y"]) * k

    def badge(x: float, y: float, number: int) -> None:
        x = min(max(x, radius + 2), image.width - radius - 2)
        y = min(max(y, radius + 2), image.height - radius - 2)
        draw.ellipse(
            [x - radius - 2 * k, y - radius - 2 * k, x + radius + 2 * k, y + radius + 2 * k], fill=WHITE
        )
        draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=INK)
        draw.text((x, y + k), str(number), fill=WHITE, font=font, anchor="mm")

    frames = []
    for number, zone in shot.zones:
        x0, y0 = at(zone["x"] - pad, zone["y"] - pad)
        x1, y1 = at(zone["x"] + zone["width"] + pad, zone["y"] + zone["height"] + pad)
        frames.append((number, x0, y0))
        draw.rounded_rectangle([x0, y0, x1, y1], radius=8 * k, outline=WHITE, width=4 * k)
        draw.rounded_rectangle([x0, y0, x1, y1], radius=8 * k, outline=INK, width=2 * k)
    for _, x, y, bx, by in shot.points:
        (px, py), (bx, by) = at(x, y), at(bx, by)
        draw.line([px, py, bx, by], fill=WHITE, width=4 * k)
        draw.line([px, py, bx, by], fill=INK, width=2 * k)
        draw.ellipse([px - 4 * k, py - 4 * k, px + 4 * k, py + 4 * k], fill=INK, outline=WHITE, width=k)
    for number, x0, y0 in frames:
        badge(x0, y0, number)
    for number, _, _, bx, by in shot.points:
        badge(*at(bx, by), number)
    if shot.split:
        cut = round(at(0, shot.split)[1])
        top, bottom = image.crop((0, 0, image.width, cut)), image.crop((0, cut, image.width, image.height))
        image = Image.new("RGB", (2 * image.width + 24 * k, max(top.height, bottom.height)), WHITE)
        image.paste(top, (0, 0))
        image.paste(bottom, (top.width + 24 * k, 0))
    image.save(path, optimize=True)


def guide_plan(page: Page) -> Shot:
    """L'écran entier, découpé en huit zones."""
    act(page, 3, "L'appel")
    zones = [
        ".topbar",
        ".story",
        ".counters",
        ".map",
        ".dashboard",
        ".legend",
        ".bottom .event",
        ".bottom nav",
    ]
    return Shot(zones=[(n, box(page, s)) for n, s in enumerate(zones, 1)])


def guide_header(page: Page) -> Shot:
    """Le bandeau du haut et celui de l'acte, de près : un écran étroit les rend lisibles sur une page."""
    page.set_viewport_size({"width": 1340, "height": 900})
    act(page, 3, "L'appel")
    click(page, "Que regarder ?")
    page.wait_for_timeout(300)
    acts = union(*(box(page, ".story nav .act:not(.wide)", k) for k in range(8)))
    parts = [
        box(page, ".spaces"), box(page, ".reading"), acts, box(page, ".story nav .act.wide"),
        box(page, ".story-line h2"), box(page, ".clock"), box(page, ".arc"), box(page, ".weather"),
        box(page, ".tariff"), box(page, ".player"), union(*(box(page, ".story-text p", k) for k in range(2))),
        box(page, ".story-text .watch"), box(page, ".moments"), box(page, ".story-actions .row"),
    ]  # fmt: skip
    return Shot(clip=union(box(page, ".topbar"), box(page, ".story")), zones=list(enumerate(parts, 1)))


TILES_JS = """() => [...document.querySelectorAll('.map .tile')].map(g => {
  const shape = g.querySelector('rect'), r = shape.getBoundingClientRect();
  const fills = [...g.querySelectorAll('rect')].map(x => x.getAttribute('fill'));
  return {label: g.getAttribute('aria-label'), x: r.x, y: r.y, w: r.width, h: r.height,
    fill: shape.getAttribute('fill'), stroke: shape.getAttribute('stroke'), battery: fills.includes('var(--battery)'),
    panel: fills.includes('var(--solar)'), lost: [...g.querySelectorAll('title')].some(t => t.textContent === 'Soleil perdu'),
    car: !!g.querySelector('path[d^="M3 0v3"]'), carOn: !!g.querySelector('path[d^="M3 0v3"][fill="var(--ink)"]'),
    vital: (g.getAttribute('aria-label') || '').includes('charge vitale')};
})"""


LINES_JS = """color => [...document.querySelectorAll('.map line')].filter(e => e.getAttribute('stroke') === color)
  .map(e => { const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; })"""


def longest_line(page: Page, color: str, inside: dict, at: float) -> tuple[float, float] | None:
    """Un point d'un flux de cette couleur, pris sur son plus long segment visible dans la capture."""
    lines = [
        line
        for line in page.evaluate(LINES_JS, color)
        if inside["x"] < line["x"] and line["x"] + line["w"] < inside["x"] + inside["width"]
        and inside["y"] < line["y"] and line["y"] + line["h"] < inside["y"] + inside["height"]
    ]  # fmt: skip
    if not lines:
        return None
    line = max(lines, key=lambda e: max(e["w"], e["h"]))
    return line["x"] + line["w"] * at, line["y"] + line["h"] * at


def guide_houses(page: Page) -> Shot:
    """Ce que l'on lit sur une maison : fond, contour, panneau, prise, croix, batterie, flux."""
    act(page, 2, "13 h")
    tiles = page.evaluate(TILES_JS)
    rows = sorted({round(t["y"]) for t in tiles})[:2]
    top = [t for t in tiles if round(t["y"]) in rows]
    used: set[str] = set()

    def pick(test) -> dict | None:
        for tile in sorted(top, key=lambda t: (t["label"] in used, t["y"], t["x"])):
            if test(tile):
                used.add(tile["label"])
                return tile
        return None

    purple = "var(--solidarity)"
    unit = top[0]["w"] / 78  # une tuile mesure 78 x 62 unités du plan (map/layout.ts)
    wanted = [  # numéro, ce que la tuile doit montrer, point visé (unités de la tuile)
        (1, lambda t: t["fill"] == "var(--sun-soft)" and t["battery"], (46, 38)),
        (2, lambda t: t["fill"] == "var(--buy-soft)" and t["stroke"] != purple, (46, 38)),
        (3, lambda t: t["stroke"] == purple and t["fill"] == "var(--surface)", (0, 20)),
        (4, lambda t: t["panel"] and not t["lost"], (61, 13)),
        (5, lambda t: t["lost"], (61, 13)),
        (6, lambda t: t["car"], (61.5, 31.5)),
        (7, lambda t: t["vital"], (42, 19)),
        (8, lambda t: t["battery"], (39, 55)),
    ]
    points = []
    for number, test, (ux, uy) in wanted:
        tile = pick(test)
        if tile:  # la pastille se pose dans la rue au-dessus de la tuile, le trait descend vers l'élément
            x, y = tile["x"] + ux * unit, tile["y"] + uy * unit
            points.append((number, x, y, x + (-14 if ux == 0 else 0), tile["y"] - 22))
    map_box = box(page, ".map")
    first = min(t["y"] for t in top)
    last = max(t["y"] + t["h"] for t in top)
    top_y = max(map_box["y"] + 16, first - 46)  # sans les compteurs au-dessus du plan
    clip = {"x": map_box["x"], "y": top_y, "width": map_box["width"], "height": last - top_y + 34}
    for number, color, at in ((9, "var(--p2p)", 0.8), (10, "var(--grid)", 0.3)):
        found = longest_line(page, color, clip, at)
        if found:
            points.append((number, *found, found[0] + 18, found[1] + 24))
    return Shot(clip=clip, points=points)


def guide_nodes(page: Page) -> Shot:
    """Réseau, transformateur, batterie commune et étiquettes de messages, à l'heure de l'appel d'offres."""
    act(page, 3, "L'appel")
    grid = box(page, '.map [aria-label^="Réseau national"]')
    transformer = box(page, '.map [aria-label^="Transformateur"]')
    battery = box(page, '.map [aria-label^="Batterie commune"]')
    map_box = box(page, ".map")
    tiles = page.evaluate(TILES_JS)
    left = min(t["x"] for t in tiles)
    clip = union(grid, battery, {"x": left, "y": map_box["y"], "width": 330, "height": 10}, margin=34)
    clip["y"] = map_box["y"]
    clip["height"] = battery["y"] + battery["height"] + 40 - clip["y"]
    unit = transformer["width"] / 124  # une boîte mesure 124 x 92 unités (map/Equipment.tsx)
    chips = page.evaluate("""() => [...document.querySelectorAll('.map text.chip')].map(t => {
        const r = t.parentNode.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height, text: t.textContent}; })""")
    visible = [c for c in chips if clip["x"] < c["x"] and c["x"] + c["w"] < clip["x"] + clip["width"] - 20]
    cfp = next(c for c in visible if c["text"] == "CFP")
    asked = next(c for c in visible if c["text"] == "PROPOSE")
    refused = next((c for c in visible if c["text"] == "REFUSE"), None)
    beside = transformer["x"] - 18  # pastilles dans la marge de gauche, traits horizontaux
    tx, ty = transformer["x"], transformer["y"]
    points = [
        (1, grid["x"] + grid["width"] / 2, grid["y"] + 16 * unit, grid["x"] - 18, grid["y"] + 16 * unit),
        (2, tx + 14 * unit, ty + 36 * unit, beside, ty + 36 * unit),
        (3, tx + 88.9 * unit, ty + 49 * unit, tx + transformer["width"] + 26, ty + 40 * unit),
        (4, tx + 14 * unit, ty + 56.5 * unit, beside, ty + 58 * unit),
        (5, tx + 16 * unit, ty + 78 * unit, beside, ty + 80 * unit),
        (6, cfp["x"] + cfp["w"], cfp["y"] + cfp["h"] / 2, cfp["x"] + cfp["w"] + 40, cfp["y"] - 8),
        (
            7,
            battery["x"] + 14 * unit,
            battery["y"] + 56.5 * unit,
            battery["x"] - 18,
            battery["y"] + 56.5 * unit,
        ),
        (8, asked["x"] + asked["w"] / 2, asked["y"], asked["x"] + asked["w"] / 2 + 26, asked["y"] - 16),
    ]
    if refused:
        points.append(
            (
                9,
                refused["x"] + refused["w"] / 2,
                refused["y"],
                refused["x"] + refused["w"] / 2 + 26,
                refused["y"] - 16,
            )
        )
    blue = longest_line(page, "var(--battery)", clip, 0.5)
    if blue:
        points.append((10, *blue, blue[0] + 22, blue[1] - 22))
    return Shot(clip=clip, points=points)


def guide_hover(page: Page) -> Shot:
    act(page, 2, "13 h")
    tiles = page.evaluate(TILES_JS)
    seller = next(t for t in tiles if t["fill"] == "var(--sun-soft)" and t["label"].startswith("Maison 4"))
    page.mouse.move(seller["x"] + seller["w"] / 2, seller["y"] + seller["h"] / 2)
    page.wait_for_timeout(700)
    return Shot(clip=box(page, ".map"))


def guide_card(page: Page) -> Shot:
    page.set_viewport_size({"width": 1600, "height": 1500})
    act(page, 3, "13 h")
    house(page, "Maison 4")
    page.wait_for_timeout(500)
    card = ".house-card"
    messages = box(page, f"{card} ul.acl")
    messages["height"] = min(messages["height"], 150)
    parts = [
        union(box(page, f"{card} header"), box(page, f"{card} blockquote")), box(page, f"{card} .facts"),
        box(page, f"{card} .card-chart", 0), box(page, f"{card} .card-chart", 1), box(page, f"{card} .planning"),
        box(page, f"{card} table"), messages,
    ]  # fmt: skip
    clip = box(page, card)
    clip["height"] = messages["y"] + messages["height"] + 14 - clip["y"]
    split = box(page, f"{card} h3", 1)["y"] - 12  # avant « Ses appareils »
    return Shot(clip=clip, zones=list(enumerate(parts, 1)), split=split)


def drawer(setup):
    """Un panneau du bas, recadré sur lui-même, sur un écran étroit pour que son texte reste lisible."""

    def shot(page: Page) -> Shot:
        page.set_viewport_size({"width": 1200, "height": 900})
        setup(page)
        page.wait_for_timeout(600)
        return Shot(clip=box(page, ".drawer"))

    return shot


def reading(address: str, selector: str):
    """Une partie d'un espace de lecture ou du Laboratoire."""

    def shot(page: Page) -> Shot:
        page.set_viewport_size({"width": 1280, "height": 1300})
        space(page, address)
        page.locator(selector).first.wait_for()
        page.wait_for_timeout(900)
        clip = union(box(page, selector), margin=14)
        clip["height"] = min(clip["height"], 1300 - clip["y"])
        return Shot(clip=clip)

    return shot


def three_d(page: Page) -> Shot:
    act(page, 7, "23 h")
    click(page, "3D", exact=True)
    page.locator(".scene canvas").wait_for()
    click(page, "Ensemble", exact=True)
    page.wait_for_timeout(1500)
    return Shot(clip=box(page, ".quarter"))


def tutorial(page: Page) -> Shot:
    click(page, "Tutoriel", exact=True)
    page.get_by_role("tab", name="Jouer").click()
    page.locator(".tasks li").first.wait_for()
    page.wait_for_timeout(300)
    return Shot(clip=box(page, ".dialog"))


def guide_bilan(page: Page) -> Shot:
    click(page, "Bilan", exact=True)
    page.locator(".bilan").wait_for(timeout=60_000)
    return Shot(clip=box(page, ".dialog"))


def guide_game_plan(page: Page) -> Shot:
    page.locator(".story nav .act").nth(7).click()
    page.get_by_role("button", name="Commencer la journée").wait_for()
    panel_box = box(page, ".house-card.game")
    sliders = union(*(box(page, ".game .slider", k) for k in range(page.locator(".game .slider").count())))
    parts = [
        box(page, ".game .card-chart"),
        box(page, ".game p.muted"),
        sliders,
        box(page, ".game button.big"),
    ]
    return Shot(clip=panel_box, zones=list(enumerate(parts, 1)))


def guide_game_round(page: Page) -> Shot:
    page.locator(".story nav .act").nth(7).click()
    click(page, "Commencer la journée")
    for choice in ("Attendre", "Charger"):
        page.wait_for_function("() => !document.querySelector('.actions button')?.disabled", timeout=20_000)
        page.locator(".actions button", has_text=choice).first.click()
        page.wait_for_timeout(300)
    page.wait_for_function("() => !document.querySelector('.actions button')?.disabled", timeout=20_000)
    page.wait_for_timeout(400)
    parts = [
        box(page, ".game .card-chart"),
        box(page, ".game h3", 1),
        box(page, ".game .actions"),
        box(page, ".game dl.facts"),
    ]
    if page.locator(".game blockquote").count():
        parts.append(box(page, ".game blockquote"))
    return Shot(clip=union(box(page, ".house-card.game"), box(page, ".map")), zones=list(enumerate(parts, 1)))


GUIDE = {
    "guide/plan": guide_plan,
    "guide/entete": guide_header,
    "guide/maisons": guide_houses,
    "guide/noeuds": guide_nodes,
    "guide/survol": guide_hover,
    "guide/fiche": guide_card,
    "guide/marche": drawer(lambda p: (act(p, 3, "13 h"), panel(p, "Marché"))),
    "guide/messages": drawer(lambda p: (act(p, 3, "L'appel"), panel(p, "Messages"))),
    "guide/vie_privee": reading("concepts/vie-privee", "article"),
    "guide/foyers": reading("concepts/foyers", "article"),
    "guide/triche": reading("concepts/triche", "article"),
    "guide/ramadan": reading("concepts/ramadan", "article"),
    "guide/federe": reading("concepts/federe", "article"),
    "guide/politique": reading("concepts/batterie", "article"),
    "guide/chaine": reading("concepts/chaine", "article"),
    "guide/trois_d": three_d,
    "guide/tutoriel": tutorial,
    "guide/graphe": reading("concepts/graphe", ".two-graphs"),
    "guide/echelle": reading("concepts/complexite", "article"),
    "guide/preuves": reading("preuves", ".proofs-page > section"),
    "guide/reglages": reading("laboratoire", ".settings"),
    "guide/bilan": guide_bilan,
    "guide/jeu_plan": guide_game_plan,
    "guide/jeu_tour": guide_game_round,
    "guide/acte6_sans": lambda p: act(p, 6, "11 h", "Sans réputation"),
}


def split_screen(page: Page) -> None:
    space(page, "laboratoire")
    page.get_by_label("Organisation du quartier").select_option("C1")
    page.get_by_label("Comparer côte à côte").select_option("C6")
    click(page, "Lancer cette journée")
    page.wait_for_function("() => document.querySelectorAll('.map').length === 2")
    page.wait_for_timeout(900)
    click(page, "Lecture", exact=True)
    page.wait_for_timeout(6500)
    click(page, "Pause", exact=True)
    page.wait_for_timeout(400)


def main() -> int:
    global IMAGES
    parser = argparse.ArgumentParser(description="Captures de l'interface")
    parser.add_argument("--only", nargs="*", default=list(SHOTS) + list(GUIDE))
    parser.add_argument("--size", default="1600x900")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--theme", default="clair", choices=["clair", "sombre"])
    parser.add_argument("--level", default="expert", choices=["simple", "expert"])
    parser.add_argument("--out", type=Path, default=IMAGES, help="dossier des images")
    args = parser.parse_args()
    IMAGES = args.out.resolve()
    width, height = map(int, args.size.split("x"))
    (IMAGES / "guide").mkdir(parents=True, exist_ok=True)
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
                scale = GUIDE_SCALE if name in GUIDE else 1
                page = browser.new_page(
                    viewport={"width": width, "height": height}, device_scale_factor=scale
                )
                page.add_init_script(
                    f"localStorage.setItem('sunshare-theme', '{args.theme}');"
                    f"localStorage.setItem('sunshare-niveau', '{args.level}');"
                    "localStorage.setItem('sunshare-tutoriel', 'oui')"
                )
                page.on("pageerror", lambda e, n=name: errors.append(f"{n} : {e}"))
                page.on("console", lambda m, n=name: m.type == "error" and errors.append(f"{n} : {m.text}"))
                try:
                    page.goto(url)
                    page.locator(".story").wait_for()
                    page.wait_for_timeout(400)
                    shot = (GUIDE.get(name) or SHOTS[name])(page)
                    path = IMAGES / f"{name}.png"
                    if isinstance(shot, Shot) and shot.clip and (shot.zones or shot.points):
                        shot.clip = widen(shot.clip, page.viewport_size)
                    page.screenshot(path=path, clip=shot.clip if isinstance(shot, Shot) else None)
                    if isinstance(shot, Shot) and (shot.zones or shot.points):
                        annotate(path, shot)
                    print("capture", name, flush=True)
                except Exception as error:  # noqa: BLE001 (on veut la liste complète des échecs)
                    errors.append(f"{name} : {str(error).splitlines()[0]}")
                    page.screenshot(path=IMAGES / f"_echec_{name.replace('/', '_')}.png")
                page.close()
            browser.close()
    finally:
        server.terminate()
    for error in errors:
        print("ERREUR", error)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
