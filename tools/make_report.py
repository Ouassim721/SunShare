"""Fabrique les rapports PDF datés (§14.2) : Markdown + résultats mesurés -> Typst -> PDF.

    make report                      tous les rapports
    make report problemes            seulement ceux dont le nom contient « problemes »

Les textes sont dans `rapports/src/*.md`. Aucun chiffre de résultat n'y est recopié à la main : ils
contiennent des champs Jinja remplis depuis `experiments/results/`. Exemples :

    {{ v("configurations", ETE, "C6", "autoconsommation_pct") }}      moyenne ± écart-type
    {{ m("triche", "tricheurs", "Avec réputation", "pertes_triche_dh_j", 1) }}      moyenne seule
    {{ code("src/sunshare/learning/federated/parameter_server.py", "federated_average") }}

En-tête facultatif : `figures: fixes` garde chaque image à côté du texte qui l'explique (un guide),
`markdown: docs/x.md` écrit aussi le texte en Markdown, avec des chemins d'images corrigés.

Un champ sans donnée arrête la génération : on n'invente jamais un résultat (§9.2). Les documents de
`rapports/src/markdown/` (README, bilan, impact...) suivent la même règle et restent en Markdown.
"""

from __future__ import annotations

import ast
import json
import os
import re
import sys
import textwrap
from datetime import UTC, date, datetime, time
from pathlib import Path

import jinja2
import pandas as pd
import typst
import yaml
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sunshare.core.config import RESULTS_DIR  # noqa: E402
from sunshare.experiments.objectives import SUMMER, WINTER, Campaign, fr  # noqa: E402

SOURCES, OUTPUT = ROOT / "rapports" / "src", ROOT / "rapports"
NBSP, THIN = "\u00a0", "\u202f"


# --- 1. Champs calculés --------------------------------------------------------------------------------


def context() -> dict:
    """Fonctions et données utilisables dans les textes."""
    campaign = Campaign()

    def read(*parts: str) -> dict | list:
        return json.loads(RESULTS_DIR.joinpath(*parts).read_text(encoding="utf-8"))

    def mean(experience, scenario, variant, key, digits=0):
        return fr(campaign.mean(experience, scenario, variant, key), digits)

    def spread(experience, scenario, variant, key, digits=0):
        return campaign.show(experience, scenario, variant, key, digits=digits)

    def table(experience, scenario, columns, variants=None):
        """Tableau Markdown : une ligne par variante ; columns = [(titre, indicateur, décimales)]."""
        part = campaign.runs.loc[(experience, scenario)]
        order = variants or list(dict.fromkeys(_order(experience) + list(part.index.unique())))
        order = [o for o in order if o in part.index]
        lines = ["| | " + " | ".join(c[0] for c in columns) + " |", "|---|" + "---|" * len(columns)]
        for variant in order:
            cells = [mean(experience, scenario, variant, key, digits) for _, key, digits in columns]
            lines.append(f"| {variant} | " + " | ".join(cells) + " |")
        return "\n".join(lines)

    def checked(part: str, key: str, digits: int = 0, **where) -> str:
        """Une mesure de experiments/verifications.py : la seule ligne qui correspond aux filtres."""
        lines = read("verifications", f"{part}.json")["lignes"]
        (line,) = [x for x in lines if all(x[k] == v for k, v in where.items())]
        return fr(line[key], digits)

    reference = pd.read_csv(ROOT / "experiments" / "reference" / "v1" / "campaign" / "summary.csv")

    reference = reference.set_index(["experience", "scenario", "variante"])

    def before(experience, scenario, variant, key) -> float:
        """Moyenne de la version 1, figée avant la version 2 (ADR-017)."""
        return float(reference.loc[(experience, scenario, variant), key])

    def winter_context(season: str, name: str) -> str:
        """Table apprise contre règle B1, quand on retire une nouveauté de la version 2 (verifications, hiver)."""
        duels = read("verifications", "hiver.json")["duels_contexte"]
        (duel,) = [d for d in duels if d["saison"] == season and d["contexte"] == name]
        return f"{duel['gagnes']} tirages sur {duel['tirages']}"

    scores = pd.read_csv(RESULTS_DIR / "forecasting" / "scores.csv").set_index("methode")
    offline = pd.read_csv(RESULTS_DIR / "rl" / "offline_scores.csv").set_index("politique")
    return {
        "m": mean, "avant": lambda *where: fr(before(*where[:4]), where[4]), "avant_brut": before, "etude": read, "m_brut": campaign.mean, "v": spread, "duel": campaign.duel, "table": table, "fr": fr, "code": code, "ETE": SUMMER,
        "HIVER": WINTER, "objectifs": read("campaign", "objectifs.json"), "chaine": read("campaign", "chaine.json"),
        "previsions": scores, "politiques": offline, "confidentialite": read("forecasting", "privacy.json"),
        "rl": read("rl", "facts.json"), "ray": read("ray", "benchmark.json"), "spade": read("spade", "comparaison.json"),
        "taille": read("sizing", "sizing.json"), "verif": checked, "contexte": winter_context, "tutoriel": yaml.safe_load((ROOT / "configs" / "tutorial.yaml").read_text(encoding="utf-8")), "durees": read("durees.json"), "endurance": read("verifications", "duree.json"),
    }  # fmt: skip


