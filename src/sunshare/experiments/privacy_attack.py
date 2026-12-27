"""Vie privée contre coût : que devine un curieux, et combien coûte chaque défense ? (A13 ; P5)

    python -m sunshare.experiments.privacy_attack [--textes]

Deux attaques. (1) Reconstruire la consommation d'une maison à partir de ses messages. (2) Reconnaître quel foyer a
envoyé des paramètres à l'apprentissage fédéré. Écrit experiments/results/privacy/vie_privee.json.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from typing import Any

import numpy as np
import yaml

from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR, load_settings
from sunshare.core.engine import NeighborhoodEngine
from sunshare.core.seeds import rng_for
from sunshare.experiments.statistics import mean_interval
from sunshare.learning.federated.client import FederatedClient
from sunshare.learning.federated.parameter_server import LOCAL_EPOCHS
from sunshare.learning.forecasting.dataset import build_federated_dataset
from sunshare.learning.forecasting.evaluate import score
from sunshare.learning.forecasting.network import NumpyForecastNet, Weights
from sunshare.metrics.summary import summarize
from sunshare.privacy.attacker import SIGNALS, Eavesdropper, attack, busy, ranking_score
from sunshare.privacy.defenses import clip_and_noise, epsilon

FOLDER = RESULTS_DIR / "privacy"


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "vie_privee.yaml").read_text(encoding="utf-8"))
    if QUICK:
        plan |= {"seeds": 2}
        plan["parametres"] |= {"tours": 3, "graines": 1}
    return plan


# --- 1. Lire les messages -------------------------------------------------------------------------------------------


def one_day(plan: dict[str, Any], job: tuple[str, int]) -> dict[str, Any]:
    """Une journée écoutée : ce que l'attaquant sait, ce qu'il entend, la vérité, et le coût du quartier."""
    name, seed = job
    variant = dict(plan["variantes"][name])
    settings = load_settings(
        variant.pop("configuration"), plan["scenario"], overrides=variant | {"simulation": {"seed": seed}}
    )
    spy = Eavesdropper(NeighborhoodEngine(settings)).run()
    facts = summarize(spy.model)
    return {"aides": spy.seen[:, :, SIGNALS.index("aide_demandee")].sum(axis=0) > 0, "public": spy.public(), "entendu": spy.heard(), "charge": spy.truth(), "pas": spy.model.total_steps,
            "cout": facts["cout_total_dh_j"], "messages": facts["messages"], "octets": facts["donnees_brutes_ko"]}  # fmt: skip


def listen(plan: dict[str, Any], days: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare l'attaquant qui écoute à celui qui ne connaît que l'heure, la météo et le toit."""
    steps, load = days[0]["pas"], np.concatenate([d["charge"] for d in days])
    count = len(days[0]["charge"]) // steps
    houses = np.tile(np.repeat(np.arange(count), steps), len(days))
    active = busy(load, steps)
    public = np.concatenate([d["public"] for d in days])
    deaf = attack(public, load, active, houses)
    spy = attack(
        np.column_stack([public, np.concatenate([d["entendu"] for d in days])]), load, active, houses
    )

    def by_house(errors: np.ndarray) -> np.ndarray:
        return np.array([errors[houses == h].mean() for h in range(count)])

    # Un score par maison : 0 = pas mieux que l'horloge, 100 = courbe reconstruite exactement.
    scores = 100 * (1 - by_house(spy["erreur"]) / by_house(deaf["erreur"]))
    low, high = mean_interval(scores)
    helped = (
        np.mean([d["aides"] for d in days], axis=0) >= 0.5
    )  # foyers qui demandent de l'aide un jour sur deux ou plus
    return {
        "score": round(float(scores.mean()), 1), "foyers_aides": int(helped.sum()),
        "score_aides": round(float(scores[helped].mean()), 1) if helped.any() else None, "score_autres": round(float(scores[~helped].mean()), 1), "intervalle": [round(float(low), 1), round(float(high), 1)],
        "activite_auc": round(ranking_score(spy["chance"], active), 1),
        "activite_auc_horloge": round(ranking_score(deaf["chance"], active), 1),
        "erreur_kw": round(float(spy["erreur"].mean()) * 4, 3), "erreur_horloge_kw": round(float(deaf["erreur"].mean()) * 4, 3),
        "cout_dh_j": round(float(np.mean([d["cout"] for d in days])), 1),
        "messages": round(float(np.mean([d["messages"] for d in days]))),
        "octets_bruts_ko": round(float(np.mean([d["octets"] for d in days])), 1),
    }  # fmt: skip


