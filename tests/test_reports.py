"""Rapports : relancer la commande sans rien changer ne modifie aucun fichier."""

from __future__ import annotations

import importlib.util
import time
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "make_report.py"


@pytest.fixture(scope="module")
def tool():
    pytest.importorskip("typst")
    spec = importlib.util.spec_from_file_location("make_report", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_file_is_written_only_when_its_content_changes(tool, tmp_path):
    page = tmp_path / "page.md"
    tool.save(page, b"a\nb\n")
    assert page.read_bytes() == b"a\nb\n"
    page.write_bytes(b"a\r\nb\r\n")  # version extraite par git sous Windows
    tool.save(page, b"a\nb\n")
    assert page.read_bytes() == b"a\r\nb\r\n"
    tool.save(page, b"a\nc\n")
    assert page.read_bytes() == b"a\nc\n"
    pdf = tmp_path / "rapport.pdf"  # dans un PDF, chaque octet compte
    pdf.write_bytes(b"x\r\n")
    tool.save(pdf, b"x\n")
    assert pdf.read_bytes() == b"x\n"


def test_the_same_report_gives_the_same_pdf(tool, tmp_path, monkeypatch):
    """Deux fabrications à des heures différentes donnent le même fichier."""
    monkeypatch.setattr(tool, "ROOT", tmp_path)
    monkeypatch.setattr(tool, "OUTPUT", tmp_path)
    source = tmp_path / "essai.md"
    source.write_text(
        "---\ntitle: Essai\nsubtitle: Test\ndate: 2026-12-20\n---\nBonjour {{ nom }}.\n", encoding="utf-8"
    )
    first = tool.build(source, {"nom": "Safi"})
    content = first.read_bytes()
    assert first.name == "2026-12-20_essai.pdf" and content.startswith(b"%PDF")
    first.unlink()
    time.sleep(1.1)
    assert tool.build(source, {"nom": "Safi"}).read_bytes() == content
    assert tool.build(source, {"nom": "Marrakech"}).read_bytes() != content
