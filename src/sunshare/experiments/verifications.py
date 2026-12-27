"""Vérifications : mesurer ce que le rapport expliqué affirmait sans preuve.

Résout un besoin de rigueur : chaque « on ne l'a pas testé » du rapport devient une mesure (P1, P3, P7, P8).
[Cours SMA — tolérance aux pannes] On rend un agent muet et sourd, puis on regarde ce que font les autres.

    python -m sunshare.experiments.verifications [partie ...]     (sans argument : toutes)

Sorties : experiments/results/verifications/<partie>.json ; réglages : configs/experiments/verifications.yaml.
Le moteur n'est pas modifié : les politiques d'essai sont posées de l'extérieur.
"""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from statistics import median
from typing import Any

import numpy as np
import pandas as pd
import yaml

from sunshare.coordination.election import MARKET
from sunshare.core.config import CONFIG_DIR, QUICK, RESULTS_DIR, load_settings
from sunshare.core.engine import NeighborhoodEngine, simulate
from sunshare.learning.rl.mdp import BatteryMDP, Economics
from sunshare.learning.rl.policy import LearnedPolicy
from sunshare.learning.rl.traces import SEASONS, Traces, concatenate, record_traces
from sunshare.market.double_auction import clear_double_auction
from sunshare.market.orders import EPSILON, Order
from sunshare.metrics.summary import summarize

FOLDER = RESULTS_DIR / "verifications"
Table = tuple[np.ndarray, np.ndarray]  # (politique, états rencontrés)


@dataclass
class Trial:
    """Une simulation d'essai ; `labels` identifie la ligne de résultat."""

    labels: dict[str, Any]
    configuration: str
    scenario: str
    overrides: dict[str, Any] = field(default_factory=dict)
    dead: dict[str, Any] | None = None  # {agent, hour} : panne d'un agent de service
    table: Table | None = None  # politique de batterie à la place de celle de models/


def read_plan() -> dict[str, Any]:
    plan = yaml.safe_load((CONFIG_DIR / "experiments" / "verifications.yaml").read_text(encoding="utf-8"))
    if QUICK:  # moins de tirages, mêmes parties
        plan["seeds"] = 2
        plan["hiver"] |= {"seeds": 2, "seasons": ["hiver"], "extra_seeds": [107, 108]}
        plan["prix_batterie"] |= {"seeds": 2, "multipliers": [1.0], "community_battery_kwh": [60]}
        plan["election"] |= {"seeds": 4, "losses": [0.0, 0.2]}
        plan["echelle"] |= {"repeats": 1, "neighborhoods": ["petit"]}
    return plan


def play(trial: Trial) -> NeighborhoodEngine:
    """Simule un essai jusqu'au bout."""
    model = NeighborhoodEngine(load_settings(trial.configuration, trial.scenario, overrides=trial.overrides))
    if trial.table:
        policy = LearnedPolicy.__new__(LearnedPolicy)
        policy.policy, policy.known = trial.table
        model.storage_policy = policy
    if trial.dead:
        while model.t < model.clock.slot_of_hour(trial.dead["hour"]):
            model.step()
        model.fail_service(trial.dead["agent"])
    return model.run()


def measure(trial: Trial) -> dict[str, Any]:
    return trial.labels | summarize(play(trial))


def run_all(trials: list[Trial], workers: int) -> pd.DataFrame:
    with ProcessPoolExecutor(workers) as pool:
        return pd.DataFrame(pool.map(measure, trials))


def means(frame: pd.DataFrame, by: list[str], keys: list[str]) -> list[dict[str, Any]]:
    """Moyenne et écart-type de quelques indicateurs, une ligne par groupe."""
    groups = frame.groupby(by, sort=False)[keys]
    table = groups.mean().join(groups.std(ddof=1).add_suffix("_std"))
    table.insert(0, "tirages", frame.groupby(by, sort=False).size())
    return json.loads(table.round(4).reset_index().to_json(orient="records"))


