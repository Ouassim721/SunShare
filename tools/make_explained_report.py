"""Fabrique le rapport expliqué : un récit complet de SunShare pour un lecteur qui part de zéro.

Résout le besoin de transmission : le rapport raconte P1 à P10 et relie chaque idée au cours.
[Cours — tous les chapitres] Les textes sont dans `rapports/src/rapport-explique/chapitres/`.

    python tools/make_explained_report.py            chiffres, tableaux, figures, puis PDF (Docker)
    python tools/make_explained_report.py --sans-pdf   sans la compilation LaTeX

Aucun chiffre de résultat n'est recopié à la main : `genere/chiffres.tex` associe une clé à chaque
mesure, et les chapitres écrivent `\\res{ete.C6.autoconsommation_pct.0}`. Une clé inconnue arrête tout.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sunshare.api.game import Game  # noqa: E402
from sunshare.api.session import Session  # noqa: E402
from sunshare.communication.protocols.islanding import TIERS, IslandState, available_for  # noqa: E402
from sunshare.coordination.charging_slots import allocate_slot  # noqa: E402
from sunshare.coordination.congestion_price import congestion_fee  # noqa: E402
from sunshare.core.config import MODELS_DIR, RESULTS_DIR, load_settings  # noqa: E402
from sunshare.core.engine import NeighborhoodEngine, simulate  # noqa: E402
from sunshare.experiments.objectives import Campaign, fr  # noqa: E402
from sunshare.experiments.plots import (  # noqa: E402
    ALERT,
    BATTERY,
    GRID,
    INK,
    MUTED,
    P2P,
    SOFT,
    SOLAR,
    SOLIDARITY,
    hours_axis,
    plt,
)
from sunshare.learning.federated.parameter_server import federated_average  # noqa: E402
from sunshare.learning.rl.q_learning import epsilon_at  # noqa: E402
from sunshare.market.double_auction import clear_double_auction  # noqa: E402
from sunshare.market.orders import Order  # noqa: E402
from sunshare.metrics.fairness import gini  # noqa: E402
from sunshare.metrics.summary import summarize  # noqa: E402
from sunshare.trust.reputation import ReputationRegistry  # noqa: E402

FOLDER = ROOT / "rapports" / "src" / "rapport-explique"
GENERATED, IMAGES = FOLDER / "genere", FOLDER / "images"
DOCKER_IMAGE = "sunshare-latex"
IMAGE_WIDTH_PX = 1800  # largeur maximale d'une capture dans le PDF

# (expérience, scénario) de la campagne -> début de clé dans le texte
GROUPS = {
    ("concurrents", "journee_ete_ensoleillee"): "vsete",
    ("concurrents", "journee_hiver_nuageuse"): "vshiver",
    ("configurations", "journee_ete_ensoleillee"): "ete",
    ("configurations", "journee_hiver_nuageuse"): "hiver",
    ("effet_rebond", "effet_rebond_22h"): "rebond",
    ("lissage", "journee_ete_ensoleillee"): "lissageete",
    ("lissage", "journee_hiver_nuageuse"): "lissagehiver",
    ("solidarite", "quartier_inegal"): "inegal",
    ("solidarite", "histoire_soutenance"): "demo",
    ("previsions", "donnees_privees"): "prev",
    ("triche", "tricheurs"): "triche",
    ("blackout", "blackout_soir"): "blackout",
    ("humains", "adhesion_humaine"): "humains",
    ("marches", "journee_ete_ensoleillee"): "marches",
    ("pannes_reseau_messages", "journee_ete_ensoleillee"): "pannes",
    ("batteries", "usure_batteries (ete)"): "batete",
    ("batteries", "usure_batteries (hiver)"): "bathiver",
}
SCREENSHOTS = {  # captures et figures reprises du dépôt
    "": "acte1 acte1_soir acte2 acte2_rebond acte3 acte3_nuit acte4_dons acte4 acte6 acte6_exclus acte7 acte7_central acte8",
    "guide": "plan noeuds maisons marche messages fiche federe",
    "figures": "d1_autoconsommation d2_canard d3_rebond d4_equite d5_federe d6_triche d7_batteries d7_politiques "
    "d8_blackout d9_humains p9_marches ray_benchmark dimensionnement",
}


# --- 1. Chiffres -----------------------------------------------------------------------------------------


def slug(name: str) -> str:
    """Nom de variante sans accent ni ponctuation : « C3, serveur en panne » -> C3serveurenpanne."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]", "", plain)


def tex(text: str) -> str:
    """Texte simple -> LaTeX."""
    for old, new in (
        ("\\", r"\textbackslash "), ("%", r"\%"), ("&", r"\&"), ("_", r"\_"), ("#", r"\#"), ("\u202f", r"\,"), ("\u00a0", "~"),
        ("−", "$-$"), ("→", r"$\rightarrow$"), ("₂", r"\textsubscript{2}"), ("—", "--"), ("'", "’"),
    ):  # fmt: skip
        text = text.replace(old, new)
    return text


def read(*parts: str):
    return json.loads(RESULTS_DIR.joinpath(*parts).read_text(encoding="utf-8"))


