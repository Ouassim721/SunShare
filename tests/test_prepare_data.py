"""Téléchargement des données : une réponse invalide n'entre jamais dans le cache (sans Internet)."""

from __future__ import annotations

import importlib.util
import json
import sys
import zipfile
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "prepare_data.py"
MAINTENANCE = "<html><body>Service en maintenance</body></html>"


@pytest.fixture
def tool(tmp_path, monkeypatch):
    """Le script, avec ses dossiers déplacés : les vraies données ne sont jamais touchées."""
    spec = importlib.util.spec_from_file_location("prepare_data", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in ("RAW", "PROCESSED"):
        monkeypatch.setattr(module, name, tmp_path / name.lower())
    monkeypatch.setattr(sys, "argv", ["prepare_data.py"])
    return module


def page(tmp_path: Path, name: str, content: str) -> str:
    """Adresse locale (file://) qui joue le rôle du serveur."""
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return path.as_uri()


def pvgis_year(hours: int = 8760) -> str:
    row = {"time(UTC)": "20190101:0000", "G(h)": 0.0, "T2m": 12.0, "WS10m": 3.0}
    return json.dumps({"outputs": {"tmy_hourly": [row] * hours}})


@pytest.mark.parametrize("answer", [MAINTENANCE, "", "[]", '{"outputs": {}}', pvgis_year(hours=100)])
def test_invalid_answer_never_enters_the_cache(tool, tmp_path, answer):
    target = tmp_path / "raw" / "meteo.json"
    with pytest.raises(tool.DownloadError, match="contenu inattendu"):
        tool.download([page(tmp_path, "reponse", answer)], target, tool.check_weather)
    assert list(target.parent.iterdir()) == []  # ni fichier invalide, ni fichier provisoire


def test_invalid_cache_is_downloaded_again(tool, tmp_path):
    """Un cache abîmé par une ancienne version du script se répare tout seul, sans --force."""
    target = tmp_path / "meteo.json"
    target.write_text(MAINTENANCE, encoding="utf-8")
    tool.download([page(tmp_path, "bon", pvgis_year())], target, tool.check_weather)
    tool.check_weather(target)


def test_second_address_is_used_and_force_refreshes(tool, tmp_path):
    target = tmp_path / "meteo.json"
    urls = [page(tmp_path, "panne", MAINTENANCE), page(tmp_path, "bon", pvgis_year())]
    tool.download(urls, target, tool.check_weather)
    before = target.read_text(encoding="utf-8")
    newer = page(tmp_path, "neuf", pvgis_year().replace("12.0", "15.0"))
    tool.download([newer], target, tool.check_weather)
    assert target.read_text(encoding="utf-8") == before  # cache valide : pas de téléchargement
    tool.download([newer], target, tool.check_weather, force=True)
    assert "15.0" in target.read_text(encoding="utf-8")
    with pytest.raises(tool.DownloadError):
        tool.download(urls[:1], target, tool.check_weather, force=True)
    assert "15.0" in target.read_text(encoding="utf-8")  # un échec garde la version correcte


def test_archive_without_measurements_is_refused(tool, tmp_path):
    archive = tmp_path / "autre.zip"
    with zipfile.ZipFile(archive, "w") as file:
        file.writestr("lisez-moi.txt", "rien")
    with pytest.raises(tool.DownloadError, match="contenu inattendu"):
        tool.download([archive.as_uri()], tmp_path / "raw" / "uci.zip", tool.check_loads)


def test_failure_keeps_prepared_files_and_is_reported(tool, tmp_path, monkeypatch, capsys):
    """Service fermé : code d'erreur, message exact, et les données déjà préparées ne bougent pas."""
    monkeypatch.setattr(tool, "PVGIS_URL", page(tmp_path, "pvgis", MAINTENANCE))
    monkeypatch.setattr(tool, "UCI_URLS", [page(tmp_path, "uci", MAINTENANCE)])
    assert tool.main() == 1
    assert "données synthétiques" in capsys.readouterr().err
    weather = tool.PROCESSED / "tmy_safi.csv"
    weather.write_text("ancienne version", encoding="utf-8")
    (tool.PROCESSED / "uci_base_15min.npz").write_bytes(b"x")
    assert tool.main() == 0
    assert "déjà présent" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["prepare_data.py", "--force"])
    assert tool.main() == 1
    assert "est conservée" in capsys.readouterr().err
    assert weather.read_text(encoding="utf-8") == "ancienne version"


def test_weather_is_converted(tool, tmp_path, monkeypatch):
    monkeypatch.setattr(tool, "PVGIS_URL", page(tmp_path, "pvgis", pvgis_year()))
    tool.PROCESSED.mkdir()
    lines = tool.prepare_weather().read_text(encoding="utf-8").splitlines()
    assert lines[0] == "month,day,hour_utc,ghi,temp,wind"
    assert len(lines) == 8761