def wins(frame: pd.DataFrame, by: list[str], variant: str, a: str, b: str, key: str) -> list[dict[str, Any]]:
    """Nombre de tirages où `a` coûte moins cher que `b`, à tirage égal, et écart moyen."""
    rows = []
    for group, part in frame.groupby(by, sort=False):
        wide = part.pivot(index="graine", columns=variant, values=key)
        gap = wide[a] - wide[b]
        names = dict(zip(by, group, strict=True))
        rows.append(names | {"politique": a, "contre": b, "gagnes": int((gap < 0).sum()), "tirages": len(gap),
                             "ecart_moyen": round(float(gap.mean()), 4)})  # fmt: skip
    return rows


# --- 1. Panne d'un agent de service (P1, P3, P4, P8) --------------------------------------------------------


def failures(plan: dict[str, Any]) -> dict[str, Any]:
    """Que se passe-t-il si le carnet, le guichet solidaire ou l'agent transformateur tombe ?"""
    trials = [
        Trial({"scenario": scenario, "panne": name + ("" if relief or not dead else ", sans relève"), "graine": seed},
              "C6", scenario, {"simulation": {"seed": seed}, "takeover": {"enabled": relief}}, dead)
        for scenario in plan["pannes"]["scenarios"]
        for name, dead in plan["pannes"]["variants"].items()
        for relief in ((True, False) if dead else (True,))
        for seed in range(1, plan["seeds"] + 1)
    ]  # fmt: skip
    trials += [  # la situation actuelle, pour situer la perte
        Trial({"scenario": s, "panne": "C1, sans panne", "graine": seed}, "C1", s, {"simulation": {"seed": seed}})
        for s in plan["pannes"]["scenarios"]
        for seed in range(1, plan["seeds"] + 1)
    ]  # fmt: skip
    keys = ["cout_total_dh_j", "echange_local_kwh", "autoconsommation_pct", "energie_perdue_kwh", "pointe_soir_kw",
            "charge_max_pct", "surcharge_h", "effort_modeste_pct", "gini_effort", "confort_respecte_pct",
            "vital_servi_pct", "essentiel_non_servi_kwh", "messages_par_pas", "pointe_jour_kw", "messages_releve",
            "interruption_carnet_h", "interruption_transformateur_h", "interruption_guichet_h"]  # fmt: skip
    return {"lignes": means(run_all(trials, plan["workers"]), ["scenario", "panne"], keys)}


def _elect(job: tuple[str, int, float, int]) -> dict[str, Any]:
    """Coupe le carnet, puis surveille chaque scrutin et le nombre de carnets en service."""
    scenario, hour, loss, seed = job
    overrides = {"simulation": {"seed": seed}, "network": {"loss_probability": loss, "retries": 0}}
    model = NeighborhoodEngine(load_settings("C6", scenario, overrides=overrides))
    while model.t < model.clock.slot_of_hour(hour):
        model.step()
    model.fail_service(MARKET)
    failure, together = model.t, 0
    while model.t < model.total_steps:
        model.step()
        together = max(together, sum(m.alive for m in model.markets))
    elections = [t for t in model.takeovers if t["service"] == MARKET]
    first = elections[0] if elections else {"step": model.total_steps, "messages": 0}
    return {"perte_pct": 100 * loss, "graine": seed, "carnets_ensemble_max": together,
            "elections": len(elections), "delai_h": (first["step"] - failure) * model.clock.dt_h,
            "messages_election": first["messages"]}  # fmt: skip


def election(plan: dict[str, Any]) -> dict[str, Any]:
    """Combien de temps sans carnet, combien de messages, et jamais deux carnets à la fois ? (A10)"""
    cfg = plan["election"]
    jobs = [(cfg["scenario"], cfg["hour"], x, s) for x in cfg["losses"] for s in range(1, cfg["seeds"] + 1)]
    with ProcessPoolExecutor(plan["workers"]) as pool:
        frame = pd.DataFrame(pool.map(_elect, jobs, chunksize=4))
    worst = frame.groupby("perte_pct", sort=False).agg(
        {"delai_h": "max", "elections": "max", "carnets_ensemble_max": "max"}
    )
    lines = means(frame, ["perte_pct"], ["delai_h", "messages_election", "elections"])
    for line in lines:
        line |= {f"{k}_pire": float(v) for k, v in worst.loc[line["perte_pct"]].items()}
    return {"lignes": lines}