def measures(c: Campaign) -> dict[str, str]:
    """Toutes les mesures citables : clé -> texte français."""
    out: dict[str, str] = {}

    def put(key: str, value: float, digits: tuple[int, ...] = (0, 1, 2, 3)) -> None:
        for d in digits:
            out[f"{key}.{d}"] = tex(fr(value, d))

    for (experience, scenario), group in GROUPS.items():
        part = c.runs.loc[(experience, scenario)]
        for variant in part.index.unique():
            for key in part.columns.drop("graine"):
                values = part.loc[[variant], key]
                if not values.isna().all():
                    put(f"{group}.{slug(variant)}.{key}", values.mean())
                    put(f"{group}.{slug(variant)}.{key}.sd", values.std())
        out[f"{group}.tirages"] = str(part["graine"].nunique())

    summer, winter = "batteries", "usure_batteries"
    for name, season in (("ete", "ete"), ("hiver", "hiver")):
        for rival, label in (("B0 immédiate", "B0"), ("B1 tarif", "B1"), ("B2 prévision", "B2")):
            won, total = c.wins(summer, f"{winter} ({season})", "B3 Q-Learning", rival, "cout_total_dh_j")
            out[f"duel.{name}.QL.{label}"] = f"{won} sur {total}"
    for scenario, label in (("quartier_inegal", "inegal"), ("histoire_soutenance", "demo")):
        won, total = c.wins("solidarite", scenario, "Les trois (C6)", "Sans solidarité", "gini_effort")
        out[f"duel.gini.{label}"] = f"{won} sur {total}"

    scores = pd.read_csv(RESULTS_DIR / "forecasting" / "scores.csv").set_index("methode")
    for method, row in scores.iterrows():
        for key in ("mae_24h_pct", "mae_15min_pct", "duree_s"):
            put(f"score.{slug(method)}.{key}", row[key])
    privacy = read("forecasting", "privacy.json")
    put("fed.maisons", privacy["maisons"])
    put("fed.tours", privacy["tours"])
    put("fed.brut_ko", privacy["octets_bruts_centralise"] / 1024)
    put("fed.envoi_ko", privacy["octets_parametres_par_envoi"] / 1024)
    put("fed.total_mo", privacy["octets_parametres_total"] / 1e6)
    put("fed.rapport", privacy["octets_parametres_total"] / privacy["octets_bruts_centralise"])

    facts = read("rl", "facts.json")
    for key in ("etats", "etats_observes", "iterations_valeur", "iterations_politique", "episodes"):
        put(f"rl.{key}", facts[key])
    for key in ("accord_vi_pi", "accord_ql_pd", "ql_quasi_optimal"):
        put(f"rl.{key}_pct", 100 * facts[key])
    offline = pd.read_csv(RESULTS_DIR / "rl" / "offline_scores.csv").set_index("politique")
    for policy, row in offline.iterrows():
        put(f"offline.{slug(policy)}.gain", row["gain_dh_par_kwh_j"])
        put(f"offline.{slug(policy)}.cycles", row["cycles_j"])

    local, xmpp = read("spade", "comparaison.json")
    for key in ("pas", "messages", "echanges"):
        assert local[key] == xmpp[key], "SPADE et le bus local devraient donner les mêmes échanges"
        put(f"spade.{key}", local[key])
    put("spade.local_ms", local["ms_par_message"])
    put("spade.xmpp_ms", xmpp["ms_par_message"])

    ray = read("ray", "benchmark.json")
    put("ray.simulations", ray["simulations"])
    put("ray.sequentiel_s", ray["sequentiel_s"])
    for row in ray["ray"]:
        put(f"ray.p{row['processus']}.calcul_s", row["calcul_s"])
        put(f"ray.p{row['processus']}.acceleration", row["acceleration"])
        put(f"ray.p{row['processus']}.demarrage_s", row["demarrage_s"])

    trials = read("sizing", "sizing.json")["essais"]
    put("taille.essais", len(trials))
    for t in trials:
        if t["pv"] == 1.0:
            for key in ("cout_dh_j", "gini_effort", "autonomie_pct"):
                put(f"taille.b{int(t['kwh'])}.{key}", t[key])

    base = ("configurations", "journee_ete_ensoleillee")
    lost = {v: c.mean(*base, v, "energie_perdue_kwh") for v in ("C1", "C4")}
    put("calcul.perte_reduite_pct", 100 * (1 - lost["C4"] / lost["C1"]))
    market = ("marches", "journee_ete_ensoleillee")
    ratio = c.mean(*market, "Contract Net bilatéral", "messages_par_pas") / c.mean(
        *market, "Enchère double", "messages_par_pas"
    )
    put("calcul.messages_rapport", ratio)
    out["calcul.simulations"] = str(len(c.runs))
    return out


FAILURES = {  # scénario des pannes d'agents -> début de clé
    "journee_ete_ensoleillee": "ete", "journee_hiver_nuageuse": "hiver", "effet_rebond_22h": "rebond",
    "blackout_soir": "blackout",
}  # fmt: skip


def verified() -> dict[str, str]:
    """Mesures de `sunshare.experiments.verifications`, citables comme celles de la campagne."""
    out: dict[str, str] = {}

    def put(prefix: str, line: dict, skip: tuple[str, ...]) -> None:
        for key, value in line.items():
            if key not in skip and value is not None and not key.endswith("_std"):
                out.update({f"{prefix}.{key}.{d}": tex(fr(value, d)) for d in range(4)})

    lines = read("verifications", "pannes.json")["lignes"]
    out["panne.tirages"] = str(lines[0]["tirages"])
    for line in lines:
        put(f"panne.{FAILURES[line['scenario']]}.{slug(line['panne'])}", line, ("scenario", "panne"))
    elections = read("verifications", "election.json")["lignes"]
    out["election.tirages"] = str(elections[0]["tirages"])
    for line in elections:
        put(f"election.{line['perte_pct']:.0f}", line, ("perte_pct",))
    for line in read("verifications", "reserve.json")["lignes"]:
        put(f"reserve.{slug(line['condition'])}.{line['kwh']}", line, ("condition", "kwh"))
    for line in read("verifications", "prevision.json")["lignes"]:
        put(f"precision.{line['saison']}.{line['methode']}", line, ("saison", "methode"))
    lying = read("verifications", "mensonge.json")
    out["mensonge.tirages"] = str(lying["tirages"])
    for line in lying["lignes"]:
        put(f"mensonge.{line['mensonge_pct']}", line | {"perte_maisons_dh_j": -line["gain_maisons_dh_j"]}, ())
    scale = read("verifications", "echelle.json")
    out["echelle.repetitions"] = str(scale["repetitions"])
    for line in scale["lignes"]:
        put(f"echelle.{line['batiments']}", line, ())

    causes = read("verifications", "hiver.json")
    out["causes.tirages"] = str(causes["lignes"][0]["tirages"])
    for line in causes["lignes"]:
        put(f"causes.{line['saison']}.{slug(line['table'])}", line, ("saison", "table"))
    prices = read("verifications", "prix_batterie.json")
    out["prix.jours"] = str(prices["jours"])
    out["prix.tirages"] = str(prices["lignes"][0]["tirages"])
    for line in prices["lignes"]:
        name = f"prix.{round(100 * line['prix'])}.{line['saison']}.{slug(line['politique'])}"
        put(name, line, ("prix", "saison", "politique"))
    for line in prices["tailles"]:
        put(f"prix.{round(100 * line['prix'])}.taille.{line['kwh']}", line, ("prix", "kwh"))
    for prefix, duels in (("causes", causes["duels"]), ("prix", prices["duels"])):
        for d in duels:
            where = f"{round(100 * d['prix'])}.{d['saison']}" if "prix" in d else d["saison"]
            name = f"duel.{prefix}.{where}.{slug(d['politique'])}.{slug(d['contre'])}"
            out[name] = f"{d['gagnes']} sur {d['tirages']}"
            put(name, {"ecart": abs(d["ecart_moyen"])}, ())
    return out


def studies() -> dict[str, str]:
    """Phrases et chiffres des études de la version 2 : elles sont écrites par les expériences, jamais à la main."""
    proofs, private = read("evidence", "evidence.json"), read("privacy", "vie_privee.json")
    out = {f"phrase.preuves.{day['cle']}": day["phrase"] for day in proofs["journees"]}
    for name, parts in (
        ("prive", ("privacy", "vie_privee.json")), ("foyers", ("households", "foyers.json")), ("doute", ("uncertainty", "incertitude.json")),
        ("triche", ("cheating", "triche.json")), ("ramadan", ("ramadan", "ramadan.json")),
    ):  # fmt: skip
        out |= {f"phrase.{name}.{key}": text for key, text in read(*parts)["phrases"].items()}
    out["phrase.commerage"] = read("learning", "commerage.json")["phrase"]
    out = {key: tex(text) for key, text in out.items()}
    out["preuves.tirages"] = str(proofs["tirages"])
    for line in private["messages"]:
        name = {"Centralisée": "central", "SunShare": "sunshare"}.get(line["nom"])
        if name:
            out |= {f"prive.{name}.{d}": tex(fr(line["score"], d)) for d in range(2)}
    return out


