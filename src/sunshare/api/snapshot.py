"""Photographies du quartier envoyées à l'interface (F14).

L'interface ne calcule rien : elle affiche ce que le moteur mesure. Trois niveaux :
- `describe`   : ce qui ne change pas (bâtiments, tarifs, courbe de référence) ;
- `snapshot`   : l'état du quartier à un pas ;
- `house_card` : la fiche d'une maison (appareils, échanges, explication, messages).
"""

from __future__ import annotations

import numpy as np

from sunshare.communication.acl import Ontology, Performative
from sunshare.core.engine import NeighborhoodEngine
from sunshare.metrics.fairness import live_effort

FLOW_MIN_KW = 0.05  # en dessous, un flux n'est pas dessiné


def describe(model: NeighborhoodEngine, reference: NeighborhoodEngine) -> dict:
    """Données fixes de la simulation, et courbes complètes de la configuration de référence."""
    cfg, steps = model.settings, model.total_steps
    sunlight = model.pv_kw.sum(axis=0)
    sunny = np.flatnonzero(sunlight[: model.clock.steps_per_day] > 0.02 * max(sunlight.max(), 1e-9))
    total_pv = sunlight.max() if sunlight.max() > 0 else 1.0
    return {
        "configuration": {"code": cfg.configuration.code, "title": cfg.configuration.title},
        "reference": {
            "code": reference.settings.configuration.code,
            "title": reference.settings.configuration.title,
        },
        "scenario": {"name": cfg.scenario.name, "title": cfg.scenario.title},
        "neighborhood": cfg.neighborhood.name,
        "city": cfg.site.name,
        "seed": cfg.simulation.seed,
        "steps": steps,
        "steps_per_day": model.clock.steps_per_day,
        "labels": [model.clock.label(s) for s in range(steps)],
        "columns": cfg.neighborhood.columns,
        "capacity_kw": cfg.transformer.capacity_kw,
        "periods": [model.grid.period(model.clock.hour(s)) for s in range(steps)],
        "retail": _round(model.retail_by_step, 3),
        "sun": _round(sunlight / total_pv, 3),
        "cloud": _round(model.cloud, 2),
        "temp": _round(model.temp_c, 1),
        "sun_azimuth": _round(
            model.weather.sun_azimuth[model.clock.steps_per_day :], 1
        ),  # pour la vue 3D (A3)
        "sun_elevation": _round(model.weather.sun_elevation[model.clock.steps_per_day :], 1),
        "sunrise": int(sunny[0]) if len(sunny) else 0,
        "sunset": int(sunny[-1]) if len(sunny) else 0,
        "community_battery": model.community_battery is not None,
        "central_server": model.aggregator is not None,
        "buildings": [
            {
                "id": s.id,
                "label": s.label,
                "kind": s.kind,
                "column": s.column,
                "row": s.row,
                "income": s.income,
                "priority": s.income == "modeste",  # servi en premier par la batterie commune
                "vital": s.kind in ("sante", "pompe") or s.medical,
                "pv_kwp": round(s.pv_kwp, 1),
                "azimuth": cfg.solar.orientations[s.orientation],
                "tilt": cfg.solar.tilt_deg,
                "battery_kwh": round(s.battery_kwh, 1) if model.energy_agents[s.id].battery else 0,
                "car": any(a.startswith("voiture") for a in s.appliances),
            }
            for s in model.specs
        ],
        "reference_kw": _round(reference.recorder.transformer_kw, 2),
        "reference_effort": live_effort(reference),
    }