def _order(experience: str) -> list[str]:
    """Ordre des variantes tel qu'écrit dans le plan d'expériences."""
    plan = yaml.safe_load((ROOT / "configs" / "experiments" / "campagne.yaml").read_text(encoding="utf-8"))
    return list(plan["experiments"][experience]["variants"])


def code(path: str, name: str) -> str:
    """Extrait le vrai code d'une fonction (« Classe.methode » accepté) : jamais de copie périmée."""
    source = (ROOT / path).read_text(encoding="utf-8")
    node: ast.AST = ast.parse(source)
    for part in name.split("."):
        node = next(n for n in node.body if getattr(n, "name", None) == part)
    start = min([node.lineno] + [d.lineno for d in node.decorator_list])
    body = textwrap.dedent("\n".join(source.splitlines()[start - 1 : node.end_lineno]))
    return f"`{path.removeprefix('src/sunshare/')}` : `{name}`\n\n```python\n{body}\n```"


# --- 2. Markdown -> Typst ------------------------------------------------------------------------------


def text(value: str) -> str:
    """Texte brut pour Typst, avec la typographie française (espaces insécables, apostrophes)."""
    value = value.replace("'", "’")
    value = re.sub(r" ([:;!?%»])", NBSP + r"\1", value).replace("« ", "«" + NBSP)
    value = re.sub(r"(\d) (\d{3})(?!\d)", rf"\1{THIN}\2", value)
    value = re.sub(r"(\d) (kWh|kW|DH|h|s|min|Ko|ms|kg|€)\b", rf"\1{NBSP}\2", value)
    return f"#{literal(value)};" if value else ""


def literal(value: str) -> str:
    """Chaîne Typst entre guillemets."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def inline(tokens: list) -> str:
    """Gras, italique, code, liens et images."""
    out = []
    for t in tokens:
        if t.type == "text":
            out.append(text(t.content))
        elif t.type in ("softbreak", "hardbreak"):
            out.append(" " if t.type == "softbreak" else " \\\n")
        elif t.type == "code_inline":
            out.append(f"#raw({literal(t.content)});")
        elif t.type in ("strong_open", "em_open"):
            out.append("#strong[" if t.type == "strong_open" else "#emph[")
        elif t.type == "link_open":
            out.append(f"#link({literal(t.attrs['href'])})[")
        elif t.type in ("strong_close", "em_close", "link_close"):
            out.append("];")
        elif t.type == "image":
            width = t.attrs.get("title") or "100%"
            caption = inline(t.children or [])
            path = literal("/" + t.attrs["src"])
            out.append(f"#figure(image({path}, width: {width}), caption: [{caption}], placement: auto)")
        else:
            raise ValueError(f"élément Markdown non prévu : {t.type}")
    return "".join(out)


def blocks(tokens: list) -> str:
    """Titres, paragraphes, listes, tableaux, encadrés, code."""
    out, i = [], 0
    while i < len(tokens):
        t = tokens[i]
        kind = t.type
        if kind == "heading_open":
            out.append(f"\n#heading(level: {t.tag[1]})[{inline(tokens[i + 1].children)}]\n")
            i += 2
        elif kind == "paragraph_open":
            out.append(inline(tokens[i + 1].children) + ("\n" if t.hidden else "\n\n"))
            i += 2
        elif kind in ("bullet_list_open", "ordered_list_open"):
            end = closing(tokens, i)
            items = [blocks(part) for part in split(tokens[i + 1 : end], "list_item_open")]
            function = "list" if kind.startswith("bullet") else "enum"
            out.append(f"#{function}({', '.join(f'[{item}]' for item in items)})\n\n")
            i = end
        elif kind == "blockquote_open":
            end = closing(tokens, i)
            out.append(f"#callout[{blocks(tokens[i + 1 : end])}]\n\n")
            i = end
        elif kind == "table_open":
            end = closing(tokens, i)
            out.append(table(tokens[i:end]))
            i = end
        elif kind == "fence":
            out.append(
                t.content
                if t.info == "typst"
                else f"#raw({literal(t.content.rstrip())}, block: true, lang: {literal(t.info or 'text')})\n\n"
            )
        elif kind == "hr":
            out.append("#pagebreak(weak: true)\n")
        else:
            raise ValueError(f"bloc Markdown non prévu : {kind}")
        i += 1
    return "".join(out)


def closing(tokens: list, start: int) -> int:
    """Indice du jeton qui ferme le bloc ouvert en `start`."""
    end = tokens[start].type.replace("_open", "_close")
    return next(
        k
        for k in range(start + 1, len(tokens))
        if tokens[k].type == end and tokens[k].level == tokens[start].level
    )


def split(tokens: list, opening: str) -> list[list]:
    """Découpe une liste de jetons en ses éléments de premier niveau."""
    parts, i = [], 0
    while i < len(tokens):
        assert tokens[i].type == opening, tokens[i].type
        end = closing(tokens, i)
        parts.append(tokens[i + 1 : end])
        i = end + 1
    return parts


def table(tokens: list) -> str:
    """Tableau sobre, gardé sur une seule page s'il est court ; les colonnes longues se partagent la largeur."""
    rows, aligns = [], []
    for k, t in enumerate(tokens):
        if t.type == "tr_open":
            rows.append([])
        elif t.type in ("th_open", "td_open"):
            rows[-1].append(tokens[k + 1])
    plain = [[re.sub(r"[`*]|\]\([^)]*\)|\[", "", c.content) for c in row] for row in rows]
    widths = []
    for column in zip(*plain, strict=True):
        longest = max(len(c) for c in column)
        widths.append(
            "auto" if longest <= 22 else f"{max(1.0, (sum(map(len, column)) / len(column)) ** 0.6):.2f}fr"
        )
        numeric = all(
            re.fullmatch(r"[−\-\d\s,.%±x\u202f\u00a0]*(h|kW|kWh|DH/j|s|Ko)?", c) for c in column[1:]
        )
        aligns.append("right" if numeric else "left")
    cells = [
        f"[#strong[{inline(c.children)}]]" if r == 0 else f"[{inline(c.children)}]"
        for r, row in enumerate(rows)
        for c in row
    ]
    size = len(widths)
    body = ", ".join(cells[size:])
    return (
        f"#block(above: 1.1em, below: 1.3em, breakable: {str(len(rows) > 14).lower()})[#table(columns: ({', '.join(widths)},), align: ({', '.join(aligns)},), "
        f"table.header({', '.join(cells[:size])}), {body})]\n\n"
    )