def verified_tables() -> dict[str, str]:
    """Tableaux tirés des mêmes mesures."""
    lines = [
        x
        for x in read("verifications", "pannes.json")["lignes"]
        if x["scenario"] == "journee_ete_ensoleillee"
    ]
    columns = [("Coût du quartier (DH/j)", "cout_total_dh_j", 0), ("Soleil perdu (kWh)", "energie_perdue_kwh", 0),
               ("Effort modestes (%)", "effort_modeste_pct", 1), ("Confort respecté (%)", "confort_respecte_pct", 0)]  # fmt: skip
    wide = r"@{}l" + r">{\centering\arraybackslash}X" * len(columns) + "@{}"
    result = {
        "pannesagents": tabular(wide, [""] + [tex(t) for t, _, _ in columns], [
            [tex(x["panne"])] + [tex(fr(x[key], digits)) for _, key, digits in columns] for x in lines])
    }  # fmt: skip
    cells = pd.DataFrame(read("verifications", "reserve.json")["lignes"])
    grid = cells.pivot(index="kwh", columns="condition", values="vital_servi_pct")[
        list(cells["condition"].unique())
    ]
    result["reserve"] = tabular(
        r"@{}l" + r">{\centering\arraybackslash}X" * grid.shape[1] + "@{}",
        ["Batterie commune"] + [tex(c[0].upper() + c[1:]) for c in grid.columns],
        [
            [rf"{kwh}\,kWh"] + [tex(fr(v)) for v in row]
            for kwh, row in zip(grid.index, grid.to_numpy(), strict=True)
        ],
    )
    causes = pd.DataFrame(read("verifications", "hiver.json")["lignes"])
    cost = causes.pivot(index="table", columns="saison", values="cout_total_dh_j")
    cycles = causes.pivot(index="table", columns="saison", values="cycles_par_jour")
    result["causes"] = tabular(
        r"@{}l" + r">{\centering\arraybackslash}X" * 4 + "@{}",
        ["Table utilisée", "Coût, été (DH/j)", "Coût, hiver (DH/j)", "Cycles, été", "Cycles, hiver"],
        [[tex(t[0].upper() + t[1:])] + [tex(fr(cost.loc[t, s], 1)) for s in ("ete", "hiver")]
         + [tex(fr(cycles.loc[t, s], 2)) for s in ("ete", "hiver")] for t in causes["table"].unique()],
    )  # fmt: skip
    result["election"] = tabular(
        r"@{}l" + r">{\centering\arraybackslash}X" * 4 + "@{}",
        ["Messages perdus", "Délai moyen (h)", "Pire délai (h)", "Messages de l'élection", "Carnets à la fois, au plus"],
        [[tex(f"{x['perte_pct']:.0f} %"), tex(fr(x["delai_h"], 2)), tex(fr(x["delai_h_pire"], 2)),
          tex(fr(x["messages_election"])), tex(fr(x["carnets_ensemble_max_pire"]))]
         for x in read("verifications", "election.json")["lignes"]],
    )  # fmt: skip
    facts = read("verifications", "hiver.json")
    cost = pd.DataFrame(facts["contexte"]).query("saison == 'hiver'").pivot(
        index="contexte", columns="politique", values="cout_total_dh_j")  # fmt: skip
    result["contexte"] = tabular(
        r"@{}l" + r">{\centering\arraybackslash}X" * 4 + "@{}",
        ["", "Règle B1 (DH/j)", "Table apprise (DH/j)", "Écart (DH/j)", "Tirages gagnés par la table"],
        [[tex(d["contexte"]), tex(fr(cost.loc[d["contexte"], "B1 tarif"], 1)),
          tex(fr(cost.loc[d["contexte"], "B3 Q-Learning"], 1)), tex(fr(d["ecart_moyen"], 1)),
          f"{d['gagnes']} sur {d['tirages']}"] for d in facts["duels_contexte"] if d["saison"] == "hiver"],
    )  # fmt: skip
    return result


CAPACITIES_KW = (30, 35, 40, 45, 50, 63)
CHECK_SEEDS = 10


def check_call_for_offers() -> dict:
    """Que se passe-t-il si l'on coupe SEULEMENT l'appel d'offres (P3) ?

    La variante « C5 sans CFP » de la campagne revient aussi à la planification naïve : elle retire deux
    choses à la fois. Ici, les plans restent coordonnés et le transformateur ne regarde plus devant lui
    (`lookahead_h` = 0), donc il ne lance jamais d'appel. Une minute de calcul, gardée dans un fichier.
    """
    path = GENERATED / "verification.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for capacity in CAPACITIES_KW:
        for name, lookahead in (("avec", 3.0), ("sans", 0.0)):
            runs = [
                summarize(simulate("C5", "effet_rebond_22h", simulation={"seed": seed},
                                   transformer={"capacity_kw": capacity, "lookahead_h": lookahead}))
                for seed in range(1, CHECK_SEEDS + 1)
            ]  # fmt: skip
            rows.append({
                "capacite_kw": capacity, "appel": name,
                "surcharge_h": float(np.mean([r["surcharge_h"] for r in runs])),
                "charge_max_pct": float(np.mean([r["charge_max_pct"] for r in runs])),
                "tirages_en_surcharge": sum(r["surcharge_h"] > 0 for r in runs),
            })  # fmt: skip
    data = {"configuration": "C5", "scenario": "effet_rebond_22h", "tirages": CHECK_SEEDS, "mesures": rows}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


def play(starts_at: float | None, actions: list[str]) -> dict:
    """Une partie de « Défiez l'IA », jouée sans l'interface (comme tests/test_api.py)."""
    game = Game(Session())
    tasks = game.briefing()["tasks"]
    if starts_at is not None:
        step = round((starts_at - 7) * 4)
        game.plan({t["id"]: min(t["latest"], max(t["earliest"], step)) for t in tasks})
    for action in actions:
        for _ in range(game.decide(action)):
            game.session.advance()
    return game.result()


# Performatifs montrés dans le tableau du chapitre 4, avec une traduction en français courant.
PERFORMATIVES = {
    "INFORM": "« Je t'informe que... »", "CFP": "« Qui peut m'aider, et à quel prix ? »",
    "PROPOSE": "« Voici ce que j'offre. »", "ACCEPT_PROPOSAL": "« Ton offre me va. »",
    "REJECT_PROPOSAL": "« Non merci, pas cette fois. »", "REQUEST": "« Fais ceci, s'il te plaît. »",
    "AGREE": "« D'accord. »", "REFUSE": "« Non, je ne peux pas. »", "COMMIT": "« Je m'engage. »",
    "CANCEL": "« J'annule. »", "FAILURE": "« Ce qui était promis n'est pas arrivé. »",
}  # fmt: skip