# --- 2. Pourquoi l'apprentissage perd-il en hiver ? (P7, D7) ---------------------------------------------------


def _trace(job: tuple[int, str, dict[str, Any]]) -> Traces:
    seed, season, overrides = job
    return record_traces(seed, season, 6, overrides=overrides)


def traces_by_season(pool: ProcessPoolExecutor, overrides: dict[str, Any] | None = None) -> dict[str, Traces]:
    """Les mêmes journées d'apprentissage que learning/rl/train.py, rangées par saison."""
    from sunshare.learning.rl.train import TRAIN_SEEDS

    jobs = [(seed, season, overrides or {}) for seed in TRAIN_SEEDS for season in SEASONS]
    parts = list(pool.map(_trace, jobs))
    return {s: concatenate([p for p, job in zip(parts, jobs, strict=True) if job[1] == s]) for s in SEASONS}


def mixed(by_season: dict[str, Traces]) -> Traces:
    """Toutes les saisons, dans l'ordre exact de `collect` (graine puis saison) : même apprentissage."""
    from sunshare.learning.rl.train import TRAIN_SEEDS

    count = len(TRAIN_SEEDS)
    cut = {s: np.split(np.arange(len(t)), count) for s, t in by_season.items()}
    return concatenate([
        Traces(**{n: v[cut[s][k]] for n, v in vars(by_season[s]).items()}) for k in range(count) for s in SEASONS
    ])  # fmt: skip


def learn(job: tuple[Traces, float, float, bool, dict[str, Any]]) -> Table:
    """Même recette que learning/rl/train.py ; paramètres : usure, prime de réserve, fédéré ou non, réglages."""
    from sunshare.learning.rl.dynamic_programming import value_iteration
    from sunshare.learning.rl.q_learning import federated_q_learning, train_q_learning
    from sunshare.learning.rl.train import only_house

    traces, wear, outage, federated, changes = job
    settings = load_settings("C6", "usure_batteries")
    cfg = settings.rl.model_copy(update=changes)
    eco = replace(Economics.from_settings(settings), wear_cost=wear, outage_cost=outage)
    mdp = BatteryMDP(traces, eco, cfg.soc_levels, cfg.outlook_edges)
    planned = value_iteration(mdp, cfg.gamma).policy.reshape(mdp.shape)
    if federated:
        private = [only_house(traces, h) for h in np.unique(traces.house)]
        learned = federated_q_learning(private, eco, cfg, cfg.training_episodes)
    else:
        learned = train_q_learning(traces, eco, cfg, cfg.training_episodes)
    seen = learned.visits.sum(axis=-1) > 0
    return np.where(seen, learned.policy, planned), seen | mdp.observed.reshape(mdp.shape)