TEMPLATE = """
#let ink = rgb("#191919")
#let muted = rgb("#666666")
#let line-color = rgb("#dcdcd8")
#set document(title: {title}, author: {authors})
#set page(paper: "a4", margin: (x: 2.2cm, top: 2.2cm, bottom: 2.1cm), footer: context [
  #set text(8.5pt, fill: muted)
  #{title} #h(1fr) #counter(page).display("1 / 1", both: true)])
#set text(font: ("Segoe UI", "Libertinus Serif"), size: 10pt, fill: ink, lang: "fr", hyphenate: false)
#set par(leading: 0.68em, spacing: 1.05em)
#set list(indent: 0.4em, spacing: 0.7em, marker: text(fill: muted)[–])
#set enum(indent: 0.4em, spacing: 0.7em)
#show heading: set text(fill: ink)
#show heading.where(level: 1): it => block(above: 2em, below: 0.9em, sticky: true, text(15pt, it.body))
#show heading.where(level: 2): it => block(above: 1.6em, below: 0.8em, sticky: true, text(11.5pt, it.body))
#show heading.where(level: 3): it => block(above: 1.3em, below: 0.7em, sticky: true, text(10pt, it.body))
#show raw: set text(font: ("Cascadia Mono", "DejaVu Sans Mono"), size: 8.6pt)
#show raw.where(block: true): it => block(width: 100%, fill: rgb("#f6f6f4"), inset: 9pt, radius: 3pt, text(7.9pt, it))
#show link: it => underline(offset: 2pt, stroke: 0.5pt + muted, it)
#show figure: set block(above: 1.3em, below: 1.4em)
#show figure.caption: it => text(8.8pt, fill: muted, it.body)
#set table(stroke: (x, y) => (bottom: if y == 0 {{ 0.9pt + ink }} else {{ 0.5pt + line-color }}), inset: (x: 5pt, y: 5pt))
#show table: set text(9pt)
#let callout(body) = block(width: 100%, stroke: (left: 2.5pt + ink), inset: (left: 11pt, y: 3pt), body)
#let etape(code, nom, solution, couleur: rgb("#f3f3f1")) = box(width: 100%, fill: couleur, radius: 4pt, inset: 7pt)[
  #set text(8.4pt); #set par(leading: 0.5em, spacing: 0.55em); #strong[#code · #nom] \\ #text(fill: muted)[#solution]]

#text(22pt, weight: "bold")[{heading}]
#v(-0.5em)
#text(11.5pt, fill: muted)[{subtitle}]
#v(0.1em)
#text(9.5pt, fill: muted)[{authors_line} · Master SDA, module IAD · {day}]
#v(0.3em)
#line(length: 100%, stroke: 0.9pt + ink)
#v(0.4em)
{outline}
{body}
"""