def lived_examples() -> tuple[dict[str, str], dict[str, str]]:
    """Exemples concrets : on rejoue une journée et on note ce que les agents se sont vraiment dit."""
    out: dict[str, str] = {}
    model = NeighborhoodEngine(load_settings("C5", "effet_rebond_22h"))
    while model.transformer_agent.cfp_count == 0:
        model.step()
    now, agent, clock = model.t - 1, model.transformer_agent, model.clock
    talk = [m for m in model.bus.history if m.ontology == "flexibilite" and m.step == now]
    clear = lambda step: clock.label(step).replace(":", " h ").removeprefix("0")  # noqa: E731
    out["appel.heure"], out["appel.debut"], out["appel.fin"] = (
        clear(now),
        clear(agent.window[0]),
        clear(agent.window[1]),
    )
    out["appel.kw"] = fr(agent.excess_kw, 1)
    for name in ("CFP", "PROPOSE", "REFUSE", "ACCEPT_PROPOSAL", "AGREE"):
        out[f"appel.n.{name.replace('_', '')}"] = str(sum(m.performative == name for m in talk))
    best = min((m for m in talk if m.performative == "ACCEPT_PROPOSAL"), key=lambda m: m.content["price"])
    granted = next(m for m in talk if m.performative == "AGREE" and m.receiver == best.receiver)
    out["appel.maison"] = model.label_of(best.receiver)
    out["appel.offre_kw"], out["appel.offre_prix"] = fr(best.content["kw"], 1), fr(best.content["price"], 3)
    out["appel.creneau"] = clear(granted.content["plan"][0])
    letter = next(m for m in talk if m.performative == "PROPOSE")  # le message montré au chapitre 4
    out |= {"msg.qui": letter.sender, "msg.conv": letter.conversation_id, "msg.reponse": letter.in_reply_to,
            "msg.kw": str(letter.content["kw"]), "msg.prix": str(letter.content["price"])}  # fmt: skip
    model.run()
    out["appel.total"] = str(agent.cfp_count)

    for row in check_call_for_offers()["mesures"]:
        key = f"verif.{row['capacite_kw']}.{row['appel']}"
        out[f"{key}.surcharge"] = fr(row["surcharge_h"], 2)
        out[f"{key}.charge"] = fr(row["charge_max_pct"])
        out[f"{key}.tirages"] = f"{row['tirages_en_surcharge']} sur {CHECK_SEEDS}"

    recipe = ["attendre", "charger", "charger", "attendre", "vendre", "decharger", "vendre", "attendre"]
    for name, result in (("recette", play(15, recipe)), ("passif", play(None, ["attendre"] * 8))):
        out[f"jeu.{name}.vous"], out[f"jeu.{name}.agent"] = (
            fr(result[k]["cost"], 2) for k in ("you", "agent")
        )

    day = simulate("C6", "journee_ete_ensoleillee")
    counts = dict(day.bus.stats.by_performative)
    out["jour.messages"] = tex(fr(day.bus.stats.total))
    foyers = [s for s in day.specs if s.is_household]
    facts = {
        "batiments": len(day.specs), "foyers": len(foyers), "annuaire": len(day.bus.handlers),
        "panneaux": sum(s.pv_kwp > 0 for s in foyers), "batteries": sum(s.battery_kwh > 0 for s in foyers),
        "voitures": sum(s.has_ev for s in foyers), "prioritaires": sum(s.priority for s in foyers),
        "donneurs": sum(s.donor for s in foyers), "medical": sum(s.medical for s in foyers),
        "sans_rien": sum(s.pv_kwp == 0 and s.battery_kwh == 0 for s in foyers),
    } | {n: sum(s.income == n for s in foyers) for n in ("modeste", "moyen", "aise")}  # fmt: skip
    out |= {f"quartier.{k}": str(int(v)) for k, v in facts.items()}
    rows = [
        [rf"\texttt{{{tex(name)}}}", tex(meaning), tex(fr(counts.get(name, 0)))]
        for name, meaning in PERFORMATIVES.items()
    ]
    table = tabular(r"@{}lXr@{}", ["Performatif", "En français courant", "Messages ce jour-là"], rows)
    return {k: v if "\\" in v else tex(v) for k, v in out.items()}, {"performatifs": table}


# --- 2. Tableaux -----------------------------------------------------------------------------------------


def tabular(columns: str, header: list[str], rows: list[list[str]]) -> str:
    """Tableau booktabs, à inclure dans un environnement table."""
    lines = [
        rf"\begin{{tabularx}}{{\linewidth}}{{{columns}}}",
        r"\toprule",
        " & ".join(header) + r" \\",
        r"\midrule",
    ]
    lines += [" & ".join(row) + r" \\" for row in rows]
    return "\n".join([*lines, r"\bottomrule", r"\end{tabularx}", ""])


def campaign_table(c: Campaign, where: tuple[str, str], variants: list[str], columns: list[tuple]) -> str:
    """Une ligne par variante ; colonnes = (titre, indicateur, décimales)."""
    rows = [
        [tex(v)] + [tex(fr(c.mean(*where, v, key), digits)) for _, key, digits in columns] for v in variants
    ]
    # Largeurs égales pour les colonnes de chiffres : les titres longs passent à la ligne.
    spec = r"@{}l" + r">{\centering\arraybackslash}X" * len(columns) + "@{}"
    return tabular(spec, [""] + [tex(title) for title, _, _ in columns], rows)


