"""Figures des résultats D1 à D9, tracées à partir des fichiers de la campagne (§9.2).

    python -m sunshare.experiments.plots        ->  docs/images/figures/*.png

Même code couleur que l'interface : une couleur = un sens (jaune solaire, vert voisins, bleu batterie,
gris réseau, violet solidaire). Les traits noirs au bout des barres montrent l'écart-type entre graines.
"""

from __future__ import annotations

import json
from collections.abc import Callable

import matplotlib
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter, MaxNLocator

from sunshare.core.config import QUICK, RESULTS_DIR, ROOT
from sunshare.experiments.objectives import fr as number

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (après le choix du moteur sans écran)

SOLAR, P2P, BATTERY, GRID, SOLIDARITY = "#eda100", "#008300", "#2a78d6", "#7a7a78", "#4a3aa7"
ALERT, INK, MUTED, LINE, SOFT = "#dc3c3d", "#191919", "#666666", "#e7e7e7", "#b9b9b5"
OUTPUT = RESULTS_DIR / "figures" if QUICK else ROOT / "docs" / "images" / "figures"
CAMPAIGN = RESULTS_DIR / "campaign"
SUMMER, WINTER = "journee_ete_ensoleillee", "journee_hiver_nuageuse"

plt.rcParams.update(
    {
        "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10.5, "text.color": INK, "axes.labelcolor": MUTED,
        "axes.edgecolor": "#bdbdb9", "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "grid.color": LINE, "grid.linewidth": 0.8, "axes.axisbelow": True, "xtick.color": MUTED,
        "ytick.color": MUTED, "axes.titlesize": 12.5, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "legend.frameon": False, "figure.dpi": 160, "savefig.bbox": "tight", "figure.constrained_layout.use": True, "axes.titlepad": 12,
    }
)  # fmt: skip


FRENCH = FuncFormatter(lambda value, _: f"{value:g}".replace("-", "−").replace(".", ","))
CODES = {
    "C0": "C0 sans solaire", "C1": "C1 statu quo", "C2": "C2 batteries seules", "C3": "C3 agrégateur central",
    "C2I": "C2I IA isolée", "C3R": "C3R IA centralisée",
    "C4": "C4 partage naïf", "C5": "C5 agents coordonnés", "C6": "C6 SunShare complet",
    "C5 sans CFP": "C5 sans coordination",
}  # fmt: skip


class Results:
    """Accès simple au tableau résumé de la campagne."""

    def __init__(self) -> None:
        self.table = pd.read_csv(CAMPAIGN / "summary.csv").set_index(["experience", "scenario", "variante"])
        self.curves = json.loads((CAMPAIGN / "courbes.json").read_text(encoding="utf-8"))

    def get(self, experience: str, scenario: str, key: str) -> tuple[list[str], np.ndarray, np.ndarray]:
        """Variantes, moyennes et écarts-types d'un indicateur."""
        part = self.table.xs((experience, scenario), level=(0, 1))
        return list(part.index), part[key].to_numpy(float), part[key + "_std"].fillna(0).to_numpy(float)

    def curve(self, experience: str, scenario: str, variant: str) -> np.ndarray:
        return np.array(self.curves[f"{experience}/{scenario}"][variant])


def bars(ax, names, means, stds, colors, unit: str, digits: int = 0) -> None:
    """Barres horizontales : valeur au bout, écart-type en trait fin."""
    y = np.arange(len(names))[::-1]
    ax.barh(y, means, height=0.56, color=colors)
    ax.errorbar(means, y, xerr=stds, fmt="none", ecolor=INK, elinewidth=1, capsize=2.5)
    top = max(float(np.max(means + stds)), 1e-9)
    for position, mean, std in zip(y, means, stds, strict=True):
        ax.text(mean + std + 0.02 * top, position, f"{number(mean, digits)} {unit}", va="center", color=INK)
    ax.set_yticks(y, [CODES.get(n, n) for n in names])
    ax.tick_params(axis="y", length=0, labelcolor=INK)
    ax.set_xlim(0, top * 1.24)
    ax.xaxis.set_major_locator(MaxNLocator(5))
    ax.xaxis.set_major_formatter(FRENCH)
    if unit == "%" and top > 60:  # un pourcentage ne dépasse pas 100
        ax.set_xticks([0, 25, 50, 75, 100])
    ax.grid(axis="y", visible=False)