def winter(plan: dict[str, Any]) -> dict[str, Any]:
    """Une cause à la fois : on retire ou on ajoute un seul choix à la table du dépôt (ADR-020).

    Pistes : la prime de réserve, une table par saison, le soleil annoncé dans l'état, gamma, et la valeur
    d'un kWh vendu (tarif du réseau évité au quartier, ou prix local encaissé par la maison).

    Une table « de saison » voit quatre fois moins de journées que la table commune. Pour ne pas confondre
    la saison et la quantité de données, une seconde version reçoit autant de journées que la commune.
    """
    cfg = plan["hiver"]
    eco = Economics.from_settings(load_settings("C6", "usure_batteries"))
    with ProcessPoolExecutor(plan["workers"]) as pool:
        by_season = traces_by_season(pool)
        everything = mixed(by_season)
        jobs = {("commune", "avec prime"): (everything, eco.wear_cost, eco.outage_cost, False, {}),
                ("commune", "sans prime"): (everything, eco.wear_cost, 0.0, False, {}),
                ("fédérée", "avec prime"): (everything, eco.wear_cost, eco.outage_cost, True, {})}  # fmt: skip
        selfish = replace(everything, sale_value=everything.price)
        for name, traces, changes in (
            ("gamma 0,9", everything, {"gamma": cfg["short_gamma"]}),
            ("vente au prix local", selfish, {}),
            ("avec soleil annoncé", everything, {"outlook_edges": cfg["outlook_edges"]}),
        ):
            jobs["commune", name] = (traces, eco.wear_cost, eco.outage_cost, False, changes)
        first, last = cfg["extra_seeds"]
        for season in cfg["seasons"]:
            more = pool.map(_trace, [(seed, season, {}) for seed in range(first, last + 1)])
            long = concatenate([by_season[season], *more])
            jobs[season, "longue, avec prime"] = (long, eco.wear_cost, eco.outage_cost, False, {})
            jobs[season, "longue, sans prime"] = (long, eco.wear_cost, 0.0, False, {})
            jobs[season, "avec prime"] = (by_season[season], eco.wear_cost, eco.outage_cost, False, {})
            jobs[season, "sans prime"] = (by_season[season], eco.wear_cost, 0.0, False, {})
        tables = dict(zip(jobs, pool.map(learn, jobs.values()), strict=True))
    same = float((tables["commune", "avec prime"][0] == LearnedPolicy("B3").policy).mean())
    trials = []
    for season in cfg["seasons"]:
        choices: dict[str, Table | None] = {
            "B1 tarif": None,
            "commune, avec prime": tables["commune", "avec prime"],
            "commune, sans prime": tables["commune", "sans prime"],
            "commune, gamma 0,9": tables["commune", "gamma 0,9"],
            "commune, vente au prix local": tables["commune", "vente au prix local"],
            "commune, avec soleil annoncé": tables["commune", "avec soleil annoncé"],
            "de saison, avec prime": tables[season, "avec prime"],
            "de saison, sans prime": tables[season, "sans prime"],
            "de saison, plus de jours, avec prime": tables[season, "longue, avec prime"],
            "de saison, plus de jours, sans prime": tables[season, "longue, sans prime"],
            "fédérée, avec prime": tables["fédérée", "avec prime"],
        }
        for name, table in choices.items():
            for seed in range(1, cfg["seeds"] + 1):
                overrides = {"simulation": {"seed": seed, "days": cfg["days"]}, "weather": {"season": season}}
                if name == "commune, avec soleil annoncé":
                    overrides["rl"] = {"outlook_edges": cfg["outlook_edges"]}
                if table is None:
                    overrides["storage"] = {"policy": "B1"}
                labels = {"saison": season, "table": name, "graine": seed}
                trials.append(Trial(labels, "C6", "usure_batteries", overrides, table=table))
    frame = run_all(trials, plan["workers"])
    keys = ["cout_total_dh_j", "cout_reseau_dh_j", "usure_dh_j", "cycles_par_jour"]
    duels = []
    for name in frame["table"].unique():
        if name != "B1 tarif":
            duels += wins(frame, ["saison"], "table", name, "B1 tarif", "cout_total_dh_j")
        if name not in ("B1 tarif", "commune, avec prime"):
            duels += wins(frame, ["saison"], "table", name, "commune, avec prime", "cout_total_dh_j")
    context, versus = winter_context(plan)
    return {
        "table_du_depot_reproduite": same,
        "heures_par_table": {
            "commune": len(everything),
            "de saison": len(by_season["hiver"]),
            "plus de jours": len(long),
        },
        "lignes": means(frame, ["saison", "table"], keys),
        "duels": duels,
        "contexte": context,
        "duels_contexte": versus,
    }