def snapshot(model: NeighborhoodEngine) -> dict:
    """État du quartier après le pas `model.t - 1`."""
    rec, t, dt = model.recorder, model.t - 1, model.clock.dt_h
    done = slice(0, t + 1)
    buildings = []
    for house in model.buildings:
        f = house.flows
        entry = {
            "id": house.id,
            "pv": round(f.pv / dt, 2),
            "load": round(f.load / dt, 2),
            "import": round(f.grid_import / dt, 2),
            "export": round(f.grid_export / dt, 2),
            "lost": round(f.curtailed / dt, 2),
            "net": round((f.pv - f.load) / dt, 2),
            "charging": round((f.charge - f.discharge) / dt, 2),
            "unserved": round(f.unserved / dt, 2),
            "car_on": any(x.appliance.startswith("voiture") for x in house.running_tasks(t))
            and model.ctx.grid_available,
        }
        if house.battery:
            entry["soc"] = round(house.battery.soc, 3)
        if model.settings.trust.enabled:
            entry["reputation"] = round(model.trust.score(house.id), 2)
            entry["excluded"] = not model.trust.is_trusted(house.id, t)
        if house.id in model.cheaters:
            entry["cheater"] = True
        if not model.ctx.grid_available and house.island:
            entry["vital_ok"] = house.island.missing["vital"] < 1e-6
        buildings.append(entry)
    loss = rec.flows["curtailed"][done].sum()
    pv = rec.flows["pv"][done].sum()
    export = rec.flows["grid_export"][done].sum()
    shared = sum(x.kwh for x in rec.trades)
    solidarity = sum(x.kwh for x in rec.trades if x.kind in ("don", "social", "batterie_solidaire"))
    overload = np.abs(rec.transformer_kw[done]) > model.transformer.capacity_kw + 1e-6
    result = {
        "facts": _facts(model, shared, float(overload.sum() * dt)),
        "step": t,
        "label": model.clock.label(t),
        "period": model.ctx.period,
        "grid": model.ctx.grid_available,
        "server": model.aggregator.alive if model.aggregator else None,
        "hosts": {  # services relancés chez une maison élue (A10)
            s.role: s.house.id
            for s in (model.market, model.transformer_agent, model.desk)
            if s.house and s.alive
        },
        "buildings": buildings,
        "flows": _flows(model),
        "price": round(model.clearing.price, 3) if model.clearing.price is not None else None,
        "retail": round(model.ctx.retail, 3),
        "buyback": round(model.ctx.buyback, 3),
        "transformer_kw": round(model.transformer.load_kw, 2),
        "series_kw": _round(rec.transformer_kw[done], 2),
        "forecast_kw": _forecast(model, t),
        "effort": live_effort(model),
        "totals": {
            "lost_kwh": round(float(loss), 1),
            "shared_kwh": round(shared, 1),
            "solidarity_kwh": round(solidarity, 1),
            "self_pct": round(100 * float((pv - loss - export) / pv), 1) if pv > 0 else None,
            "overload_h": round(float(overload.sum() * dt), 2),
            "import_kwh": round(float(rec.flows["grid_import"][done].sum()), 1),
            "messages": model.bus.stats.total,
            "raw_kb": round(model.bus.stats.raw_values * 4 / 1024, 1),
            "cheat_loss_dh": round(
                sum(a.ledger.cheat_loss for a in model.buildings if a.id not in model.cheaters), 2
            ),
            "vital_missing_kwh": round(float(rec.vital_missing[done].sum()), 2),
            "vital_need_kwh": round(float(rec.vital_need[done].sum()), 2),
            "cfp": model.transformer_agent.cfp_count,
            "moved_kwh": round(model.flexibility_kwh, 1),
        },
        "bubbles": _bubbles(model, t),
        "events": model.events.since(t),
        "messages_now": int(rec.messages[t]),
    }
    if model.community_battery:
        f = model.community_battery.flows
        result["community"] = {
            "soc": round(model.community_battery.battery.soc, 3),
            "charging": round((f.charge - f.discharge) / dt, 2),
        }
    return result


def _flows(model: NeighborhoodEngine) -> list[dict]:
    """Flux entre bâtiments, regroupés par couple (vendeur, acheteur)."""
    dt, pairs = model.clock.dt_h, {}
    for trade in model.trades:
        kind = "solidaire" if trade.solidarity else "p2p"
        if model.community_battery and model.community_battery.id in (trade.seller, trade.buyer):
            kind = (
                "solidaire" if trade.solidarity and trade.seller == model.community_battery.id else "batterie"
            )
        key = (trade.seller, trade.buyer, kind)
        pairs[key] = pairs.get(key, 0.0) + trade.delivered_kwh / dt
    flows = [
        {"from": a, "to": b, "kind": kind, "kw": round(kw, 2)}
        for (a, b, kind), kw in pairs.items()
        if kw > FLOW_MIN_KW
    ]
    return sorted(flows, key=lambda f: -f["kw"])


def _facts(model: NeighborhoodEngine, shared_kwh: float, overload_h: float) -> dict[str, float]:
    """Faits mesurés qui valident les missions du tutoriel (configs/tutorial.yaml, A4)."""
    return {
        "surcharge_h": round(overload_h, 2),
        "echange_kwh": round(shared_kwh, 1),
        "ecartes": sum(house in model.cheaters for house in model.trust.first_exclusion),
        "releves": len(model.takeovers),
        "marche_ouvert": int(model.market.alive and model.settings.market.mechanism == "enchere"),
        "organisation_partage": int(model.settings.market.mechanism != "aucun"),
        "fin": int(model.t >= model.total_steps),
    }


def _bubbles(model: NeighborhoodEngine, t: int) -> dict[str, str]:
    """Négociation de flexibilité en cours (P3) : dernier performatif envoyé par chaque agent."""
    bubbles: dict[str, str] = {}
    for message in reversed(model.bus.history):
        if message.step < t:
            break
        if message.ontology == Ontology.FLEXIBILITY and message.performative != Performative.INFORM:
            service = (
                message.sender == model.transformer_agent.id
            )  # son adresse change s'il est remplacé (A10)
            bubbles.setdefault("transformateur" if service else message.sender, str(message.performative))
    if "transformateur" in bubbles:
        bubbles["transformateur"] = "CFP"
    return bubbles