def hours_axis(ax, start: int = 7) -> None:
    """Axe des heures d'une journée SunShare (de 7 h à 7 h)."""
    ticks = np.arange(0, 97, 16)
    ax.set_xticks(ticks, [f"{(start + t // 4) % 24} h" for t in ticks])
    ax.set_xlim(0, 95)


def emphasis(names: list[str], keep: set[str], color: str = INK) -> list[str]:
    """Met en valeur quelques variantes, le reste en gris."""
    return [color if n in keep else SOFT for n in names]


def d1_sharing(r: Results):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.7), sharey=True)
    for ax, scenario, title in zip(axes, (SUMMER, WINTER), ("Été ensoleillé", "Hiver nuageux"), strict=True):
        names, mean, std = r.get("configurations", scenario, "autoconsommation_pct")
        bars(ax, names[1:], mean[1:], std[1:], emphasis(names[1:], {"C6"}, P2P), "%")
        ax.set_title(title)
    fig.suptitle("Part du soleil utilisée dans le quartier", x=0.01, ha="left", fontweight="bold")
    return fig


def d2_duck(r: Results):
    fig, ax = plt.subplots(figsize=(8.6, 3.9))
    for variant, color, style, name in (
        ("C1", GRID, "--", "C1 statu quo"), ("C2", BATTERY, "-", "C2 batteries seules"), ("C6", INK, "-", "C6 SunShare"),
    ):  # fmt: skip
        ax.plot(r.curve("configurations", SUMMER, variant), style, color=color, lw=2, label=name)
    ax.axvspan(44, 60, color="#f4f4f2", zorder=0)
    ax.text(52, ax.get_ylim()[1] * 0.97, "heures de pointe", ha="center", va="top", color=MUTED, fontsize=9.5)
    ax.axhline(0, color="#bdbdb9", lw=1)
    hours_axis(ax)
    ax.set_ylabel("kW achetés au réseau")
    ax.set_title("La courbe du canard s'aplatit (journée d'été moyenne)")
    ax.legend(loc="upper right", bbox_to_anchor=(1.0, 0.9))
    return fig


def d3_rebound(r: Results):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.7), gridspec_kw={"width_ratios": [1.5, 1]})
    ax = axes[0]
    for variant, color, name in (
        ("C4", GRID, "C4 sans coordination"),
        ("C6", INK, "C6 avec coordination"),
    ):
        ax.plot(r.curve("effet_rebond", "effet_rebond_22h", variant), color=color, lw=2, label=name)
    ax.axhline(63, color=ALERT, lw=1.5, ls=(0, (6, 4)))
    ax.text(1, 65, "Capacité : 63 kW", color=INK, fontsize=9.5)
    hours_axis(ax)
    ax.axhline(0, color="#bdbdb9", lw=1)
    ax.set_ylabel("kW achetés au réseau")
    ax.set_title("Journée moyenne")
    ax.legend(loc="upper center", bbox_to_anchor=(0.36, 0.86))
    names, mean, std = r.get("effet_rebond", "effet_rebond_22h", "surcharge_h")
    bars(axes[1], names, mean, std, emphasis(names, {"C5", "C6"}), "h", 2)
    axes[1].set_title("Durée de surcharge par jour")
    return fig


