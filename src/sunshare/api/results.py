"""Résultats déjà calculés, servis à l'interface : fédéré, politiques, chaîne des problèmes, bilan."""

from __future__ import annotations

import csv
import json
import re
from functools import lru_cache
from typing import Any, NamedTuple

import numpy as np
import yaml

from sunshare.core.config import CONFIG_DIR, MODELS_DIR, RESULTS_DIR, ROOT, available
from sunshare.core.engine import simulate
from sunshare.learning.rl.policy import FILES
from sunshare.metrics.summary import summarize


def _read_yaml(*parts: str) -> dict:
    return yaml.safe_load(CONFIG_DIR.joinpath(*parts).read_text(encoding="utf-8"))


def story() -> dict:
    """Actes du mode Histoire (configs/story.yaml)."""
    return _read_yaml("story.yaml")


def catalogue() -> dict:
    """Choix proposés dans le panneau « Contrôles »."""
    scenarios = [_read_yaml("scenarios", f"{n}.yaml")["scenario"] for n in available("scenarios")]
    return {
        "scenarios": [{k: s[k] for k in ("name", "title", "summary")} for s in scenarios],
        "configurations": [
            _read_yaml("configurations", f"{n}.yaml")["configuration"] for n in available("configurations")
        ],
        "neighborhoods": available("neighborhoods"),
    }


def federated() -> dict:
    """Précision par tour et par méthode, et volume de données sorties des maisons (P5)."""
    folder = RESULTS_DIR / "forecasting"
    if not (folder / "scores.csv").exists():
        return {"available": False}
    return {
        "available": True,
        "scores": _read_csv(folder / "scores.csv"),
        "rounds": _read_csv(folder / "rounds.csv"),
        "facts": json.loads((folder / "privacy.json").read_text(encoding="utf-8")),
    }


def policy_map(name: str = "B3-PD") -> dict:
    """Carte de politique : action recommandée selon le niveau de batterie et l'heure (P7).

    Pour chaque heure, on montre la situation de soleil et de prix la plus typique.
    """
    path = MODELS_DIR / FILES.get(name, FILES["B3-PD"])
    if not path.exists():
        return {"available": False}
    with np.load(path) as data:
        policy, known = data["policy"], data["known"]
    levels, n_hours = policy.shape[:2]
    hours = [(7 + h) % n_hours for h in range(n_hours)]  # la journée SunShare commence à 7 h
    contexts = [_typical_context(known[:, h].any(axis=0), h) for h in hours]
    return {
        "available": True,
        "actions": ["charger", "décharger", "vendre", "attendre"],
        "hours": hours,
        "cells": [
            [int(policy[level, h, sun, price]) for level in range(levels)]
            for h, (sun, price) in zip(hours, contexts, strict=True)
        ],
        "contexts": [{"sun": sun, "price": price} for sun, price in contexts],
    }


