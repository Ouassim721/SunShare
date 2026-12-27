"""Thèmes clair et sombre : contrastes, daltonisme, aucune couleur en dur (A6, §3.3)."""

from __future__ import annotations

import itertools
import re

import numpy as np
import pytest

from sunshare.core.config import ROOT

SOURCES = ROOT / "frontend" / "src"
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")
THEMES = ("light", "dark")
ENERGY = ("solar", "p2p", "battery", "solidarity", "grid", "alert")
# Matrices de Machado et al. (2009), sévérité maximale, sur des couleurs linéaires.
COLOR_BLINDNESS = {
    "deutéranopie": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "protanopie": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
}  # fmt: skip
TEXT = [  # (texte, fond) : 4,5 au moins
    *itertools.product(("ink", "muted", "alert-text"), ("page", "surface", "soft")),
    *(("ink", f) for f in ("sun-soft", "buy-soft", "best", "battery-half", "street")),
    ("on-ink", "ink"), ("on-ink", "ink-hover"), ("on-color", "battery-cell"), ("on-color", "p2p"),
    ("on-color", "alert-text"), ("alert-text", "alert-soft"),
]  # fmt: skip
SHAPES = [  # (élément graphique, fond) : 3 au moins
    *itertools.product(
        ("solar-edge", "p2p", "battery", "solidarity", "grid", "alert", "good", "warning", "off", "bar"),
        ("surface", "page"),
    ),
    *(("solar-edge", f) for f in ("sun-soft", "buy-soft")),
]  # fmt: skip


def tokens(theme: str) -> dict[str, np.ndarray]:
    css = (SOURCES / "styles.css").read_text(encoding="utf-8")
    selector = ":root {" if theme == "light" else ':root[data-theme="dark"] {'
    block = css.split(selector, 1)[1].split("}", 1)[0]
    found = re.findall(r"--([\w-]+): #([0-9a-f]{6});", block)
    return {name: np.array([int(value[i : i + 2], 16) for i in (0, 2, 4)]) / 255 for name, value in found}


def linear(color: np.ndarray) -> np.ndarray:
    return np.where(color <= 0.04045, color / 12.92, ((color + 0.055) / 1.055) ** 2.4)


def contrast(a: np.ndarray, b: np.ndarray) -> float:
    """Rapport de contraste WCAG 2."""
    low, high = sorted(float(linear(c) @ [0.2126, 0.7152, 0.0722]) for c in (a, b))
    return (high + 0.05) / (low + 0.05)


def lab(light: np.ndarray) -> np.ndarray:
    """Couleur linéaire -> CIE Lab : une distance y ressemble à une différence perçue."""
    xyz = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]) @ light
    x, y, z = np.where((t := xyz / [0.9505, 1.0, 1.089]) > 0.008856, np.cbrt(t), 7.787 * t + 16 / 116)
    return np.array([116 * y - 16, 500 * (x - y), 200 * (y - z)])


def test_both_themes_define_the_same_colors():
    light, dark = (tokens(t) for t in THEMES)
    assert light.keys() == dark.keys() and len(light) > 30


@pytest.mark.parametrize("theme", THEMES)
def test_text_and_shapes_are_readable(theme):
    color = tokens(theme)
    weak = {
        f"{a} sur {b}": round(contrast(color[a], color[b]), 2)
        for pairs, least in ((TEXT, 4.5), (SHAPES, 3.0))
        for a, b in pairs
        if contrast(color[a], color[b]) < least
    }
    assert not weak


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("vision", ["normale", *COLOR_BLINDNESS])
def test_energy_colors_stay_distinct(theme, vision):
    """Paire la plus proche : vert et rouge du thème clair (9,8). Une alerte porte toujours aussi un mot ou une icône."""
    color = tokens(theme)
    matrix = np.array(COLOR_BLINDNESS.get(vision, np.eye(3)))
    seen = {k: lab(np.clip(matrix @ linear(color[k]), 0, 1)) for k in ENERGY}
    close = {
        f"{a} / {b}": round(float(np.linalg.norm(seen[a] - seen[b])), 1)
        for a, b in itertools.combinations(ENERGY, 2)
        if np.linalg.norm(seen[a] - seen[b]) < 9
    }
    assert not close


def test_no_color_is_written_in_a_component():
    """Une couleur écrite en dur ne suivrait pas le thème : elles sont toutes dans styles.css, en tête."""
    guilty = [
        f"{path.name} : {line.strip()[:80]}"
        for path in SOURCES.rglob("*.ts*")
        for line in path.read_text(encoding="utf-8").splitlines()
        if HEX.search(line)
    ]
    css = (SOURCES / "styles.css").read_text(encoding="utf-8")
    rules = css[css.index("* { box-sizing") :]
    assert not guilty and not HEX.search(rules)


def test_the_3d_palette_only_names_real_colors():
    """La 3D relit les variables de styles.css : un nom mal écrit donnerait du blanc sans prévenir."""
    source = (SOURCES / "map3d" / "palette.ts").read_text(encoding="utf-8")
    names = re.findall(r'"([a-z0-9-]+)"', source[source.index("const NAMES") : source.index("] as const")])
    assert len(names) > 20 and set(names) <= set(tokens("clair"))