# --- 2. Lire les paramètres -----------------------------------------------------------------------------------------


def _flat(weights: Weights) -> np.ndarray:
    return np.concatenate([w.ravel() for w in weights])


def _shaped(flat: np.ndarray, like: Weights) -> Weights:
    cuts = np.cumsum([w.size for w in like])[:-1]
    return [part.reshape(w.shape) for part, w in zip(np.split(flat, cuts), like, strict=True)]


def _fit(weights: Weights, inputs: np.ndarray, targets: np.ndarray) -> float:
    net = NumpyForecastNet()
    net.weights = weights
    return float(np.abs(net.predict(inputs) - targets).mean())


def learn_privately(cfg: dict[str, Any], job: tuple[float | None, int]) -> dict[str, float]:
    """Apprentissage fédéré avec envois bornés et bruités ; au dernier tour, un curieux tente de les attribuer.

    Attaque forte : le curieux possède déjà les 23 courbes et cherche laquelle a produit l'envoi. Il choisit le foyer
    dont les données sont le mieux expliquées par ces paramètres, comparés au modèle commun.
    """
    noise, seed = job
    houses = build_federated_dataset()
    clients = [FederatedClient(h, int(rng_for(seed, "vie_privee", h.name).integers(2**31))) for h in houses]
    rng, common = rng_for(seed, "bruit_parametres"), NumpyForecastNet().weights
    norms: list[float] = []
    sent: list[Weights] = []
    before = common
    for _ in range(cfg["tours"]):
        before, base = common, _flat(common)
        updates = [_flat(c.train(common, LOCAL_EPOCHS)[0]) - base for c in clients]
        norms += [float(np.linalg.norm(u)) for u in updates]
        if noise is not None:
            updates = [clip_and_noise(u, cfg["borne"], noise, rng) for u in updates]
        sent = [_shaped(base + u, common) for u in updates]
        common = _shaped(base + np.mean(updates, axis=0), common)
    data = [(h.inputs["train"][::4], h.targets["train"][::4]) for h in houses]
    usual = np.array([_fit(before, *d) for d in data])
    gains = (
        np.array([[_fit(w, *d) for d in data] for w in sent]) / usual
    )  # ligne : envoi ; colonne : foyer supposé
    found = float(np.mean(gains.argmin(axis=1) == np.arange(len(houses))))
    net = NumpyForecastNet()
    net.weights = common
    error = score(houses, lambda h, r: net.predict(h.inputs["test"]))["mae_24h_pct"]
    return {"erreur_pct": error, "reconnus_pct": 100 * found, "norme_mediane": float(np.median(norms))}


# --- 3. Phrases et point d'entrée -----------------------------------------------------------------------------------