def tables(c: Campaign) -> dict[str, str]:
    order = {
        (e, s): list(dict.fromkeys(pd.read_csv(RESULTS_DIR / "campaign" / "summary.csv").query(
            "experience == @e and scenario == @s")["variante"]))
        for e, s in GROUPS
    }  # fmt: skip
    summer, winter = (
        ("configurations", "journee_ete_ensoleillee"),
        ("configurations", "journee_hiver_nuageuse"),
    )
    main = [
        ("Soleil utilisé (%)", "autoconsommation_pct", 0), ("Soleil perdu (kWh)", "energie_perdue_kwh", 0),
        ("Pointe du soir (kW)", "pointe_soir_kw", 1), ("Surcharge (h)", "surcharge_h", 2),
        ("Facture (DH)", "facture_moyenne_dh_j", 2), ("CO₂ (kg)", "co2_kg_j", 0),
    ]  # fmt: skip
    batteries = [
        ("Coût du quartier (DH/j)", "cout_total_dh_j", 1),
        ("dont usure (DH/j)", "usure_dh_j", 1),
        ("Cycles par jour", "cycles_par_jour", 2),
    ]
    unequal, demo = ("solidarite", "quartier_inegal"), ("solidarite", "histoire_soutenance")
    fairness = [
        ("Effort modestes (%)", "effort_modeste_pct", 1), ("Effort moyens (%)", "effort_moyen_pct", 1),
        ("Effort aisés (%)", "effort_aise_pct", 1), ("Gini de l'effort", "gini_effort", 2),
        ("Facture des producteurs (DH)", "facture_producteurs_dh_j", 2),
    ]  # fmt: skip
    markets = ("marches", "journee_ete_ensoleillee")
    rebound, cheat = ("effet_rebond", "effet_rebond_22h"), ("triche", "tricheurs")
    dark, humans = ("blackout", "blackout_soir"), ("humains", "adhesion_humaine")
    lost = ("pannes_reseau_messages", "journee_ete_ensoleillee")
    scores = pd.read_csv(RESULTS_DIR / "forecasting" / "scores.csv")
    offline = pd.read_csv(RESULTS_DIR / "rl" / "offline_scores.csv")
    result = {
        "ete": campaign_table(c, summer, order[summer], main),
        "hiver": campaign_table(c, winter, order[winter], main),
        "inegal": campaign_table(c, unequal, order[unequal], fairness),
        "demo": campaign_table(c, demo, order[demo], fairness),
        "batete": campaign_table(c, ("batteries", "usure_batteries (ete)"), order["batteries", "usure_batteries (ete)"], batteries),
        "bathiver": campaign_table(c, ("batteries", "usure_batteries (hiver)"), order["batteries", "usure_batteries (hiver)"], batteries),
        "marches": campaign_table(c, markets, order[markets], [
            ("Soleil utilisé (%)", "autoconsommation_pct", 0), ("Coût du quartier (DH/j)", "cout_total_dh_j", 0),
            ("Messages par pas", "messages_par_pas", 0), ("Données brutes (Ko/j)", "donnees_brutes_ko", 0)]),
        "rebond": campaign_table(c, rebound, order[rebound], [
            ("Surcharge (h/j)", "surcharge_h", 2), ("Charge maximale (%)", "charge_max_pct", 0),
            ("Appels lancés par jour", "cfp_lances", 1), ("Énergie déplacée (kWh/j)", "flexibilite_kwh", 1)]),
        "triche": campaign_table(c, cheat, order[cheat], [
            ("Pertes des voisins (DH/j)", "pertes_triche_dh_j", 1), ("Tricheurs exclus", "tricheurs_exclus", 1),
            ("Innocents exclus", "innocents_exclus", 0), ("Coût du quartier (DH/j)", "cout_total_dh_j", 0)]),
        "blackout": campaign_table(c, dark, order[dark], [
            ("Besoins vitaux servis (%)", "vital_servi_pct", 1), ("Essentiel non servi (kWh)", "essentiel_non_servi_kwh", 1),
            ("Messages par pas", "messages_par_pas", 0)]),
        "humains": campaign_table(c, humans, order[humans], [
            ("Facture moyenne (DH/j)", "facture_moyenne_dh_j", 2), ("Pointe du soir (kW)", "pointe_soir_kw", 1),
            ("Soleil utilisé (%)", "autoconsommation_pct", 0), ("Confort respecté (%)", "confort_respecte_pct", 0)]),
        "pannes": campaign_table(c, lost, order[lost], [
            ("Coût du quartier (DH/j)", "cout_total_dh_j", 0), ("Soleil utilisé (%)", "autoconsommation_pct", 0),
            ("Confort respecté (%)", "confort_respecte_pct", 0)]),
        "previsions": tabular(r"@{}Xccc@{}", ["Méthode", "Erreur à 24 h (\\%)", "Erreur à 15 min (\\%)", "Courbes sorties (Ko)"], [
            [tex(r.methode), tex(fr(r.mae_24h_pct, 1)), tex(fr(r.mae_15min_pct, 1)), tex(fr(r.octets_bruts / 1024))]
            for r in scores.itertuples()]),
        "politiques": tabular(r"@{}>{\raggedright\arraybackslash}Xcc@{}", ["Politique", "Gain (DH par kWh de capacité et par jour)", "Cycles par jour"], [
            [tex(r.politique), tex(fr(r.gain_dh_par_kwh_j, 3)), tex(fr(r.cycles_j, 2))] for r in offline.itertuples()]),
        "objectifs": tabular(r"@{}l>{\raggedright\arraybackslash}p{3.7cm}>{\raggedright\arraybackslash}p{2.2cm}>{\raggedright\arraybackslash}X@{}",
            ["", "Objectif", "Verdict", "Preuve"], [
            [o["code"], tex(o["goal"]), r"\textbf{" + o["verdict"] + "}", tex(o["proof"])]
            for o in read("campaign", "objectifs.json")]),
        "chaine": tabular(r"@{}l>{\raggedright\arraybackslash}X>{\raggedright\arraybackslash}Xcc@{}",
            ["", "Problème", "Indicateur", "Sans", "Avec"], [
            [p["code"], tex(p["problem"]), tex(p["indicator"] + (f" ({p['unit']})" if p["unit"] else ""))]
            + [tex(fr(p[k], 2 if 0 < p[k] < 10 else 0)) for k in ("before", "after")]
            for p in read("campaign", "chaine.json")]),
    }  # fmt: skip
    return result


# --- 3. Exemples calculés à la main dans le texte : on vérifie qu'ils sont justes -----------------------------

AUCTION = [  # (agent, sens, kWh, prix limite) ; repris dans le chapitre du marché
    ("Amina", "vente", 1.0, 0.19), ("Brahim", "vente", 0.5, 0.20), ("Chadia", "vente", 0.8, 0.66),
    ("Driss", "achat", 0.6, 1.05), ("Esma", "achat", 0.7, 1.04), ("Fouad", "achat", 0.5, 0.59),
]  # fmt: skip


def check_examples() -> None:
    """Rejoue avec le vrai code les calculs faits à la main dans les chapitres."""
    result = clear_double_auction([Order(*row, "exemple") for row in AUCTION], 0.18, 1.0732)
    assert round(result.price, 3) == 0.395 and round(sum(t.kwh for t in result.trades), 6) == 1.5
    trust = ReputationRegistry(load_settings("C6", "tricheurs").trust)
    trust.update("m", 0.5, 0), trust.update("m", 0.5, 1)
    assert round(trust.score("m"), 3) == 0.745
    neighbour = IslandState(battery_left=3.0, spare_energy=1.0)
    assert [min(2.5, available_for(neighbour, tier)) for tier in TIERS] == [2.5, 1.0, 0.0]
    # Exercices corrigés des chapitres 5, 7, 8 et 10
    bids = [("Hind", "vente", 1.0, 0.20), ("Ilyas", "vente", 1.0, 0.22), ("Jamila", "achat", 1.0, 1.05),
            ("Karim", "achat", 0.5, 1.00), ("Laila", "achat", 1.0, 0.21)]  # fmt: skip
    exercise = clear_double_auction([Order(*row, "exemple") for row in bids], 0.18, 1.0732)
    assert round(exercise.price, 3) == 0.61 and round(exercise.traded_kwh, 6) == 1.5
    assert round(gini(np.array([2.0, 2.0, 8.0])), 2) == 0.33
    three = [([np.array([v])], n) for v, n in ((10.0, 100), (20.0, 100), (30.0, 200))]
    assert federated_average(three)[0][0] == 22.5
    assert round(0.50 + 0.1 * (-0.20 + 0.99 * 0.40 - 0.50), 2) == 0.47
    average = federated_average([([np.array([2.0])], 100), ([np.array([4.0])], 300)])
    assert average[0][0] == 3.5
    assert round(0.10 + 0.1 * (0.30 + 0.99 * 0.50 - 0.10), 2) == 0.17
    assert round(gini(np.array([2.0, 2.0, 2.0])), 6) == 0
    assert round(gini(np.array([1.0, 2.0, 6.0])), 3) == 0.370
    settings = load_settings("C6", "journee_ete_ensoleillee")
    wear, tariff = settings.battery.wear_cost, settings.tariff
    assert round(wear, 2) == 0.44
    evening = settings.battery.round_trip_efficiency * (tariff.base_dh_per_kwh * tariff.peak_ratio - wear)
    assert round(evening, 2) == 0.91  # ce que rapporte le soir 1 kWh mis en batterie (chapitre 10)
    assert [round(evening * gamma**6, 2) for gamma in (0.99, 0.9)] == [0.86, 0.48]
    assert round(congestion_fee(60, 63, 0.85, 1.5), 2) == 0.15
    assert [round(100 * bill / (income / 30), 1) for bill, income in ((6, 4000), (6, 25000))] == [4.5, 0.7]
    assert round(1.0732 * 0.6 - 0.395 * 0.6, 2) == 0.41  # économie de Driss (chapitre 5)
    trust = ReputationRegistry(load_settings("C6", "tricheurs").trust)
    trust.update("t", 0.0, 0)
    assert round(trust.score("t"), 2) == 0.70
    assert trust.update("t", 0.0, 1), "deux tromperies totales suffisent à exclure"


# --- 4. Figures explicatives -------------------------------------------------------------------------------


def save(fig, name: str) -> None:
    fig.savefig(IMAGES / f"{name}.png")
    plt.close(fig)
    print("figure", name)