def _typical_context(seen: np.ndarray, hour: int) -> tuple[int, int]:
    """Soleil fort en milieu de journée, faible la nuit ; prix médian parmi ceux observés."""
    sun = 2 if 10 <= hour <= 17 else 1 if hour in (8, 9, 18) else 0
    if not seen[sun].any():
        sun = int(np.argmax(seen.any(axis=1)))
    options = np.flatnonzero(seen[sun])
    return sun, int(options[len(options) // 2]) if len(options) else 0


class Problem(NamedTuple):
    """Une ligne de la chaîne des problèmes (§2.2) et la façon de la mesurer."""

    code: str
    problem: str
    solution: str
    creates: str
    key: str  # indicateur de metrics/summary.py
    indicator: str
    unit: str
    scenario: str
    before: tuple[str, dict[str, Any]]  # configuration et réglages SANS la solution
    after: tuple[str, dict[str, Any]]  # ... et AVEC la solution


SUMMER = "journee_ete_ensoleillee"
SIX_DAYS = {"simulation": {"days": 6}}
SERVER_DOWN = {"blackout": {"aggregator_fails": True}}

# fmt: off
CHAIN = [
    Problem("P1", "Surplus solaire perdu à midi", "Marché entre voisins et batteries", "Le soir reste à couvrir",
            "energie_perdue_kwh", "Énergie perdue", "kWh/j", SUMMER, ("C1", {}), ("C6", {})),
    Problem("P2", "Pointe du soir", "Batteries et usages décalés", "Tout le monde réagit en même temps",
            "pointe_soir_kw", "Pointe du soir", "kW", SUMMER, ("C1", {}), ("C6", {})),
    Problem("P3", "Effet rebond à 22 h", "Plans coordonnés et appel à flexibilité", "Le marché profite aux mieux équipés",
            "surcharge_h", "Surcharge", "h/j", "effet_rebond_22h", ("C4", {}), ("C6", {})),
    Problem("P4", "Inégalité énergétique", "Dons, prix social, batterie commune", "Prévoir exige des données intimes",
            "gini_effort", "Gini de l'effort", "", "quartier_inegal",
            ("C6", {"solidarity": {"mechanism": "aucun"}}), ("C6", {})),
    Problem("P5", "Vie privée", "Apprentissage fédéré", "Un marché ouvert attire des tricheurs",
            "donnees_brutes_ko", "Données brutes sorties", "Ko/j", SUMMER, ("C3", {}), ("C6", {})),
    Problem("P6", "Triche", "Compteurs, réputation, exclusion", "Les batteries travaillent beaucoup",
            "pertes_triche_dh_j", "Pertes des voisins", "DH/j", "tricheurs",
            ("C6", {"trust": {"enabled": False}}), ("C6", {})),
    Problem("P7", "Usure des batteries", "Politique apprise (MDP, Q-Learning)", "Et si le réseau tombe ?",
            "usure_dh_j", "Usure", "DH/j", "usure_batteries",
            ("C6", {"storage": {"policy": "B0"}, **SIX_DAYS}), ("C6", SIX_DAYS)),
    Problem("P8", "Panne du réseau", "Micro-réseau en pair à pair", "Beaucoup de messages",
            "vital_servi_pct", "Besoins vitaux servis", "%", "blackout_soir", ("C3", SERVER_DOWN), ("C6", SERVER_DOWN)),
    Problem("P9", "Coût de la communication", "Carnet d'ordres commun", "",
            "messages_par_pas", "Messages par quart d'heure", "", SUMMER,
            ("C5", {"market": {"mechanism": "bilateral"}}), ("C5", {})),
    Problem("P10", "Comportement humain", "Confort garanti, l'habitant décide", "",
            "facture_moyenne_dh_j", "Facture moyenne", "DH/j", "adhesion_humaine", ("H", {}), ("C6", {})),
]

BILAN = [
    ("energie_perdue_kwh", "Énergie solaire perdue", "kWh/j", 1),
    ("autoconsommation_pct", "Soleil utilisé dans le quartier", "%", 0),
    ("pointe_soir_kw", "Pointe du soir au transformateur", "kW", 1),
    ("pointe_jour_kw", "Pointe sur 24 h au transformateur", "kW", 1),
    ("surcharge_h", "Surcharge du transformateur", "h/j", 2),
    ("facture_moyenne_dh_j", "Facture moyenne d'un foyer", "DH/j", 2),
    ("effort_modeste_pct", "Part du revenu des foyers modestes", "%", 2),
    ("co2_kg_j", "CO₂ du quartier", "kg/j", 0),
]
# fmt: on


def lexicon() -> list[dict]:
    """Lexique des infobulles : lu dans docs/glossaire.md, seule source des définitions (A8)."""
    text = (ROOT / "docs" / "glossaire.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| \*\*(.+?)\*\* \| (.+) \|$", text, flags=re.M)
    return [
        {"names": [n.strip() for n in re.split(r" / | \(|\)", names) if n.strip()],
         "definition": re.sub(r"[*`]", "", definition)}
        for names, definition in rows
    ]  # fmt: skip


RIVALS = ("C1", "C2", "C2I", "C3R")
PROOF_DAYS = (("journee_ete_ensoleillee", "Un jour d'été"), ("journee_hiver_nuageuse", "Un jour d'hiver"))
PROOF_DIGITS = {"effort_modeste_pct": 1, "facture_moyenne_dh_j": 2, "surcharge_h": 2, "energie_perdue_kwh": 1}


def proofs() -> dict:
    """SunShare face à ses concurrents : moyennes et verdicts de la campagne, défaites comprises (A1, A12)."""
    folder = RESULTS_DIR / "campaign"
    if not (folder / "comparaisons.json").exists():
        return {"available": False}
    data = json.loads((folder / "comparaisons.json").read_text(encoding="utf-8"))
    indicators = _read_yaml("experiments", "comparaisons.yaml")["indicateurs"]
    lines = [x for x in data["lignes"] if x["famille"] == "concurrents" and x["variante"] == "C6"]
    rows: dict[tuple[str, str], dict] = {}
    for x in lines:
        key = x["indicateur"]
        row = rows.setdefault(
            (x["scenario"], key),
            {"scenario": x["scenario"], "label": indicators[key]["nom"], "unit": indicators[key]["unite"],
             "digits": PROOF_DIGITS.get(key, 0), "ours": x["moyenne_variante"], "cells": {}},
        )  # fmt: skip
        row["cells"][x["contre"]] = {
            "mean": x["moyenne_contre"], "verdict": x["verdict"], "gap": x["ecart"], "interval": x["intervalle"],
            "p": x["p_holm"], "effect": x["effet"],
        }  # fmt: skip
    return {
        "available": True,
        "seeds": lines[0]["tirages"],
        "confidence": data["confiance"],
        "rivals": list(RIVALS),
        "scenarios": [
            {"name": name, "title": title, "summary": _duel_sentence(name, title, lines)}
            for name, title in PROOF_DAYS
        ],
        "rows": list(rows.values()),
        "objectives": json.loads((folder / "objectifs.json").read_text(encoding="utf-8")),
    }


def _duel_sentence(scenario: str, title: str, lines: list[dict]) -> str:
    """Phrase de conclusion, écrite d'après les verdicts : elle dit aussi où SunShare perd."""
    duel = [x["verdict"] for x in lines if x["scenario"] == scenario and x["contre"] == "C3R"]
    cost = next(
        x
        for x in lines
        if x["scenario"] == scenario and x["contre"] == "C3R" and x["indicateur"] == "cout_total_dh_j"
    )
    verdict = {
        "gagne": "SunShare coûte moins cher",
        "perd": "SunShare coûte plus cher",
        "égalité": "le coût est à égalité",
    }
    won, lost = duel.count("gagne"), duel.count("perd")
    return (
        f"{title}, face à une IA centralisée : {verdict[cost['verdict']]}. "
        f"Sur {len(duel)} critères, SunShare en gagne {won} et en perd {lost}."
    )


@lru_cache(maxsize=1)
def problem_chain() -> list[dict]:
    """La chaîne P1 à P10, avec l'indicateur mesuré sans puis avec la solution.

    Les moyennes de la campagne sont lues si elles existent ; sinon on simule une graine en direct.
    """
    measured = RESULTS_DIR / "campaign" / "chaine.json"
    if measured.exists():
        return json.loads(measured.read_text(encoding="utf-8"))
    rows = []
    for p in CHAIN:
        values = [
            float(summarize(simulate(code, p.scenario, **overrides))[p.key])
            for code, overrides in (p.before, p.after)
        ]
        row = {k: getattr(p, k) for k in ("code", "problem", "solution", "creates", "indicator", "unit")}
        rows.append(row | {"before": round(values[0], 3), "after": round(values[1], 3), "seeds": 1})
    return rows


@lru_cache(maxsize=4)
def bilan(scenario: str = "histoire_soutenance", seed: int = 1) -> dict:
    """Tableau final de la démo : C1 (aujourd'hui), C4 (partage naïf) et C6 (SunShare complet)."""
    columns = ("C1", "C4", "C6")
    data = {c: summarize(simulate(c, scenario, simulation={"seed": seed})) for c in columns}
    rows = [
        {
            "label": label,
            "unit": unit,
            "digits": digits,
            **{c: round(float(data[c][key]), 3) for c in columns},
        }
        for key, label, unit, digits in BILAN
    ]
    # Dernière ligne : la même question un soir de blackout (scénario dédié).
    vital = {c: summarize(simulate(c, "blackout_soir"))["vital_servi_pct"] for c in columns}
    label = "Besoins vitaux servis pendant un blackout de 6 h"
    rows.append(
        {"label": label, "unit": "%", "digits": 0, **{c: round(float(v), 1) for c, v in vital.items()}}
    )
    return {"scenario": scenario, "seed": seed, "rows": rows}


def _read_csv(path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [{k: _number(v) for k, v in row.items()} for row in csv.DictReader(handle)]


def _number(text: str):
    try:
        return round(float(text), 4)
    except ValueError:
        return text