def sentences(facts: dict[str, Any]) -> dict[str, str]:
    """Phrases de l'écran, construites avec les chiffres mesurés."""
    lines = {x["nom"]: x for x in facts["messages"]}
    chief, usual, street = (
        lines["Centralisée"],
        lines["SunShare"],
        lines["SunShare, ordres regroupés par rue"],
    )

    def n(value: float, digits: int = 0) -> str:
        return f"{value:.{digits}f}".replace(".", ",")

    known = facts["parametres"][0]
    # Premier bruit qui ramène l'attaque près du hasard ; à défaut, le plus fort.
    noisy = [p for p in facts["parametres"] if p["bruit"]]
    hidden = next((p for p in noisy if p["reconnus_pct"] < 300 / facts["foyers"]), noisy[-1])
    rough = noisy[-1]
    return {
        "fuite": f"SunShare n'envoie aucune courbe, mais ses ordres parlent : un curieux retrouve {n(usual['score'])} % de ce qu'il "
                 f"ignorait sur la consommation d'une maison. Avec un serveur central, il retrouve {n(chief['score'])} %.",
        "defense": f"Regrouper les ordres par rue ramène le score de {n(usual['score_autres'])} à {n(street['score_autres'])} % pour les bâtiments "
                   f"qui ne demandent pas d'aide, et la journée coûte {n(street['cout_dh_j'])} DH au lieu de {n(usual['cout_dh_j'])}. "
                   f"Arrondir les ordres coûte plus cher (jusqu'à {n(max(x['cout_dh_j'] for x in lines.values()))} DH).",
        "reste": f"Les {street['foyers_aides']} bâtiments qui demandent souvent de l'aide restent transparents ({n(street['score_aides'])} %) : "
                 "leur demande dit exactement ce qui leur manque. Les heures de recharge annoncées au transformateur parlent aussi.",
        "parametres": f"Un curieux qui possède déjà toutes les courbes reconnaît l'auteur de {n(known['reconnus_pct'])} % des envois. Avec un "
                      f"bruit de {n(hidden['bruit'], 2)}, il n'en reconnaît plus que {n(hidden['reconnus_pct'])} %, pour une erreur de "
                      f"{n(hidden['erreur_pct'], 1)} % au lieu de {n(known['erreur_pct'], 1)}. Mais ce bruit ne donne aucune garantie "
                      f"mathématique utile : il en faudrait tellement que la prévision ne vaudrait plus rien (erreur de {n(rough['erreur_pct'])} %).",
    }  # fmt: skip


def publish(facts: dict[str, Any]) -> None:
    facts["phrases"] = sentences(facts)
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "vie_privee.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    """`--textes` : refait seulement les phrases, à partir des mesures déjà publiées."""
    if "--textes" in sys.argv:
        return publish(json.loads((FOLDER / "vie_privee.json").read_text(encoding="utf-8")))
    plan, start = read_plan(), time.perf_counter()
    names, seeds = list(plan["variantes"]), range(1, plan["seeds"] + 1)
    cfg = plan["parametres"]
    noisy = [(b, s) for b in cfg["bruits"] for s in range(1, cfg["graines"] + 1)]
    with ProcessPoolExecutor(plan["workers"]) as pool:
        days = list(pool.map(partial(one_day, plan), [(n, s) for n in names for s in seeds]))
        learned = list(pool.map(partial(learn_privately, cfg), noisy))
    facts: dict[str, Any] = {"tirages": plan["seeds"], "messages": [], "parametres": []}
    for i, name in enumerate(names):
        facts["messages"].append({"nom": name} | listen(plan, days[i * len(seeds) : (i + 1) * len(seeds)]))
    for i, noise in enumerate(cfg["bruits"]):
        mine = learned[i * cfg["graines"] : (i + 1) * cfg["graines"]]
        bound = epsilon(noise, cfg["tours"], cfg["delta"]) if noise else None
        facts["parametres"].append({
            "bruit": noise, "epsilon": round(bound, 1) if bound else None,
            **{k: round(float(np.mean([m[k] for m in mine])), 2) for k in mine[0]},
        })  # fmt: skip
    facts |= {
        "foyers": len(build_federated_dataset()),
        "tours": cfg["tours"],
        "delta": cfg["delta"],
        "borne": cfg["borne"],
    }
    publish(facts)
    for x in facts["messages"]:
        print(f"{x['nom']:<40} score {x['score']:5.1f} {x['intervalle']}  activité {x['activite_auc']} (horloge {x['activite_auc_horloge']})"
              f"  {x['cout_dh_j']} DH, {x['messages']} messages")  # fmt: skip
    for x in facts["parametres"]:
        print(x)
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
