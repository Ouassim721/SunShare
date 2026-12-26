"""Vrais foyers de Londres : préparation, extrait et carnet (A16)."""

from __future__ import annotations

import json
import zipfile

import numpy as np
import pandas as pd
import pytest

from sunshare.core.config import DATA_DIR, ROOT
from sunshare.experiments.household_data import describe_group, difference, place_houses, shapes
from sunshare.learning.forecasting.dataset import build_london_dataset

EXTRACT = DATA_DIR / "processed" / "londres_foyers.npz"
from test_prepare_data import tool  # noqa: E402, F401 (préparation dans un dossier temporaire)


def test_the_extract_is_small_complete_and_anonymous():
    with np.load(EXTRACT) as data:
        assert data["kw"].shape == (115, 31 * 48) and not np.isnan(data["kw"]).any()
        assert not any("MAC" in str(data[name]) for name in data.files)
    assert sum(p.stat().st_size for p in EXTRACT.parent.glob("londres_*.npz")) < 1_500_000


def test_districts_share_no_house_and_no_future():
    names = [h.name for draw in range(5) for h in build_london_dataset(draw)]
    assert len(set(names)) == len(names) == 115
    house = build_london_dataset(0)[0]
    assert house.origins["train"].max() + 96 <= house.origins["validation"].min()
    assert house.origins["validation"].max() + 96 <= house.origins["test"].min()


def test_real_houses_differ_more_than_simulated_ones():
    assert difference(place_houses(1)) > 1.1 * difference(place_houses(0))


def test_groups_compare_habits_not_sizes():
    day = np.random.default_rng(0).random((1, 2, 48))
    assert shapes(day) == pytest.approx(shapes(7 * day))
    night = np.concatenate([np.full(14, 3.0), np.full(34, 0.2), np.ones(48)])
    assert describe_group(night) == "Surtout la nuit"


def test_preparation_sorts_out_bad_meters(tool, monkeypatch, tmp_path):  # noqa: F811
    """Un faux fichier : foyers bons, troué, vide et invraisemblable ; heure de Londres et début de demi-heure."""
    ends = pd.date_range("2013-08-25 00:30", "2013-10-10", freq="30min")
    hours = (ends - pd.Timedelta(minutes=30)).tz_localize("UTC").tz_convert("Europe/London")
    good = np.where(hours.hour == 20, 1.0, 0.1)
    table = pd.DataFrame({"DateTime": ends.strftime("%Y-%m-%d %H:%M:%S.0000000"), "MAC1": good, "MAC2": 2 * good,
                          "MAC3": good, "MAC4": 0.0, "MAC5": 50 * good})  # fmt: skip
    table.loc[:200, "MAC3"] = np.nan
    source = tmp_path / "raw" / "londres" / "LCL_2013_kWh.csv.zip"
    source.parent.mkdir(parents=True)
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("LCL_2013.csv", table.to_csv(index=False))
    monkeypatch.setattr(tool, "LONDON_HOMES", 2)
    (tmp_path / "processed").mkdir()
    everyone, extract = tool.prepare_london()
    with np.load(everyone) as data:
        quality = json.loads(str(data["qualite"]))
        assert quality["gardés"] == 2 and sum(quality.values()) == 2 * quality["foyers"]
        assert data["kw"][0, 0].argmax() == 40 and data["kw"][0, 0].max() == pytest.approx(2.0)  # 20 h, en kW
    with np.load(extract) as data:
        assert data["kw"].shape == (2, 31 * 48) and data["premier_jour"] == 0
        assert (data["kw"][0, :48].argmax() + 14) % 48 == 40  # la journée commence à 7 h


def test_the_notebook_runs(monkeypatch):
    plt = pytest.importorskip("matplotlib.pyplot")
    plt.switch_backend("Agg")
    cells = json.loads((ROOT / "notebooks" / "exploration.ipynb").read_text(encoding="utf-8"))["cells"]
    space: dict = {}
    for cell in cells:
        if cell["cell_type"] == "code":
            exec(cell["source"] if isinstance(cell["source"], str) else "".join(cell["source"]), space)
    plt.close("all")
    assert space["night"].sum() == 53