def fig_day(c1) -> None:
    """Le quartier en C1 : soleil et consommation ne tombent pas à la même heure."""
    kw = {k: c1.recorder.flows[k].sum(axis=1) * 4 for k in ("pv", "load", "curtailed")}
    fig, ax = plt.subplots(figsize=(8.6, 3.7))
    ax.fill_between(range(96), kw["pv"], color=SOLAR, alpha=0.25, lw=0)
    ax.plot(kw["pv"], color=SOLAR, lw=2, label="Production solaire")
    ax.plot(kw["load"], color=INK, lw=2, label="Consommation")
    ax.plot(kw["curtailed"], color=ALERT, lw=1.6, ls="--", label="Soleil perdu")
    hours_axis(ax)
    ax.set_ylabel("kW (tout le quartier)")
    ax.set_title("Le soleil est là à midi, la consommation le soir")
    ax.legend(loc="upper right")
    save(fig, "x_journee")


def fig_house(c6) -> None:
    """Une maison équipée, sur une journée SunShare."""
    house = max((h for h in c6.buildings if h.battery), key=lambda h: h.battery.capacity_kwh)
    i, flows = house.index, c6.recorder.flows
    fig, axes = plt.subplots(2, 1, figsize=(8.6, 4.8), sharex=True, gridspec_kw={"height_ratios": [1.6, 1]})
    axes[0].fill_between(range(96), flows["pv"][:, i] * 4, color=SOLAR, alpha=0.25, lw=0)
    axes[0].plot(flows["pv"][:, i] * 4, color=SOLAR, lw=2, label="Soleil")
    axes[0].plot(flows["load"][:, i] * 4, color=INK, lw=1.8, label="Consommation")
    axes[0].plot(flows["sold"][:, i] * 4, color=P2P, lw=1.8, label="Cédé aux voisins")
    axes[0].set_ylim(0, 1.25 * max(flows[k][:, i].max() * 4 for k in ("pv", "load", "sold")))
    axes[0].set_ylabel("kW")
    axes[0].set_title(f"{house.label} en C6 : soleil, consommation et ventes")
    axes[0].legend(ncol=3, loc="upper right")
    axes[1].plot(100 * c6.recorder.soc[:, i], color=BATTERY, lw=2)
    axes[1].set_ylim(0, 105)
    axes[1].set_ylabel("Batterie (%)")
    axes[1].set_title("Niveau de sa batterie")
    hours_axis(axes[1])
    save(fig, "x_maison")


def fig_auction() -> None:
    """L'escalier de l'offre et de la demande, avec les ordres de l'exemple."""
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for side, color, label in (
        ("vente", SOLAR, "Ventes, de la moins chère"),
        ("achat", INK, "Achats, du plus offrant"),
    ):
        rows = sorted((o for o in AUCTION if o[1] == side), key=lambda o: o[3] if side == "vente" else -o[3])
        edges = np.concatenate([[0], np.cumsum([r[2] for r in rows])])
        ax.stairs([r[3] for r in rows], edges, color=color, lw=2.4, baseline=None, label=label)
        for left, right, row in zip(edges[:-1], edges[1:], rows, strict=True):
            middle = 1.4 if row[0] == "Fouad" else (left + right) / 2  # à gauche du trait vertical
            ax.text(middle, row[3] + 0.03, row[0], ha="center", color=color if side == "achat" else "#9a6800")
    ax.axhline(0.395, color=P2P, lw=1.8, ls="--")
    ax.text(2.3, 0.415, "prix unique : 0,395 DH/kWh", color=P2P, ha="right")
    ax.axvline(1.5, color=MUTED, lw=1, ls=":")
    ax.text(1.49, 0.03, "1,5 kWh échangés", color=MUTED, ha="right")
    ax.set_xlim(0, 2.32)
    ax.set_ylim(0, 1.2)
    ax.set_xticks([0, 0.5, 1, 1.5, 2], ["0", "0,5", "1", "1,5", "2"])
    ax.set_yticks([0, 0.4, 0.8, 1.2], ["0", "0,4", "0,8", "1,2"])
    ax.set_xlabel("Énergie cumulée (kWh)")
    ax.set_ylabel("Prix limite (DH/kWh)")
    ax.legend(loc="upper right", bbox_to_anchor=(1, 0.88))
    save(fig, "x_enchere")


def fig_valley() -> None:
    """Remplissage des creux, avec la vraie fonction `allocate_slot` sur une nuit inventée."""
    base = 24 + 9 * np.cos(np.linspace(0, 2 * np.pi, 36))  # charge de base de 22 h à 7 h
    cars, power, steps, limit = 9, 3.7, 10, 0.85 * 63
    together = base.copy()
    together[:steps] += cars * power
    spread = base.copy()
    for _ in range(cars):
        slots = allocate_slot(spread, power, steps, 0, 36, True, limit)
        spread[slots] += power
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.5), sharey=True)
    for ax, total, title in (
        (axes[0], together, "Tout le monde à 22 h"),
        (axes[1], spread, "Créneaux attribués un par un"),
    ):
        ax.fill_between(range(36), base, step="mid", color="#e3e3e0", label="Charge de base")
        ax.fill_between(range(36), base, total, step="mid", color=BATTERY, alpha=0.75, label="9 voitures")
        ax.axhline(63, color=ALERT, lw=1.6, ls="--")
        ax.text(35, 64, "capacité : 63 kW", ha="right", color=ALERT, fontsize=9.5)
        ax.set_xticks([0, 8, 16, 24, 32], ["22 h", "0 h", "2 h", "4 h", "6 h"])
        ax.set_xlim(0, 35)
        ax.set_title(title)
    axes[0].set_ylabel("kW")
    axes[1].legend(loc="upper center", bbox_to_anchor=(0.5, 0.88), ncol=2)
    fig.text(
        0.995,
        -0.03,
        "Schéma illustratif : charge de base inventée, vraie règle d'attribution",
        ha="right",
        color=MUTED,
        fontsize=9,
    )
    save(fig, "x_creux")


def fig_capacity() -> None:
    """L'appel d'offres devient indispensable quand le transformateur est petit."""
    rows = pd.DataFrame(check_call_for_offers()["mesures"])
    fig, ax = plt.subplots(figsize=(8.2, 3.3))
    for name, color, label in (("sans", ALERT, "sans appel d'offres"), ("avec", INK, "avec appel d'offres")):
        part = rows[rows["appel"] == name]
        ax.plot(part["capacite_kw"], part["surcharge_h"], color=color, lw=2.2, marker="o", ms=5, label=label)
    ax.axvline(63, color=MUTED, lw=1, ls=":")
    ax.text(62.6, ax.get_ylim()[1] * 0.5, "notre\ntransformateur", ha="right", color=MUTED, fontsize=9.5)
    ax.yaxis.set_major_formatter(lambda v, _: fr(v, 1))
    ax.set_xlabel("Capacité du transformateur (kW)")
    ax.set_ylabel("Surcharge (h par jour)")
    ax.set_title("Mêmes plans coordonnés, avec ou sans appel d'offres")
    ax.legend(loc="upper right", bbox_to_anchor=(0.86, 1))
    save(fig, "x_capacite")