def d4_fairness(r: Results):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.9), gridspec_kw={"width_ratios": [1.5, 1]})
    scenario = "quartier_inegal"
    names = r.get("solidarite", scenario, "gini_effort")[0]
    x = np.arange(len(names))
    shades = {"modeste": SOLIDARITY, "moyen": "#9a90cf", "aise": "#d3cfe9"}
    for k, (category, color) in enumerate(shades.items()):
        _, mean, std = r.get("solidarite", scenario, f"effort_{category}_pct")
        label = {"modeste": "Foyers modestes", "moyen": "Moyens", "aise": "Aisés"}[category]
        axes[0].bar(x + (k - 1) * 0.27, mean, width=0.25, color=color, label=label)
        axes[0].errorbar(x + (k - 1) * 0.27, mean, yerr=std, fmt="none", ecolor=INK, elinewidth=0.9)
    axes[0].set_xticks(
        x,
        [n.replace(" (", "\n(").replace("Sans ", "Sans\n").replace("Batterie ", "Batterie\n") for n in names],
    )
    axes[0].grid(axis="x", visible=False)
    axes[0].set_ylabel("% du revenu")
    axes[0].set_title("Part du revenu dépensée en électricité")
    axes[0].legend(loc="upper right")
    _, mean, std = r.get("solidarite", scenario, "gini_effort")
    bars(
        axes[1], names, mean, std, emphasis(names, {"Les trois (C6)", "Batterie commune"}, SOLIDARITY), "", 2
    )
    axes[1].set_title("Gini de l'effort (0 = égalité)")
    return fig


def d5_federated(r: Results):
    folder = RESULTS_DIR / "forecasting"
    scores = pd.read_csv(folder / "scores.csv")
    facts = json.loads((folder / "privacy.json").read_text(encoding="utf-8"))
    rounds = pd.read_csv(folder / "rounds.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), gridspec_kw={"width_ratios": [1.15, 1]})
    names = list(scores["methode"])
    values = scores["mae_24h_pct"].to_numpy(float)
    colors = [INK if "fédéré" in n else SOFT for n in names]
    marks = [
        f"{n}  " + ("[données sorties]" if b > 0 else "")
        for n, b in zip(names, scores["octets_bruts"], strict=True)
    ]
    bars(axes[0], marks, values, np.zeros(len(names)), colors, "%", 1)
    axes[0].set_title("Erreur de prévision à 24 h")
    for mode, color, label in (("sync", INK, "Fédéré synchrone"), ("async", BATTERY, "Fédéré asynchrone")):
        part = rounds[rounds["mode"] == mode]
        axes[1].plot(part["tour"], part["mae_pct"], color=color, lw=2, label=label)
    axes[1].axhline(facts["mae_centralise_validation_pct"], color=MUTED, lw=1.5, ls=(0, (6, 4)))
    axes[1].text(
        0.2, facts["mae_centralise_validation_pct"] - 0.1, "Centralisé", color=INK, va="top", fontsize=9.5
    )
    axes[1].set_xlabel("Tour d'apprentissage")
    axes[1].set_ylabel("Erreur de validation (%)")
    axes[1].set_title("Convergence (axe tronqué)")
    axes[1].legend()
    return fig


def d6_cheating(r: Results):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 2.5), sharey=True)
    names, mean, std = r.get("triche", "tricheurs", "pertes_triche_dh_j")
    bars(axes[0], names, mean, std, emphasis(names, {"Avec réputation"}), "DH/j", 1)
    axes[0].set_title("Argent perdu par les voisins honnêtes")
    names, mean, std = r.get("triche", "tricheurs", "autoconsommation_pct")
    bars(axes[1], names, mean, std, emphasis(names, {"Avec réputation"}), "%")
    axes[1].set_title("Soleil utilisé dans le quartier")
    return fig


