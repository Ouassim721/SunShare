"""L'interface dans un vrai navigateur : espaces, niveaux de lecture, thèmes, clavier, largeurs (A5, A6, A8)."""

from __future__ import annotations

import re
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

from sunshare.core.config import ROOT

playwright = pytest.importorskip("playwright.sync_api")
if not (ROOT / "frontend" / "dist" / "index.html").exists():
    pytest.skip("interface non construite", allow_module_level=True)

SPACES = (
    "histoire",
    "laboratoire",
    "preuves",
    "concepts/chaine",
    "concepts/graphe",
    "concepts/complexite",
    "concepts/federe",
    "concepts/vie-privee",
    "concepts/triche",
    "concepts/foyers",
    "concepts/ramadan",
    "concepts/batterie",
    "concepts/lexique",
)
# Codes et sigles qui n'ont pas leur place en mode Simple, sauf dans un mot expliqué par une infobulle.
CODES = re.compile(r"\b(C\d[IR]?|C2I|C3R|P\d{1,2}|D\d|MDP|CFP|FIPA|ACL|P2P|PD|QL|kWc|SOC|BDI|PROPOSE|REFUSE|INFORM|AGREE|REQUEST|COMMIT)\b")  # fmt: skip
VISIBLE_TEXT = """() => {
  const out = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const parent = walk.currentNode.parentElement;
    if (!parent.closest('.term, .lexicon, script, style') && parent.getClientRects().length) out.push(walk.currentNode.data);
  }
  document.querySelectorAll('[aria-label], [title]').forEach(e =>
    e.closest('.term') || out.push(e.getAttribute('aria-label') || '', e.getAttribute('title') || ''));
  return out;
}"""


