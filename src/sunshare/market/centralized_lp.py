"""M1 — Optimiseur centralisé : la référence d'efficacité (P1, P2, P3).

[Cours Architectures — client-serveur] Un serveur reçoit TOUTES les données et calcule la meilleure
répartition de la journée par programmation linéaire (solveur HiGHS de scipy).
Avantage : quasi optimal. Défauts : aucune vie privée (P5) et point unique de défaillance (P8).

Programme linéaire (pas t, batteries b, appareils k ; énergies en kWh) :
    min  somme_t [ tarif_t g_t - rachat_t e_t + pénalité o_t ] + usure x somme_b,t d_bt
    bilan    : g_t - e_t - w_t + somme_b (d_bt - c_bt) - somme_k x_kt = charge_t - soleil_t
    batterie : s_bt = s_b,t-1 + eta c_bt - d_bt / eta
    appareil : somme_t x_kt = énergie_k   (dans sa fenêtre de confort)
    transfo  : g_t - o_t <= capacité        injection : somme_t e_t <= 20 % du soleil
(g achat au réseau, e injection, w perte, o surcharge, c charge, d décharge, s énergie stockée)
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

from sunshare.energy.appliances import FlexibleTask
from sunshare.energy.battery import Battery


@dataclass
class CentralPlan:
    """Plan de la journée imposé par l'agrégateur."""

    charge_kwh: dict[str, np.ndarray] = field(default_factory=dict)  # par batterie et par pas
    discharge_kwh: dict[str, np.ndarray] = field(default_factory=dict)
    task_plans: dict[str, list[int]] = field(default_factory=dict)
    success: bool = True


def solve_day(
    start: int,
    load_kwh: np.ndarray,
    pv_kwh: np.ndarray,
    retail: np.ndarray,
    buyback: np.ndarray,
    batteries: dict[str, Battery],
    tasks: list[FlexibleTask],
    refine: bool = True,
    **limits,
) -> CentralPlan:
    """Planifie la journée en deux temps, car un appareil est allumé ou éteint, jamais « à moitié ».

    1. le LP choisit les créneaux des appareils (puissances fractionnaires), que l'on arrondit ;
    2. créneaux fixés, un second LP recalcule les consignes EXACTES des batteries (inutile avec
       `refine=False`, quand l'appelant les recalcule lui-même après avoir mesuré).
    """
    draft = _solve(start, load_kwh, pv_kwh, retail, buyback, batteries, tasks, **limits)
    if not draft.success or not tasks or not refine:
        return draft
    fixed_load = load_kwh.copy()
    for task in tasks:
        for step in draft.task_plans[task.id]:
            fixed_load[step - start] += task.power_kw * limits["dt_h"]
    plan = _solve(start, fixed_load, pv_kwh, retail, buyback, batteries, [], **limits)
    plan.task_plans = draft.task_plans
    return plan