def fig_gini() -> None:
    fig, axes = plt.subplots(1, 3, figsize=(10.4, 2.9), sharey=True)
    for ax, values in zip(axes, ([2, 2, 2], [1, 2, 6], [0, 0, 6]), strict=True):
        ax.bar(["A", "B", "C"], values, color=SOLIDARITY, width=0.55)
        ax.set_title(f"Gini = {fr(gini(np.array(values, float)), 2)}")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Effort (% du revenu)")
    fig.text(0.995, -0.05, "Schéma illustratif : trois foyers inventés", ha="right", color=MUTED, fontsize=9)
    save(fig, "x_gini")


def fig_forecast(c6) -> None:
    """Prévoir la consommation d'une maison : réel, hier, modèle fédéré."""
    from sunshare.learning.forecasting.service import FederatedForecaster, Forecaster

    house = next(h for h in c6.buildings if h.spec.is_household and h.spec.income == "moyen")
    real, i = c6.base_kw[house.index, :96], house.index
    hourly = lambda x: np.repeat(np.asarray(x).reshape(-1, 4).mean(axis=1), 4)  # noqa: E731
    fig, ax = plt.subplots(figsize=(8.6, 3.5))
    ax.plot(hourly(real), color=INK, lw=2.2, label="Consommation réelle")
    ax.plot(
        hourly(Forecaster(c6).load(i, 0, 96)),
        color=GRID,
        lw=1.6,
        ls="--",
        label="Prévision naïve : comme hier",
    )
    ax.plot(
        FederatedForecaster(c6).load(i, 0, 96), color=SOLIDARITY, lw=2, label="Prévision du modèle fédéré"
    )
    hours_axis(ax)
    ax.yaxis.set_major_formatter(lambda v, _: fr(v, 1))
    ax.set_ylabel("kW (moyenne horaire)")
    ax.set_title(f"{house.label} : la prévision faite à 7 h pour la journée")
    ax.legend(loc="upper left")
    save(fig, "x_prevision")


def fig_trust() -> None:
    """Réputation : quatre comportements, avec le vrai registre."""
    cfg, steps = load_settings("C6", "tricheurs").trust, 12
    fig, ax = plt.subplots(figsize=(8.2, 3.5))
    for name, ratios, color, style in (
        ("Honnête", [1.0] * steps, P2P, "-"),
        ("Un seul raté, puis honnête", [1.0, 1.0, 0.0] + [1.0] * (steps - 3), BATTERY, "-"),
        ("Livre la moitié", [0.5] * steps, SOLAR, "-"),
        ("Ne livre rien", [0.0] * steps, ALERT, "-"),
    ):
        score, line = 1.0, [1.0]
        for ratio in ratios:
            score += cfg.learning_rate * (ratio - score)
            line.append(score)
            if score < cfg.threshold:
                break
        ax.plot(line, style, color=color, lw=2, marker="o", ms=4, label=name)
        if score < cfg.threshold:
            ax.annotate(
                "exclu", (len(line) - 1, score), xytext=(8, -3), textcoords="offset points", color=color
            )
    ax.axhline(cfg.threshold, color=MUTED, ls="--", lw=1.3)
    ax.text(steps, cfg.threshold - 0.035, "seuil d'exclusion : 0,60", ha="right", color=MUTED)
    ax.set_yticks([0.4, 0.6, 0.8, 1.0], ["0,4", "0,6", "0,8", "1"])
    ax.set_xlabel("Livraisons vérifiées")
    ax.set_ylabel("Réputation")
    ax.set_title("Une erreur se pardonne, une habitude non")
    ax.set_ylim(0.4, 1.12)
    ax.legend(loc="upper right", bbox_to_anchor=(1, 0.72))
    save(fig, "x_reputation")


def fig_gamma() -> None:
    hours = np.arange(0, 13)
    fig, ax = plt.subplots(figsize=(8.2, 3.3))
    ax.plot(
        hours,
        0.99**hours,
        color=INK,
        lw=2,
        marker="o",
        ms=4,
        label="gamma = 0,99 (choix de SunShare)",
    )
    ax.plot(hours, 0.9**hours, color=ALERT, lw=2, marker="o", ms=4, label="gamma = 0,9 (TP)")
    ax.axvline(8, color=MUTED, lw=1, ls=":")
    ax.annotate("0,92", (8, 0.99**8), xytext=(6, -14), textcoords="offset points")
    ax.annotate("0,43", (8, 0.9**8), xytext=(6, 6), textcoords="offset points", color=ALERT)
    ax.set_yticks([0, 0.5, 1], ["0", "0,5", "1"])
    ax.set_xlabel("Dans combien d'heures le dirham sera-t-il gagné ?")
    ax.set_ylabel("Ce qu'il vaut aujourd'hui (DH)")
    ax.set_title("Selon gamma, à quelle distance l'agent voit-il ?")
    ax.legend()
    save(fig, "x_gamma")


def fig_learning(settings) -> None:
    curve = pd.read_csv(RESULTS_DIR / "rl" / "q_learning_curve.csv")
    values = pd.read_csv(RESULTS_DIR / "rl" / "value_iteration.csv")
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.3))
    axes[0].semilogy(values["iteration"], values["delta"], color=INK, lw=2)
    axes[0].set_title("Value Iteration : l'écart fond")
    axes[0].set_xlabel("Itération")
    axes[0].set_ylabel("Plus grand changement de V")
    progress = np.linspace(0, 1, 101)
    axes[1].plot(100 * progress, [epsilon_at(p, settings.rl) for p in progress], color=SOLAR, lw=2)
    axes[1].set_title("Q-Learning : de moins en moins d'essais")
    axes[1].set_xlabel("Avancement de l'apprentissage (%)")
    axes[1].set_ylabel("Epsilon (part de hasard)")
    axes[1].set_ylim(0, 1.05)
    axes[1].set_yticks([0, 0.5, 1], ["0", "0,5", "1"])
    axes[2].plot(curve["lot"], curve["gain"], color=SOFT, lw=1)
    axes[2].plot(curve["lot"], curve["gain"].rolling(9, center=True).mean(), color=BATTERY, lw=2.2)
    axes[2].set_title("Q-Learning : le gain progresse")
    axes[2].set_xlabel("Lot de 256 épisodes")
    axes[2].set_ylabel("Gain (DH/kWh/jour)")
    axes[2].yaxis.set_major_formatter(lambda v, _: fr(v, 2))
    save(fig, "x_apprentissage")


def fig_blackout(p2p, central) -> None:
    """Besoins vitaux servis et réserves, pas à pas, pendant la panne."""
    fig, axes = plt.subplots(2, 1, figsize=(8.6, 4.8), sharex=True)
    for model, color, label in ((p2p, INK, "C6, pair à pair"), (central, ALERT, "C3, serveur en panne")):
        rec = model.recorder
        dark = np.flatnonzero(rec.island)
        axes[0].plot(
            dark, 100 * (1 - rec.vital_missing[dark] / rec.vital_need[dark]), color=color, lw=2.2, label=label
        )
        capacity = np.array([a.battery.capacity_kwh if a.battery else 0 for a in model.trading_agents])
        stored = np.nansum(rec.soc * capacity, axis=1)
        axes[1].plot(stored, color=color, lw=2, label=label)
    for ax in axes:
        ax.axvspan(48, 72, color="#f1f1ef", zorder=0)
        hours_axis(ax)
    axes[0].set_ylim(-4, 108)
    axes[0].set_ylabel("%")
    axes[0].set_title("Besoins vitaux servis pendant la panne (19 h à 1 h)")
    axes[0].legend(loc="center left")
    axes[1].set_ylabel("kWh")
    axes[1].set_title("Énergie contenue dans toutes les batteries")
    save(fig, "x_blackout")