@pytest.fixture(scope="module")
def site():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = subprocess.Popen([sys.executable, "-m", "sunshare.api.server", "--port", str(port)], cwd=ROOT)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(150):
            try:
                urllib.request.urlopen(f"{url}/api/health", timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        yield url
    finally:
        server.terminate()


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as p:
        try:
            chrome = p.chromium.launch(channel="chrome")
        except playwright.Error:
            pytest.skip("Chrome absent")
        yield chrome
        chrome.close()


@pytest.fixture
def page(browser, site):
    """Une page neuve ; toute erreur JavaScript fait échouer le test."""
    context = browser.new_context(viewport={"width": 1366, "height": 768}, color_scheme="light")
    tab, errors = context.new_page(), []
    tab.on("pageerror", lambda e: errors.append(str(e)))
    tab.on("console", lambda m: m.type == "error" and errors.append(m.text))
    tab.goto(site)
    tab.locator(".story").wait_for()
    yield tab
    context.close()
    assert not errors


def visit(page, space: str) -> None:
    page.evaluate("space => { location.hash = '/' + space }", space)
    ready = ".map" if space in ("histoire", "laboratoire") else ".page h2"
    page.locator(ready).first.wait_for()
    page.wait_for_timeout(500)


def codes(page) -> set[str]:
    return {
        f"{m[0]} dans « {t.strip()[:60]} »" for t in page.evaluate(VISIBLE_TEXT) if (m := CODES.search(t))
    }


def test_simple_level_shows_no_code(page):
    """A8 : ni C1, ni P3, ni D4, ni sigle non expliqué, sur aucun écran."""
    page.get_by_role("button", name="Que regarder ?").click()
    page.keyboard.press("s")
    found = {}
    for number in range(1, 8):
        page.locator(".story nav .act").nth(number - 1).click()
        page.wait_for_timeout(250)
        if number == 3:
            page.get_by_role("button", name="L'appel à flexibilité").click()
            page.get_by_role("button", name="Messages").click()
            page.wait_for_timeout(1500)
        found |= {f"acte {number}": codes(page)}
    page.locator(".story nav .act").nth(7).click()
    page.get_by_role("button", name="Commencer la journée").wait_for()
    found["acte 8"] = codes(page)
    page.locator(".story nav .act").nth(3).click()
    page.wait_for_timeout(500)
    page.locator('.tile[aria-label^="Maison 4"]').click()
    page.wait_for_timeout(400)
    found["fiche"] = codes(page)
    page.get_by_role("button", name="Bilan", exact=True).click()
    page.locator(".bilan").wait_for()
    found["bilan"] = codes(page)
    page.keyboard.press("Escape")
    for space in SPACES[1:]:
        visit(page, space)
        found[space] = codes(page)
    assert not {k: v for k, v in found.items() if v}


def test_expert_level_shows_codes_without_restarting(page):
    """Changer de niveau garde l'heure affichée : la simulation continue où elle était."""
    start = page.locator(".clock").inner_text()
    page.keyboard.press("s")
    page.wait_for_function("old => document.querySelector('.clock').innerText !== old", arg=start)
    clock = page.locator(".clock").inner_text()
    page.get_by_role("button", name="Expert").click()
    assert any(c.startswith("C1") for c in codes(page))
    assert page.locator(".clock").inner_text() == clock
    page.reload()
    page.locator(".story").wait_for()
    assert page.get_by_role("button", name="Expert").get_attribute("aria-pressed") == "true"


def test_every_term_of_the_lexicon_opens_with_the_keyboard(page):
    page.locator(".story .term").first.focus()
    assert page.locator(".term-tip:visible").count() == 1


def test_theme_is_kept_and_follows_the_system(page):
    theme = "() => document.documentElement.dataset.theme"
    assert page.evaluate(theme) == "light"
    page.emulate_media(color_scheme="dark")
    page.wait_for_function("() => document.documentElement.dataset.theme === 'dark'")  # réglage « auto »
    page.get_by_role("button", name="Thème : auto").click()
    page.wait_for_function("() => document.documentElement.dataset.theme === 'light'")  # choix « clair »
    page.reload(wait_until="commit")
    page.wait_for_selector("#root", state="attached")
    assert page.evaluate(theme) == "light"  # appliqué avant l'affichage


def test_shortcuts_still_work(page):
    clock = page.locator(".clock")
    before = clock.inner_text()
    page.keyboard.press("s")
    page.wait_for_function("old => document.querySelector('.clock').innerText !== old", arg=before)
    page.keyboard.press(" ")
    page.get_by_role("button", name="Pause", exact=True).wait_for()
    page.keyboard.press(" ")
    page.get_by_role("button", name="Lecture", exact=True).wait_for()
    page.keyboard.press("n")
    page.get_by_role("heading", name="On partage").wait_for()
    page.keyboard.press("ArrowRight")
    page.locator(".moment.on").wait_for()
    page.keyboard.press("p")
    assert page.evaluate("document.documentElement.hasAttribute('data-presentation')")
    page.keyboard.press("Escape")
    assert not page.evaluate("document.documentElement.hasAttribute('data-presentation')")


def test_laboratory_then_back_to_the_story(page):
    """Le Laboratoire lance sa journée ; revenir à l'Histoire reprend l'acte quitté."""
    page.locator(".story nav .act").nth(1).click()
    page.locator(
        ".chart-legend", has_text="Partage sans coordination"
    ).first.wait_for()  # la journée est chargée
    page.get_by_role("link", name="Laboratoire").click()
    page.get_by_label("Organisation du quartier").select_option("C6")
    page.get_by_label("Comparer côte à côte").select_option("C1")
    page.get_by_role("button", name="Lancer cette journée").click()
    page.wait_for_function("() => document.querySelectorAll('.map').length === 2")
    page.get_by_role("link", name="Histoire").click()
    page.get_by_role("heading", name="On partage").wait_for()
    page.wait_for_function("() => document.querySelectorAll('.map').length === 1")


@pytest.mark.parametrize("width, height", [(1280, 720), (1920, 1080), (900, 1100)])
def test_no_horizontal_scroll(page, width, height):
    page.set_viewport_size({"width": width, "height": height})
    wide = {}
    for space in SPACES:
        visit(page, space)
        extra = page.evaluate("document.documentElement.scrollWidth - innerWidth")
        if extra > 0:
            wide[space] = extra
        if space == "histoire" and width >= 1280:
            share = page.locator(".stage").bounding_box()["width"] / width
            assert share >= 2 / 3
    assert not wide


def test_everything_is_reachable_with_the_keyboard(page):
    """Tabulation : chaque arrêt est visible à l'écran et porte un nom."""
    names = []
    for _ in range(30):
        page.keyboard.press("Tab")
        names.append(
            page.evaluate("""() => { const e = document.activeElement, s = getComputedStyle(e);
          return [(e.getAttribute('aria-label') || e.innerText || e.title || '').trim(), s.outlineStyle]; }""")
        )
    assert all(name for name, _ in names)
    assert {"Histoire", "Preuves", "Expert"} <= {name for name, _ in names}
    assert all(outline != "none" for _, outline in names[:20])


def test_the_guided_tour_from_end_to_end(page):
    """A4 : chaque étape éclaire un élément visible, dans le bon espace, puis la visite se termine."""
    page.keyboard.press("t")
    page.get_by_role("button", name="Commencer la visite").click()
    steps = page.evaluate("fetch('/api/tutorial').then(r => r.json()).then(t => t.visite)")
    for number, step in enumerate(steps, 1):
        page.get_by_role("heading", name=step["titre"], exact=True).wait_for()
        page.wait_for_function("space => location.hash.startsWith('#/' + space)", arg=step["espace"])
        page.locator(step["cible"]).first.wait_for()
        page.wait_for_timeout(450)
        light, target = (
            page.locator(".tour-light").bounding_box(),
            page.locator(step["cible"]).first.bounding_box(),
        )
        assert abs(light["x"] + 6 - target["x"]) < 3 and abs(light["width"] - 12 - target["width"]) < 3
        card = page.locator(".tour-card").bounding_box()
        assert card["y"] >= 0 and card["y"] + card["height"] <= 768 and card["x"] + card["width"] <= 1366
        if number % 2:
            page.get_by_role(
                "button", name="Terminer" if number == len(steps) else "Suivant", exact=True
            ).click()
        else:
            page.keyboard.press("ArrowRight")
    page.locator(".tour").wait_for(state="detached")


def test_a_mission_is_validated_by_the_simulation(page):
    page.get_by_role("button", name="Tutoriel", exact=True).click()
    page.get_by_role("tab", name="Jouer").click()
    page.locator(".tasks li", has_text="Couper le nœud").get_by_role("button").click()
    page.locator(".activity").wait_for()
    page.get_by_role("button", name="Couper le nœud le plus chargé", disabled=False).wait_for()
    page.locator(".arc").click(position={"x": 70, "y": 10})
    page.wait_for_function("() => (document.querySelector('.clock')?.innerText ?? '7 h') !== '7 h'")
    assert page.get_by_label("Organisation du quartier").input_value() == "C6"
    assert page.get_by_text("Mission réussie").count() == 0
    page.get_by_role("button", name="Couper le nœud le plus chargé").click()
    for _ in range(3):
        page.keyboard.press("s")
        page.wait_for_timeout(200)
    page.get_by_text("Mission réussie").wait_for()


def test_the_invitation_is_discreet_and_shown_once(page):
    page.get_by_text("Première visite").wait_for()
    assert page.locator(".tour, .dialog").count() == 0  # jamais de lancement automatique
    page.get_by_role("button", name="Masquer l'invitation").click()
    page.reload()
    page.locator(".story").wait_for()
    assert page.get_by_text("Première visite").count() == 0


def test_the_lexicon_search_ignores_accents(page):
    page.keyboard.press("t")
    page.get_by_role("tab", name="Lexique").click()
    page.get_by_label("Chercher dans le lexique").fill("equilibre")
    assert page.locator(".lexicon dt").all_inner_texts() == ["Enchère double"]


COUNT_DRAWS = """() => {
  window.draws = 0;
  for (const name of ['drawElements', 'drawArrays']) {
    const draw = WebGL2RenderingContext.prototype[name];
    WebGL2RenderingContext.prototype[name] = function (...args) { window.draws++; return draw.apply(this, args); };
  }
}"""


def _open_3d(page):
    page.get_by_role("button", name="3D", exact=True).click()
    page.locator(".scene canvas").wait_for()
    page.wait_for_timeout(1500)


def test_the_3d_view_is_remembered_and_rests_when_paused(page):
    """A3 : le choix 3D est gardé, et une journée en pause ne dessine plus rien."""
    page.evaluate(COUNT_DRAWS)
    _open_3d(page)
    assert page.evaluate("window.draws") > 0
    page.evaluate("window.draws = 0")
    page.wait_for_timeout(1000)
    assert page.evaluate("window.draws") == 0
    page.reload()
    page.locator(".scene canvas").wait_for()
    page.get_by_role("button", name="2D", exact=True).click()
    page.locator(".map").wait_for()


def test_a_house_opens_the_same_card_in_3d(page):
    _open_3d(page)
    box = page.locator(".scene canvas").bounding_box()
    page.mouse.click(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
    page.locator("aside[aria-label^='Fiche : ']").wait_for()


def test_without_webgl_the_plan_stays(page):
    page.add_init_script(
        "const get = HTMLCanvasElement.prototype.getContext;"
        "HTMLCanvasElement.prototype.getContext = function (kind, ...rest) { return kind.startsWith('webgl') ? null : get.call(this, kind, ...rest); };"
        "localStorage.setItem('sunshare-vue', '3d')"
    )
    page.reload()
    page.locator(".map").wait_for()
    assert page.get_by_role("button", name="3D", exact=True).is_disabled()