def d7_batteries(r: Results):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.3), sharey=True)
    for ax, season, title in zip(axes, ("ete", "hiver"), ("Été", "Hiver"), strict=True):
        names, _, _ = r.get("batteries", f"usure_batteries ({season})", "cout_total_dh_j")
        _, mean, std = r.get("batteries", f"usure_batteries ({season})", "cout_total_dh_j")
        _, wear, _ = r.get("batteries", f"usure_batteries ({season})", "usure_dh_j")
        bars(ax, names, mean, std, emphasis(names, {"B3 Q-Learning", "B3 prog. dynamique"}, BATTERY), "DH/j")
        for y, w in zip(np.arange(len(names))[::-1], wear, strict=True):
            ax.text(
                2, y, f"dont usure {number(w)}", va="center", color="#ffffff" if y < 2 else INK, fontsize=9
            )
        ax.set_title(f"{title} : coût du quartier, usure comprise")
    return fig


def d7_policy(_: Results):
    """Cartes de politique : programmation dynamique et Q-Learning côte à côte."""
    from sunshare.api.results import policy_map

    palette = matplotlib.colors.ListedColormap([BATTERY, "#a9c8f2", P2P, "#f1f1ef"])
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 3.2), sharey=True)
    for ax, name, title in zip(axes, ("B3-PD", "B3"), ("Programmation dynamique", "Q-Learning"), strict=True):
        policy = policy_map(name)
        ax.pcolormesh(
            np.array(policy["cells"]).T, cmap=palette, vmin=0, vmax=3, edgecolors="white", linewidth=1
        )
        ax.set_xticks(np.arange(24)[::3] + 0.5, [f"{h} h" for h in policy["hours"]][::3])
        ax.set_yticks([0, 5, 10], ["0 %", "50 %", "100 %"])
        ax.set_title(title)
        ax.grid(visible=False)
    axes[0].set_ylabel("Niveau de la batterie")
    names = ["Charger", "Décharger", "Vendre", "Attendre"]
    handles = [plt.Rectangle((0, 0), 1, 1, color=palette(k)) for k in range(4)]
    fig.legend(handles, names, ncol=4, loc="lower center", bbox_to_anchor=(0.5, -0.1))
    return fig


def d8_blackout(r: Results):
    fig, ax = plt.subplots(figsize=(8, 3.5))
    names, mean, std = r.get("blackout", "blackout_soir", "vital_servi_pct")
    bars(ax, names, mean, std, emphasis(names, {"C6", "C6, serveur en panne"}), "%")
    ax.set_title("Besoins vitaux servis pendant un blackout de 6 h")
    return fig


def d9_humans(r: Results):
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3), sharey=True)
    for ax, key, unit, title, digits in (
        (axes[0], "facture_moyenne_dh_j", "DH/j", "Facture moyenne d'un foyer", 2),
        (axes[1], "pointe_soir_kw", "kW", "Pointe du soir", 1),
    ):
        names, mean, std = r.get("humains", "adhesion_humaine", key)
        bars(ax, names, mean, std, emphasis(names, {"Agents"}), unit, digits)
        ax.set_title(title)
    return fig


def p9_markets(r: Results):
    """Performance contre communication : le compromis des architectures (cours SMA)."""
    fig, ax = plt.subplots(figsize=(8.2, 3.9))
    names, quality, _ = r.get("marches", SUMMER, "autoconsommation_pct")
    _, messages, _ = r.get("marches", SUMMER, "messages_par_pas")
    _, raw, _ = r.get("marches", SUMMER, "donnees_brutes_ko")
    places = {  # position de chaque étiquette, pour qu'aucune n'en recouvre une autre
        "Centralisé (C3)": (-10, 10, "right"), "Enchère double": (12, -4, "left"), "Consensus": (0, 12, "center"),
        "Contract Net bilatéral": (0, -36, "center"), "Sans marché": (12, -4, "left"),
    }  # fmt: skip
    for name, x, y, private in zip(names, messages, quality, raw, strict=True):
        shown = max(x, 1)
        ax.scatter(
            shown, y, s=110, color=ALERT if private > 0 else INK, edgecolor="white", linewidth=2, zorder=3
        )
        note = f"{name}\n{number(x)} messages" + (f", {number(private)} Ko privés" if private > 0 else "")
        dx, dy, align = places[name]
        ax.annotate(note, (shown, y), xytext=(dx, dy), textcoords="offset points", fontsize=9.5, ha=align)
    ax.set_xscale("log")
    ax.set_xlim(0.7, 8000)
    ax.set_ylim(50, 110)
    ax.set_yticks([50, 60, 70, 80, 90, 100])
    ax.xaxis.set_major_formatter(FRENCH)
    ax.set_xlabel("Messages par quart d'heure (échelle logarithmique)")
    ax.set_ylabel("Soleil utilisé dans le quartier (%)")
    ax.set_title("Cinq architectures de marché, un même quartier")
    return fig