def winter_context(plan: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Même table, mêmes jours : le duel contre B1 dépend-il du reste de la version 2 ?

    On retire le lissage de la nuit (ADR-022), puis l'aide selon l'effort (ADR-021), un seul à la fois.
    """
    cfg = plan["hiver"]
    trials = [
        Trial({"saison": season, "contexte": context, "politique": name, "graine": seed}, "C6", "usure_batteries",
              changes | {"simulation": {"seed": seed, "days": cfg["days"]}, "weather": {"season": season},
                         "storage": {"policy": policy}})
        for season in cfg["seasons"]
        for context, changes in cfg["contexts"].items()
        for name, policy in (("B1 tarif", "B1"), ("B3 Q-Learning", "B3"))
        for seed in range(1, cfg["seeds"] + 1)
    ]  # fmt: skip
    frame = run_all(trials, plan["workers"])
    duels = wins(frame, ["saison", "contexte"], "politique", "B3 Q-Learning", "B1 tarif", "cout_total_dh_j")
    return means(frame, ["saison", "contexte", "politique"], ["cout_total_dh_j", "cycles_par_jour"]), duels


# --- 3. Sensibilité au prix des batteries (P7, F16) ------------------------------------------------------------


def _sized(job: tuple[float, float, str, int]) -> dict[str, Any]:
    """Coût complet d'une journée, équipements compris (même formule que sizing_tune.py)."""
    from sunshare.experiments.sizing_tune import SCENARIOS, amortisation, overrides_for

    price, kwh, season, seed = job
    sizing = yaml.safe_load((CONFIG_DIR / "experiments" / "dimensionnement.yaml").read_text(encoding="utf-8"))
    pack = load_settings("C6").battery.pack_cost_usd_per_kwh * price
    overrides = overrides_for(kwh, 1.0) | {
        "simulation": {"seed": seed},
        "battery": {"pack_cost_usd_per_kwh": pack},
    }
    model = simulate("C6", SCENARIOS[season], **overrides)
    row = summarize(model)
    homes = sum(b.battery.wear_dh for b in model.buildings if b.battery) / model.recorder.days
    cost = row["cout_reseau_dh_j"] + amortisation(model, sizing) + homes
    return {"prix": price, "kwh": kwh, "saison": season, "graine": seed, "cout_dh_j": cost}


def battery_price(plan: dict[str, Any]) -> dict[str, Any]:
    """L'usure dépend du prix : la politique apprise et la taille choisie tiennent-elles encore ?"""
    cfg = plan["prix_batterie"]
    base = load_settings("C6", "usure_batteries")
    pack, outage = base.battery.pack_cost_usd_per_kwh, Economics.from_settings(base).outage_cost
    price_of = {m: {"battery": {"pack_cost_usd_per_kwh": pack * m}} for m in cfg["multipliers"]}
    with ProcessPoolExecutor(plan["workers"]) as pool:
        jobs = [(mixed(traces_by_season(pool, price_of[m])), base.battery.wear_cost * m, outage, False, {})
                for m in cfg["multipliers"]]  # fmt: skip
        tables = dict(zip(cfg["multipliers"], pool.map(learn, jobs), strict=True))
        sizes = [(m, k, s, seed) for m in cfg["multipliers"] for k in cfg["community_battery_kwh"]
                 for s in cfg["seasons"] for seed in range(1, cfg["seeds"] + 1)]  # fmt: skip
        sized = pd.DataFrame(pool.map(_sized, sizes))
    trials = []
    for m in cfg["multipliers"]:
        for season in cfg["seasons"]:
            for name in ("B1 tarif", "table du dépôt", "table réapprise"):
                for seed in range(1, cfg["seeds"] + 1):
                    overrides = {
                        "simulation": {"seed": seed, "days": cfg["days"]},
                        "weather": {"season": season},
                    }
                    overrides |= price_of[m] | ({"storage": {"policy": "B1"}} if name == "B1 tarif" else {})
                    labels = {"prix": m, "saison": season, "politique": name, "graine": seed}
                    table = tables[m] if name == "table réapprise" else None
                    trials.append(Trial(labels, "C6", "usure_batteries", overrides, table=table))
    frame = run_all(trials, plan["workers"])
    duels = []
    for name in ("table du dépôt", "table réapprise"):
        duels += wins(frame, ["prix", "saison"], "politique", name, "B1 tarif", "cout_total_dh_j")
    keys = ["cout_total_dh_j", "usure_dh_j", "cycles_par_jour"]
    return {
        "jours": cfg["days"], "usure_dh_par_kwh": {str(m): round(base.battery.wear_cost * m, 3) for m in cfg["multipliers"]},
        "lignes": means(frame, ["prix", "saison", "politique"], keys), "duels": duels,
        "tailles": means(sized, ["prix", "kwh"], ["cout_dh_j"]),
    }  # fmt: skip


# --- 4. La batterie commune, réserve de blackout ? (P8, F16) ------------------------------------------------------


def reserve(plan: dict[str, Any]) -> dict[str, Any]:
    """Besoins servis pendant une panne selon la taille de la batterie commune, la saison et la durée."""
    cfg, trials = plan["reserve"], []
    for name, c in cfg["conditions"].items():
        for kwh in cfg["community_battery_kwh"]:
            battery = {"enabled": kwh > 0} | ({"capacity_kwh": kwh, "power_kw": 0.4 * kwh} if kwh else {})
            for seed in range(1, plan["seeds"] + 1):
                overrides = {
                    "simulation": {"seed": seed, "days": c["days"]}, "community_battery": battery,
                    "weather": {"season": c["season"], "sky": c["sky"]}, "blackout": {"duration_h": c["duration_h"]},
                }  # fmt: skip
                labels = {"condition": name, "kwh": kwh, "graine": seed}
                trials.append(Trial(labels, "C6", "blackout_soir", overrides))
    frame = run_all(trials, plan["workers"])
    for level in ("vital", "essentiel", "confort"):  # par jour -> pendant toute la panne
        days = frame["condition"].map({n: c["days"] for n, c in cfg["conditions"].items()})
        frame[f"{level}_manquant_kwh"] = frame[f"{level}_non_servi_kwh"] * days
    keys = ["blackout_h", "vital_servi_pct", "vital_heures_tenues", "vital_manquant_kwh", "essentiel_manquant_kwh",
            "confort_manquant_kwh"]  # fmt: skip
    lines = means(frame, ["condition", "kwh"], keys)
    worst = frame.groupby(["condition", "kwh"], sort=False)["vital_servi_pct"].min()
    for line in lines:
        line["vital_servi_pire_pct"] = round(float(worst[line["condition"], line["kwh"]]), 4)
    return {"lignes": lines}


def endurance(plan: dict[str, Any]) -> dict[str, Any]:
    """Temps écoulé avant le premier manque de vital selon la réserve gardée, et prix de cette réserve les jours normaux."""
    cfg, trials = plan["duree"], []
    days = 1 + int(np.ceil(cfg["duration_h"] / 24))
    for name, c in cfg["seasons"].items():
        for soc in cfg["reserve_soc"]:
            for seed in range(cfg["first_seed"], cfg["first_seed"] + plan["seeds"]):
                kept = {"community_battery": {"island_reserve_soc": soc}}
                labels = {"saison": name, "reserve_pct": round(100 * soc), "graine": seed}
                crisis = kept | {
                    "simulation": {"seed": seed, "days": days}, "blackout": {"duration_h": cfg["duration_h"]},
                    "weather": {"season": c["season"], "sky": c["sky"]},
                }  # fmt: skip
                trials.append(Trial(labels | {"cas": "panne"}, "C6", "blackout_soir", crisis))
                trials.append(
                    Trial(
                        labels | {"cas": "normal"}, "C6", c["scenario"], kept | {"simulation": {"seed": seed}}
                    )
                )
    frame = run_all(trials, plan["workers"])
    by = ["saison", "reserve_pct"]
    crisis, normal = frame[frame.cas == "panne"], frame[frame.cas == "normal"]
    lines = means(crisis, by, ["vital_premier_manque_h", "vital_servi_pct"])
    worst = crisis.groupby(by)["vital_premier_manque_h"].min()
    cost = normal.groupby(by)["cout_total_dh_j"].mean()
    for line in lines:
        key = (line["saison"], line["reserve_pct"])
        line["premier_manque_pire_h"] = round(float(worst[key]), 2)
        line["cout_normal_dh_j"] = round(float(cost[key]), 2)
    return {"duree_h": cfg["duration_h"], "lignes": lines}


# --- 5. Mentir sur son prix rapporte-t-il ? (P1) -----------------------------------------------------------------


def profit(agent: str, orders: list[Order], truth: list[Order], clearing) -> float:
    """Gain d'un agent (DH) : quantité servie x écart entre le prix et sa VRAIE limite.

    Quand il a deux ordres du même côté, le carnet sert d'abord le plus avantageux, comme l'enchère.
    """
    gain = 0.0
    for side, name, sign in (("vente", "seller", 1), ("achat", "buyer", -1)):
        served = sum(t.kwh for t in clearing.trades if getattr(t, name) == agent)
        mine = [(o, t) for o, t in zip(orders, truth, strict=True) if o.agent == agent and o.side == side]
        for order, true in sorted(mine, key=lambda pair: sign * pair[0].limit_price):
            kwh = min(served, order.kwh)
            gain += kwh * sign * ((clearing.price or 0.0) - true.limit_price)
            served -= kwh
    return gain


def _lies(job: tuple[int, list[int], float]) -> list[dict[str, Any]]:
    """Rejoue chaque séance d'une journée C6 en changeant le prix d'UN agent."""
    seed, lies, threshold = job
    model = NeighborhoodEngine(
        load_settings("C6", "journee_ete_ensoleillee", overrides={"simulation": {"seed": seed}})
    )
    boards, original = [], model.market.clear

    def spy(ctx):
        boards.append((list(model.market.board), ctx.buyback, ctx.retail + ctx.congestion_fee))
        return original(ctx)

    model.market.clear = spy
    model.run()
    rows = []
    for step, (board, floor, ceiling) in enumerate(boards):
        honest = clear_double_auction(board, floor, ceiling)
        if honest.price is None:
            continue
        for agent in sorted({o.agent for o in board}):
            before = profit(agent, board, board, honest)
            for lie in lies:  # le vendeur demande plus, l'acheteur offre moins
                factor = {"vente": 1 + lie / 100, "achat": 1 - lie / 100}
                fake = [
                    replace(o, limit_price=o.limit_price * factor[o.side]) if o.agent == agent else o for o in board
                ]  # fmt: skip
                result = clear_double_auction(fake, floor, ceiling)
                moved = result.price is None or abs(result.price - honest.price) > threshold
                rows.append({"graine": seed, "pas": step, "agent": agent, "mensonge_pct": lie, "prix_bouge": moved,
                             "gain_dh": profit(agent, fake, board, result) - before, "honnete_dh": before})  # fmt: skip
    return rows


def lying(plan: dict[str, Any]) -> dict[str, Any]:
    """Part des mensonges qui déplacent le prix, et gain d'un agent qui ment toute la journée."""
    cfg = plan["mensonge"]
    jobs = [(seed, cfg["lies_pct"], cfg["price_change_dh"]) for seed in range(1, plan["seeds"] + 1)]
    with ProcessPoolExecutor(plan["workers"]) as pool:
        frame = pd.DataFrame([row for rows in pool.map(_lies, jobs) for row in rows])
    lines = []
    for lie, part in frame.groupby("mensonge_pct"):
        day = part.groupby(["graine", "agent"])[["gain_dh", "honnete_dh"]].sum()
        names = day.index.get_level_values("agent")
        homes, shared = day[names.str.startswith("maison")], day[names == "batterie_commune"]
        lines.append({
            "mensonge_pct": int(lie), "essais": len(part),
            "prix_bouge_pct": 100 * float(part["prix_bouge"].mean()),
            "essais_gagnants_pct": 100 * float((part["gain_dh"] > EPSILON).mean()),
            "essais_perdants_pct": 100 * float((part["gain_dh"] < -EPSILON).mean()),
            "gain_maisons_dh_j": float(homes["gain_dh"].mean()),
            "gain_commune_dh_j": float(shared["gain_dh"].mean()),
            "gain_moyen_dh_j": float(day["gain_dh"].mean()), "gain_max_dh_j": float(day["gain_dh"].max()),
            "gain_min_dh_j": float(day["gain_dh"].min()), "gain_honnete_dh_j": float(day["honnete_dh"].mean()),
            "journees_gagnantes_pct": 100 * float((day["gain_dh"] > EPSILON).mean()),
        })  # fmt: skip
    return {"tirages": plan["seeds"], "lignes": [{k: round(v, 4) for k, v in line.items()} for line in lines]}


# --- 6. Les erreurs de prévision se compensent-elles ? (P5) ---------------------------------------------------------


def forecasts(plan: dict[str, Any]) -> dict[str, Any]:
    """Erreur à 24 h d'un foyer seul et du quartier entier, avec les prévisions utilisées par les agents."""
    cfg, rows = plan["prevision"], []
    for season in cfg["seasons"]:
        for method in cfg["methods"]:
            for seed in range(1, plan["seeds"] + 1):
                model = NeighborhoodEngine(load_settings("C6", overrides={
                    "simulation": {"seed": seed, "days": cfg["days"]}, "forecasting": {"method": method},
                    "weather": {"season": season, "sky": "mixte"}}))  # fmt: skip
                homes, day = (
                    [h.index for h in model.buildings if h.spec.is_household],
                    model.clock.steps_per_day,
                )
                alone, together = [], []
                for start in range(0, model.total_steps - day + 1, 4):
                    guess = np.stack([model.forecaster.load(i, start, day) for i in homes])
                    real = model.base_kw[homes, start : start + day]
                    guess, real = (
                        x.reshape(len(homes), -1, 4).mean(axis=2) for x in (guess, real)
                    )  # par heure
                    alone.append(np.abs(guess - real).mean(axis=1) / real.mean(axis=1))
                    together.append(np.abs((guess - real).sum(axis=0)).mean() / real.sum(axis=0).mean())
                rows.append({"saison": season, "methode": method, "graine": seed,
                             "un_foyer_pct": 100 * float(np.mean(alone)), "quartier_pct": 100 * float(np.mean(together))})  # fmt: skip
    return {"foyers": len(homes), "lignes": means(pd.DataFrame(rows), ["saison", "methode"], ["un_foyer_pct", "quartier_pct"])}  # fmt: skip


# --- 7. Passage à l'échelle ------------------------------------------------------------------------------------------


def scaling(plan: dict[str, Any]) -> dict[str, Any]:
    """Chronomètre une journée C6 selon la taille du quartier, dans un seul processus."""
    lines, day = [], "journee_ete_ensoleillee"
    simulate("C6", day)  # chauffe : modules et données chargés avant le chronomètre
    for name in plan["echelle"]["neighborhoods"]:
        spans = []
        for _ in range(plan["echelle"]["repeats"]):
            start = time.perf_counter()
            model = simulate("C6", day, name)
            spans.append(time.perf_counter() - start)
        lines.append({"batiments": len(model.specs), "duree_s": round(median(spans), 2), "min_s": round(min(spans), 2),
                      "max_s": round(max(spans), 2), "messages_par_pas": round(model.bus.stats.total / model.t, 1)})  # fmt: skip
    return {"repetitions": plan["echelle"]["repeats"], "lignes": lines}


PARTS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "echelle": scaling, "pannes": failures, "election": election, "hiver": winter, "prix_batterie": battery_price, "reserve": reserve,
    "duree": endurance, "mensonge": lying, "prevision": forecasts,
}  # fmt: skip


def main() -> None:
    plan = read_plan()
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or PARTS:
        start = time.perf_counter()
        facts = PARTS[name](plan)
        (FOLDER / f"{name}.json").write_text(
            json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        print(f"{name} : terminé en {time.perf_counter() - start:.0f} s", flush=True)


if __name__ == "__main__":
    main()