def fig_messages(day, dark) -> None:
    fig, ax = plt.subplots(figsize=(8.6, 3.2))
    ax.plot(dark.recorder.messages, color=ALERT, lw=1.8, label="Journée avec blackout de 19 h à 1 h")
    ax.plot(day.recorder.messages, color=INK, lw=1.8, label="Journée normale")
    ax.axvspan(48, 72, color="#f1f1ef", zorder=0)
    hours_axis(ax)
    ax.set_ylabel("Messages par pas")
    ax.set_title("Sans marché commun, l'entraide demande beaucoup de messages")
    ax.legend(loc="upper left")
    save(fig, "x_messages")


def fig_orders() -> None:
    """Limite de la vie privée : ce qu'un foyer sans panneaux dépose au quartier, c'est sa consommation.

    On écoute les demandes reçues par le carnet et par le guichet solidaire pendant une journée C6.
    """
    model = NeighborhoodEngine(load_settings("C6", "journee_ete_ensoleillee"))
    asked: dict[tuple[str, int], float] = {}
    read_order, read_request = model.market.on_marche_propose, model.desk.on_solidarite_request

    def order(message):
        if message.content["side"] == "achat":
            asked.setdefault((message.sender, model.t), message.content["kwh"])
        return read_order(message)

    def request(message):  # le guichet passe avant le marché : sa demande est la plus complète
        asked[message.sender, model.t] = message.content["kwh"]
        return read_request(message)

    model.market.on_marche_propose, model.desk.on_solidarite_request = order, request
    model.run()
    bare = [h for h in model.buildings if h.spec.pv_kwp == 0 and h.battery is None]
    for house in bare:
        seen = np.array([asked.get((house.id, t), 0.0) for t in range(96)])
        gap = np.abs(seen - model.recorder.flows["load"][:, house.index]).max()
        assert gap < 1e-9, f"{house.id} : la demande ne révèle plus la consommation, corriger le chapitre 8"
    house = next(h for h in bare if h.spec.is_household and h.spec.income == "moyen")
    fig, ax = plt.subplots(figsize=(8.6, 3.3))
    ax.plot(
        model.recorder.flows["load"][:, house.index] * 4, color=INK, lw=2.4, label="Sa vraie consommation"
    )
    dots = [4 * asked.get((house.id, t), 0.0) for t in range(96)]
    ax.plot(dots, "o", color=ALERT, ms=4, label="Ce qu'elle demande au quartier")
    hours_axis(ax)
    ax.set_ylabel("kW")
    ax.set_title(f"{house.label}, sans panneaux : ses demandes dessinent sa journée")
    ax.yaxis.set_major_formatter(lambda v, _: fr(v, 1))
    ax.legend(loc="upper right")
    save(fig, "x_ordres")


def figures() -> None:
    summer = "journee_ete_ensoleillee"
    c1, c6 = simulate("C1", summer), simulate("C6", summer)
    p2p = simulate("C6", "blackout_soir")
    central = simulate("C3", "blackout_soir", blackout={"aggregator_fails": True})
    fig_day(c1)
    fig_house(c6)
    fig_auction()
    fig_valley()
    fig_capacity()
    fig_gini()
    fig_forecast(c6)
    fig_trust()
    fig_gamma()
    fig_learning(load_settings("C6", summer))
    fig_blackout(p2p, central)
    fig_messages(c6, p2p)
    fig_orders()
    assert (MODELS_DIR / "federated_forecaster.npz").exists(), "lancez « make train »"


def copy_images() -> None:
    """Copie les captures et les figures du dépôt, réduites si elles sont trop larges."""
    for folder, names in SCREENSHOTS.items():
        for name in names.split():
            source = ROOT / "docs" / "images" / folder / f"{name}.png"
            prefix = "g_" if folder == "guide" else ""
            picture = Image.open(source).convert("RGB")
            if picture.width > IMAGE_WIDTH_PX:
                height = round(picture.height * IMAGE_WIDTH_PX / picture.width)
                picture = picture.resize((IMAGE_WIDTH_PX, height), Image.Resampling.LANCZOS)
            picture.save(IMAGES / f"{prefix}{name}.png", optimize=True)


# --- 5. Assemblage --------------------------------------------------------------------------------------


def write_generated() -> None:
    campaign = Campaign()
    values, extra = lived_examples()
    values |= measures(campaign) | verified() | studies()
    used = {
        key
        for path in [*sorted((FOLDER / "chapitres").glob("*.tex")), FOLDER / "main.tex"]
        for key in re.findall(
            r"\\res\{([^}]*)\}", re.sub(r"(?m)^\s*%.*$", "", path.read_text(encoding="utf-8"))
        )
    }
    if unknown := sorted(used - values.keys()):
        raise SystemExit("Clés de résultat inconnues :\n  " + "\n  ".join(unknown))
    lines = ["% Généré par tools/make_explained_report.py : ne pas modifier."]
    lines += [rf"\expandafter\def\csname res@{key}\endcsname{{{values[key]}}}" for key in sorted(used)]
    (GENERATED / "chiffres.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for name, body in (tables(campaign) | verified_tables() | extra).items():
        (GENERATED / f"tab-{name}.tex").write_text(body, encoding="utf-8")
    print(f"{len(used)} chiffres cités, tous lus dans experiments/results/")


def compile_pdf() -> Path:
    """Compile dans Docker : rien n'est installé sur la machine."""
    recipe = (FOLDER / "Dockerfile").read_bytes()  # lu sur l'entrée standard : aucune image n'est envoyée
    subprocess.run(["docker", "build", "-q", "-t", DOCKER_IMAGE, "-"], input=recipe, check=True)
    command = (
        "latexmk -g -pdf -interaction=nonstopmode -halt-on-error -file-line-error -outdir=/sortie main.tex"
    )
    build = FOLDER / "sortie"
    build.mkdir(exist_ok=True)
    (build / ".gitignore").write_text("*\n", encoding="utf-8")  # fichiers de travail, jamais versionnés
    done = subprocess.run(
        ["docker", "run", "--rm", "--network", "none", "-v", f"{FOLDER}:/rapport", "-v", f"{build}:/sortie", "-w", "/rapport",
         DOCKER_IMAGE, "sh", "-c", command], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )  # fmt: skip
    log = (build / "main.log").read_text(encoding="latin-1", errors="replace")
    if done.returncode:
        errors = re.findall(r"^(?:!|\S*:\d+: ).*(?:\n.*){3}", log, flags=re.M)
        raise SystemExit("La compilation LaTeX a échoué :\n" + "\n".join(errors[:3]))
    if "undefined" in log:
        raise SystemExit("Référence ou citation inconnue : voir sortie/main.log")
    target = ROOT / "rapports" / f"{date.today():%Y-%m-%d}_rapport-explique.pdf"
    shutil.copyfile(build / "main.pdf", target)
    return target


def main() -> None:
    GENERATED.mkdir(exist_ok=True)
    IMAGES.mkdir(exist_ok=True)
    check_examples()
    write_generated()
    if "--textes" not in sys.argv:
        copy_images()
        figures()
    if "--sans-pdf" not in sys.argv:
        print("PDF :", compile_pdf())


if __name__ == "__main__":
    main()