def ray_benchmark(_: Results):
    facts = json.loads((RESULTS_DIR / "ray" / "benchmark.json").read_text(encoding="utf-8"))
    names = ["Séquentiel"] + [f"Ray, {row['processus']} processus" for row in facts["ray"]]
    times = np.array([facts["sequentiel_s"]] + [row["calcul_s"] for row in facts["ray"]])
    fig, ax = plt.subplots(figsize=(8, 2.7))
    bars(ax, names, times, np.zeros(len(times)), [SOFT] + [INK] * len(facts["ray"]), "s", 1)
    ax.set_title(f"{facts['simulations']} simulations : séquentiel ou Ray (médiane, hors démarrage)")
    return fig


def sizing(_: Results):
    facts = json.loads((RESULTS_DIR / "sizing" / "sizing.json").read_text(encoding="utf-8"))
    table = pd.DataFrame(facts["essais"])
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.5), sharey=True)
    blues = matplotlib.colors.LinearSegmentedColormap.from_list("bleu", ["#eef4fc", BATTERY])
    for ax, key, title, digits, better_low in (
        (axes[0], "cout_dh_j", "Coût complet (DH/j)", 0, True),
        (axes[1], "autonomie_pct", "Autonomie (%)", 0, False),
        (axes[2], "gini_effort", "Gini de l'effort", 2, True),
    ):
        grid = table.pivot(index="pv", columns="kwh", values=key).sort_index()
        ax.pcolormesh(-grid if better_low else grid, cmap=blues, edgecolors="white", linewidth=2)
        best = np.unravel_index(np.argmin(grid.to_numpy() if better_low else -grid.to_numpy()), grid.shape)
        middle = (grid.to_numpy().min() + grid.to_numpy().max()) / 2
        for i, j in np.ndindex(grid.shape):
            value = grid.iloc[i, j]
            dark = value < middle if better_low else value > middle
            weight = "bold" if (i, j) == best else "normal"
            ax.text(
                j + 0.5,
                i + 0.5,
                number(value, digits),
                ha="center",
                va="center",
                fontweight=weight,
                color="white" if dark else INK,
            )
        ax.add_patch(plt.Rectangle((best[1], best[0]), 1, 1, fill=False, edgecolor=INK, lw=2))
        ax.set_xticks(np.arange(len(grid.columns)) + 0.5, [str(int(c)) for c in grid.columns])
        ax.set_yticks(np.arange(len(grid.index)) + 0.5, [f"x {number(v, 2)}" for v in grid.index])
        ax.set_xlabel("Batterie commune (kWh)")
        ax.set_title(title)
        ax.grid(visible=False)
    axes[0].set_ylabel("Toits équipés (x aujourd'hui)")
    return fig