def _forecast(model: NeighborhoodEngine, t: int) -> list[float]:
    """Prévision de l'agent transformateur pour la suite de la journée (C5, C6)."""
    if model.settings.flexibility.strategy != "coordonne":
        return []
    return _round(model.transformer_agent.forecast()[t + 1 :], 2)


def market_view(model: NeighborhoodEngine) -> dict:
    """Carnet d'ordres du pas : deux escaliers, offre et demande."""
    board = model.market.board
    sales = sorted((o for o in board if o.side == "vente"), key=lambda o: o.limit_price)
    bids = sorted((o for o in board if o.side == "achat"), key=lambda o: -o.limit_price)
    line = lambda orders: [  # noqa: E731
        {
            "agent": model.label_of(o.agent),
            "kwh": round(o.kwh, 3),
            "price": round(o.limit_price, 3),
            "purpose": o.purpose,
        }
        for o in orders
    ]
    clearing = model.clearing
    return {
        "sales": line(sales),
        "bids": line(bids),
        "price": round(clearing.price, 3) if clearing.price is not None else None,
        "traded_kwh": round(clearing.traded_kwh, 2),
    }


def message_view(model: NeighborhoodEngine, agent: str | None = None, limit: int = 60) -> list[dict]:
    """Derniers messages FIPA-ACL du pas (ou d'un agent)."""
    rows = []
    for m in reversed(model.bus.history):
        if agent is None and m.step < model.t - 1:
            break
        if agent in (None, m.sender, m.receiver):
            rows.append(
                {
                    "step": m.step,
                    "time": model.clock.label(m.step),
                    "performative": str(m.performative),
                    "sender": model.label_of(m.sender),
                    "receiver": model.label_of(m.receiver),
                    "ontology": str(m.ontology),
                    "content": _summary(m.content),
                }
            )
        if len(rows) >= limit:
            break
    return rows


def _summary(content: dict) -> str:
    """Contenu d'un message, en une ligne courte."""
    parts = []
    for key, value in content.items():
        if isinstance(value, float):
            value = round(value, 3)
        elif isinstance(value, (list, tuple)):
            value = f"[{len(value)}]"
        parts.append(f"{key} = {value}")
    return ", ".join(parts)[:120]


def house_card(model: NeighborhoodEngine, agent_id: str) -> dict | None:
    """Fiche d'une maison : sa journée, ses appareils, ses échanges et son explication."""
    house = next((h for h in model.buildings if h.id == agent_id), None)
    if house is None:
        return None
    rec, i, done, dt = model.recorder, house.index, slice(0, model.t), model.clock.dt_h
    spec = house.spec
    tasks = [
        {
            "label": t.label,
            "kw": t.power_kw,
            "plan": [s for s in t.plan if s < model.total_steps],
            "done": t.finished,
            "reason": t.reason,
            "deadline": min(t.deadline, model.total_steps) - 1,
        }
        for t in [*house.completed, *house.tasks]
    ]
    trades = [x for x in rec.trades if agent_id in (x.seller, x.buyer)]
    recent = [
        {
            "time": model.clock.label(x.step),
            "sale": x.seller == agent_id,
            "with": model.label_of(x.buyer if x.seller == agent_id else x.seller),
            "kwh": round(x.kwh, 2),
            "price": round(x.price, 2),
            "kind": x.kind,
        }
        for x in reversed(trades[-8:])
    ]
    return {
        "id": house.id,
        "label": house.label,
        "agent": type(house).__name__,
        "income": spec.income,
        "priority": spec.income == "modeste",
        "pv_kwp": round(spec.pv_kwp, 1),
        "battery_kwh": round(house.battery.capacity_kwh, 1) if house.battery else 0,
        "pv": _round(rec.flows["pv"][done, i] / dt, 2),
        "load": _round(rec.flows["load"][done, i] / dt, 2),
        "soc": _round(rec.soc[done, i], 3) if house.battery else [],
        "tasks": tasks,
        "trades": recent,
        "sold_kwh": round(sum(x.kwh for x in trades if x.seller == agent_id), 1),
        "bought_kwh": round(sum(x.kwh for x in trades if x.buyer == agent_id), 1),
        "bill": round(house.ledger.bill, 2),
        "reputation": round(model.trust.score(house.id), 2),
        "explanation": house.explain(model.ctx) if model.t else "",
        "messages": message_view(model, agent_id, 14),
    }


def _round(values: np.ndarray, digits: int) -> list[float]:
    return [round(float(v), digits) for v in values]