def _solve(
    start: int,
    load_kwh: np.ndarray,
    pv_kwh: np.ndarray,
    retail: np.ndarray,
    buyback: np.ndarray,
    batteries: dict[str, Battery],
    tasks: list[FlexibleTask],
    capacity_kwh: float,
    export_share: float,
    overload_penalty: float,
    dt_h: float,
    floors: dict[str, float],
    final_kwh: dict[str, float] | None = None,
    export_limit_kwh: float | None = None,
) -> CentralPlan:
    """Un programme linéaire du pas `start` à la fin de la journée (séries = ces pas-là).

    En cours de journée, `final_kwh` donne l'énergie à rendre dans chaque batterie et `export_limit_kwh`
    ce que la loi permet encore d'injecter ; par défaut, on part du début de la journée.
    """
    horizon = len(load_kwh)
    names = list(batteries)
    grid, export, waste, over = (np.arange(horizon) + k * horizon for k in range(4))
    size = 4 * horizon
    charge, discharge, stored = {}, {}, {}
    for name in names:
        charge[name], discharge[name], stored[name] = (
            np.arange(horizon) + size + k * horizon for k in range(3)
        )
        size += 3 * horizon
    windows: list[np.ndarray] = []
    task_vars: list[np.ndarray] = []
    for task in tasks:
        window = np.arange(max(task.earliest - start, 0), min(task.deadline - start, horizon))
        windows.append(window)
        task_vars.append(np.arange(len(window)) + size)
        size += len(window)

    cost = np.zeros(size)
    cost[grid], cost[export], cost[over] = retail, -buyback, overload_penalty
    lower, upper = np.zeros(size), np.full(size, np.inf)

    rows, cols, values, rhs = [], [], [], []

    def add_equation(columns: list[int], coefficients: list[float], right: float) -> None:
        rows.extend([len(rhs)] * len(columns))
        cols.extend(columns)
        values.extend(coefficients)
        rhs.append(right)

    running_at: list[list[int]] = [[] for _ in range(horizon)]
    for window, variables in zip(windows, task_vars, strict=True):
        for t, variable in zip(window, variables, strict=True):
            running_at[t].append(int(variable))
    for t in range(horizon):  # bilan d'énergie du quartier
        columns = [grid[t], export[t], waste[t]] + running_at[t]
        coefficients = [1.0, -1.0, -1.0] + [-1.0] * len(running_at[t])
        for name in names:
            columns += [discharge[name][t], charge[name][t]]
            coefficients += [1.0, -1.0]
        add_equation(columns, coefficients, load_kwh[t] - pv_kwh[t])
    for name, battery in batteries.items():
        eta, c, d, s = battery.one_way_efficiency, charge[name], discharge[name], stored[name]
        for t in range(horizon):
            columns, coefficients = [s[t], c[t], d[t]], [1.0, -eta, 1 / eta]
            if t > 0:
                columns, coefficients = [*columns, s[t - 1]], [*coefficients, -1.0]
            add_equation(columns, coefficients, battery.energy_kwh if t == 0 else 0.0)
        upper[c] = upper[d] = battery.power_kw * dt_h
        lower[s] = min(floors[name] * battery.capacity_kwh, battery.energy_kwh)
        upper[s] = battery.capacity_kwh
        # On rend la batterie comme on l'a trouvée le matin, si le temps qui reste permet de la recharger.
        target = final_kwh[name] if final_kwh else battery.energy_kwh
        reachable = battery.energy_kwh + eta * battery.power_kw * dt_h * horizon * 0.999
        lower[s[-1]] = min(target, reachable, battery.capacity_kwh)
        cost[d] = battery.wear_cost
    for task, variables in zip(tasks, task_vars, strict=True):
        upper[variables] = task.power_kw * dt_h
        add_equation(list(variables), [1.0] * len(variables), task.remaining * task.power_kw * dt_h)
    equalities = coo_matrix((values, (rows, cols)), shape=(len(rhs), size)).tocsr()

    # Inégalités : capacité du transformateur (une par pas), plafond d'injection (une pour la journée).
    cap_rows = np.concatenate([np.arange(horizon), np.arange(horizon), np.full(horizon, horizon)])
    cap_cols = np.concatenate([grid, over, export])
    cap_vals = np.concatenate([np.ones(horizon), -np.ones(horizon), np.ones(horizon)])
    limits = coo_matrix((cap_vals, (cap_rows, cap_cols)), shape=(horizon + 1, size)).tocsr()
    allowed = export_share * pv_kwh.sum() if export_limit_kwh is None else export_limit_kwh
    limit_rhs = np.concatenate([np.full(horizon, capacity_kwh), [allowed]])

    solution = linprog(
        cost, A_ub=limits, b_ub=limit_rhs, A_eq=equalities, b_eq=np.array(rhs),
        bounds=np.column_stack([lower, upper]), method="highs",
    )  # fmt: skip
    if not solution.success:
        return CentralPlan(success=False)
    x = solution.x
    plan = CentralPlan()
    for name in names:
        plan.charge_kwh[name], plan.discharge_kwh[name] = x[charge[name]], x[discharge[name]]
    for task, window, variables in zip(tasks, windows, task_vars, strict=True):
        plan.task_plans[task.id] = _round_task(task, start + window, x[variables])
    return plan


def _round_task(task: FlexibleTask, steps: np.ndarray, energy: np.ndarray) -> list[int]:
    """Le LP autorise une puissance partielle ; un appareil est allumé ou éteint : on arrondit."""
    need = task.remaining
    if task.interruptible:
        chosen = np.argsort(-energy, kind="stable")[:need]
        return sorted(int(steps[i]) for i in chosen)
    score = np.convolve(energy, np.ones(need), mode="valid")
    best = int(np.argmax(score))
    return [int(s) for s in steps[best : best + need]]