def sensitivity(_: Results):
    """Les hypothèses qui déplacent le plus l'écart de coût entre SunShare et l'IA centralisée."""
    facts = json.loads((RESULTS_DIR / "sensitivity" / "sensibilite.json").read_text(encoding="utf-8"))
    seasons = {SUMMER: "Été ensoleillé", WINTER: "Hiver nuageux"}
    present = [
        s for s in seasons if any(d["scenario"] == s for d in facts["duels"])
    ]  # un seul en passage rapide
    fig, axes = plt.subplots(1, len(present), figsize=(6.5 * len(present), 4.2), squeeze=False)
    for ax, scenario in zip(axes[0], present, strict=True):
        duel = next(d for d in facts["duels"] if d["scenario"] == scenario and d["contre"] == "C3R"
                    and d["indicateur"] == "cout_total_dh_j")  # fmt: skip
        middle, lines = duel["tornade"]["ecart_au_milieu"], duel["tornade"]["lignes"][:8]
        y = np.arange(len(lines))[::-1]
        for end, color, label in (
            ("ecart_bas", GRID, "bas de la plage"),
            ("ecart_haut", INK, "haut de la plage"),
        ):
            ax.barh(y, [x[end] - middle for x in lines], left=middle, height=0.56, color=color, label=label)
        ax.axvline(0, color=MUTED, lw=1.5, ls=(0, (6, 4)))
        ax.set_yticks(y, [x["nom"] for x in lines])
        ax.tick_params(axis="y", length=0, labelcolor=INK)
        ax.set_xlabel("SunShare moins IA centralisée (DH/j) ; à gauche de 0, SunShare gagne")
        ax.set_title(f"{seasons[scenario]} : moins cher dans {number(duel['gagnes_pct'], 0)} % des mondes")
        ax.xaxis.set_major_formatter(FRENCH)
        ax.grid(axis="y", visible=False)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncols=2)
    return fig


def takeover(r: Results):
    """Même panne à midi, en centralisé et en distribué, côte à côte (A10)."""
    groups = [
        ("IA centralisée", [("Sans panne", "C3R"), ("Serveur en panne", "C3R, serveur en panne")]),
        ("SunShare", [("Sans panne", "C6"), ("Carnet en panne, sans relève", "C6, carnet en panne sans relève"),
                      ("Carnet en panne, avec relève", "C6, carnet en panne")]),
    ]  # fmt: skip
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    for ax, scenario, title in zip(
        axes, ("journee_ete_ensoleillee", "journee_hiver_nuageuse"), ("Été", "Hiver"), strict=True
    ):
        names, mean, std = r.get("concurrents", scenario, "cout_total_dh_j")
        at = {n: i for i, n in enumerate(names)}
        rows = [(f"{who} : {label.lower()}", at[v], v) for who, lines in groups for label, v in lines]
        order = [i for _, i, _ in rows]
        colors = [INK if v in ("C6", "C6, carnet en panne") else SOFT for _, _, v in rows]
        labels = [n for n, _, _ in rows]
        bars(ax, labels, np.asarray(mean)[order], np.asarray(std)[order], colors, "DH/j")
        ax.set_title(f"{title} : coût du quartier, panne à midi")
    axes[1].set_yticks([])
    return fig


FIGURES: dict[str, Callable] = {
    "d1_autoconsommation": d1_sharing, "d2_canard": d2_duck, "d3_rebond": d3_rebound, "d4_equite": d4_fairness,
    "d5_federe": d5_federated, "d6_triche": d6_cheating, "d7_batteries": d7_batteries, "d7_politiques": d7_policy,
    "d8_blackout": d8_blackout, "d9_humains": d9_humans, "p9_marches": p9_markets, "ray_benchmark": ray_benchmark,
    "dimensionnement": sizing, "sensibilite": sensitivity, "releve": takeover,
}  # fmt: skip


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    results = Results()
    for name, draw in FIGURES.items():
        try:
            figure = draw(results)
        except FileNotFoundError as error:
            print(f"figure {name} ignorée : {error.filename} manque (lancez « make experiments »)")
            continue
        figure.savefig(OUTPUT / f"{name}.png")
        plt.close(figure)
        print("figure", name)


if __name__ == "__main__":
    main()