MONTHS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()


def save(target: Path, content: bytes) -> None:
    """Écrit seulement si le contenu change : relancer la commande ne crée pas de faux changement dans git.

    Pour un texte, les fins de ligne ne comptent pas : sous Windows, git les convertit lui-même.
    """

    def normal(data: bytes) -> bytes:
        return data if target.suffix == ".pdf" else data.replace(b"\r\n", b"\n")

    if not target.exists() or normal(target.read_bytes()) != normal(content):
        target.write_bytes(content)


def build(source: Path, variables: dict) -> Path:
    """Un fichier Markdown -> un PDF daté."""
    _, header, body = source.read_text(encoding="utf-8").split("---\n", 2)
    meta = yaml.safe_load(header)
    environment = jinja2.Environment(undefined=jinja2.StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    markdown = environment.from_string(body).render(**variables)
    day = meta.get("date") or date.today()
    authors = ["Ouassim Derja", "Badreddine Benhila"]
    document = TEMPLATE.format(
        title=literal(meta["title"]), authors="(" + ", ".join(map(literal, authors)) + ")",
        heading=text(meta["title"]), subtitle=text(meta["subtitle"]), authors_line=text(" et ".join(authors)),
        day=text(f"{day.day} {MONTHS[day.month - 1]} {day.year}"),
        outline='#outline(title: none, depth: 1, indent: 0pt)\n#v(0.6em)' if meta.get("outline") else "",
        body=blocks(MarkdownIt().enable("table").parse(markdown)),
    )  # fmt: skip
    if meta.get("figures") == "fixes":
        document = document.replace(", placement: auto)", ")")
    if meta.get("markdown"):
        markdown_copy(meta, markdown, ROOT / meta["markdown"], source)
    target = OUTPUT / f"{day.isoformat()}_{source.stem}.pdf"
    temporary = OUTPUT / f".{source.stem}.typ"
    temporary.write_text(document, encoding="utf-8")
    try:
        # Date de fabrication = date du rapport : même contenu, même PDF, octet pour octet.
        noon = int(datetime.combine(day, time(12), UTC).timestamp())
        save(target, typst.compile(str(temporary), root=str(ROOT), timestamp=noon))
    finally:
        temporary.unlink()
    return target


def markdown_copy(meta: dict, markdown: str, target: Path, source: Path) -> None:
    """Le même texte en Markdown, lisible dans l'éditeur ; les chemins partent du dossier du fichier."""

    def relative(match: re.Match) -> str:
        path = match[1]
        if re.match(r"[a-z]+:", path) or path.startswith("#"):
            return match[0]
        return "](" + os.path.relpath(ROOT / path, target.parent).replace(os.sep, "/")

    notice = f"<!-- Généré par « make report » depuis rapports/src/{source.name} : modifier ce dernier. -->\n"
    page = f"# {meta['title']}\n\n*{meta['subtitle']}*\n\n" + re.sub(r"\]\(([^)\s]+)", relative, markdown)
    save(target, (notice + page.rstrip() + "\n").encode("utf-8"))
    print(target.relative_to(ROOT))


def render_markdown(variables: dict) -> None:
    """README, bilan et documents contenant des résultats : mêmes champs calculés, sortie en Markdown."""
    folder = SOURCES / "markdown"
    environment = jinja2.Environment(undefined=jinja2.StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    for source in sorted(folder.rglob("*.md")):
        name = source.relative_to(folder)
        notice = f"<!-- Généré par « make report » depuis rapports/src/markdown/{name.as_posix()} : modifier ce dernier. -->\n"
        page = environment.from_string(source.read_text(encoding="utf-8")).render(**variables)
        save(ROOT / name, (notice + page.rstrip() + "\n").encode("utf-8"))
        print(name)


def main() -> None:
    wanted = sys.argv[1:]
    sources = [s for s in sorted(SOURCES.glob("*.md")) if not wanted or any(w in s.stem for w in wanted)]
    variables = context()
    render_markdown(variables)
    for source in sources:
        target = build(source, variables)
        print(f"{target.relative_to(ROOT)}  ({target.stat().st_size / 1024:.0f} Ko)", flush=True)


if __name__ == "__main__":
    main()
