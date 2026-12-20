"""Comparaison honnête des prévisions : naïf, GBM, LSTM, local, centralisé, fédéré (F8 ; D5).

    python -m sunshare.learning.forecasting.evaluate

Écrit experiments/results/forecasting/{scores.csv, rounds.csv, privacy.json} et le modèle fédéré
models/federated_forecaster.npz utilisé par la configuration C6.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable

import numpy as np
import pandas as pd

from sunshare.core.config import MODELS_DIR, RESULTS_DIR
from sunshare.learning.federated.parameter_server import run_federated
from sunshare.learning.forecasting.baselines import weekly_mean, yesterday
from sunshare.learning.forecasting.dataset import HouseData, build_federated_dataset, pool
from sunshare.learning.forecasting.network import NumpyForecastNet, weights_bytes

EPOCHS_CENTRAL, EPOCHS_LOCAL = 5, 2  # les meilleurs sur la période de VALIDATION (testés : 2, 5, 12)


def score(
    houses: list[HouseData], predict: Callable[[HouseData, int], np.ndarray], part: str = "test"
) -> dict:
    """MAE et RMSE moyennes des maisons, en kW et en % de la consommation moyenne."""
    rows = []
    for rank, house in enumerate(houses):
        scale = house.scale[part][:, None]
        error = (predict(house, rank) - house.targets[part]) * scale
        mean_load = float((house.targets[part][:, 1:] * scale).mean())
        rows.append(
            {
                "mae_15min_kw": np.abs(error[:, 0]).mean(),
                "rmse_15min_kw": np.sqrt((error[:, 0] ** 2).mean()),
                "mae_24h_kw": np.abs(error[:, 1:]).mean(),
                "rmse_24h_kw": np.sqrt((error[:, 1:] ** 2).mean()),
                "mae_24h_pct": 100 * np.abs(error[:, 1:]).mean() / mean_load,
                "mae_15min_pct": 100 * np.abs(error[:, 0]).mean() / mean_load,
            }
        )
    return {k: float(np.mean([r[k] for r in rows])) for k in rows[0]}


def train_net(inputs: np.ndarray, targets: np.ndarray, epochs: int) -> NumpyForecastNet:
    """Entraîne le petit réseau sur un jeu de données (d'une maison, ou de toutes)."""
    net = NumpyForecastNet()
    net.train(inputs, targets, epochs, np.random.default_rng(0))
    return net


def main(rounds: int = 20) -> pd.DataFrame:
    """Entraîne et compare toutes les approches sur les mêmes données."""
    from sunshare.learning.forecasting.gbm import CentralGBM
    from sunshare.learning.forecasting.lstm import CentralLSTM

    houses = build_federated_dataset()
    raw = sum(h.raw_bytes for h in houses)
    x, y = pool(houses, "train")
    print(f"{len(houses)} maisons, {len(x)} exemples d'entraînement")
    results: list[dict] = []

    def add(name: str, kind: str, shared: int, predict, seconds: float) -> None:
        line = {"methode": name, "apprentissage": kind, "octets_bruts": shared, "duree_s": round(seconds, 1)}
        results.append(line | score(houses, predict))
        last = results[-1]
        print(
            f"{name:28} MAE 24 h = {last['mae_24h_pct']:.1f} %   MAE 15 min = {last['mae_15min_pct']:.1f} %"
        )

    add("Naïf (hier)", "aucun", 0, lambda h, r: yesterday(h.inputs["test"]), 0)
    add("Naïf (semaine)", "aucun", 0, lambda h, r: weekly_mean(h.inputs["test"]), 0)

    start = time.perf_counter()
    local = [train_net(h.inputs["train"], h.targets["train"], EPOCHS_LOCAL) for h in houses]
    seconds = time.perf_counter() - start
    add("Réseau local", "local", 0, lambda h, r: local[r].predict(h.inputs["test"]), seconds)

    start = time.perf_counter()
    central = train_net(x, y, EPOCHS_CENTRAL)
    seconds = time.perf_counter() - start
    add("Réseau centralisé", "centralisé", raw, lambda h, r: central.predict(h.inputs["test"]), seconds)

    runs = run_federated(houses, rounds, ("sync", "async"))
    for mode, label in (("sync", "Réseau fédéré (synchrone)"), ("async", "Réseau fédéré (asynchrone)")):
        net = NumpyForecastNet()
        net.weights = runs[mode].weights
        add(label, "fédéré", 0, lambda h, r, net=net: net.predict(h.inputs["test"]), runs[mode].seconds)
        if mode == "sync":
            net.save(MODELS_DIR / "federated_forecaster.npz")

    start = time.perf_counter()
    gbm = CentralGBM().fit(x, y)
    seconds = time.perf_counter() - start
    add("LightGBM centralisé", "centralisé", raw, lambda h, r: gbm.predict(h.inputs["test"]), seconds)
    start = time.perf_counter()
    lstm = CentralLSTM().fit(houses)
    seconds = time.perf_counter() - start
    add("LSTM centralisé", "centralisé", raw, lambda h, r: lstm.predict(h, "test"), seconds)

    folder = RESULTS_DIR / "forecasting"
    folder.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame(results)
    table.to_csv(folder / "scores.csv", index=False)
    curves = pd.concat([pd.DataFrame(run.history).assign(mode=mode) for mode, run in runs.items()])
    curves.to_csv(folder / "rounds.csv", index=False)
    size = weights_bytes(runs["sync"].weights)
    validation = score(houses, lambda h, r: central.predict(h.inputs["validation"]), "validation")
    facts = {
        "maisons": len(houses),
        "tours": rounds,
        "octets_bruts_centralise": raw,
        "octets_bruts_federe": 0,
        "octets_parametres_par_envoi": size,
        "octets_parametres_total": size * 2 * len(houses) * rounds,
        "mae_centralise_validation_pct": validation["mae_24h_pct"],
    }
    (folder / "privacy.json").write_text(json.dumps(facts, indent=2, ensure_ascii=False), encoding="utf-8")
    return table


if __name__ == "__main__":
    main()
