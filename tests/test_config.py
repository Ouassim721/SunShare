"""Configuration : tout ce qui est fourni est valide, toute faute de frappe est refusée au chargement."""

from __future__ import annotations

from typing import get_args

import pytest
import yaml
from pydantic import ValidationError

from sunshare.core import config
from sunshare.core.config import CONFIG_DIR, available, load_settings
from sunshare.core.engine import MARKETS
from sunshare.energy.solar import SEASON_MONTHS
from sunshare.solidarity.desk import MECHANISMS


@pytest.mark.parametrize(
    ("section", "key", "typo"),
    [
        ("flexibility", "strategy", "coordonnee"),
        ("storage", "policy", "B4"),
        ("forecasting", "method", "federee"),
        ("market", "mechanism", "enchères"),
        ("solidarity", "mechanism", "dons"),
        ("weather", "season", "été"),
        ("weather", "sky", "couvert"),
        ("cheaters", "kinds", ["faux_surplu"]),
        ("neighborhood", "buildings", {"maisons": 3}),
        ("neighborhood", "income_shares", {"riche": 0.1}),
    ],
)
def test_unknown_value_is_refused(section, key, typo):
    """Le message nomme le réglage fautif et donne les valeurs permises."""
    with pytest.raises(ValidationError) as error:
        load_settings("C5", overrides={section: {key: typo}})
    assert f"{section}.{key}" in str(error.value)
    assert "Input should be" in str(error.value)


@pytest.mark.parametrize("name", ["inexistant", "../default", "../scenarios/tricheurs", ""])
def test_only_catalogue_names_are_read(name):
    """Un nom n'est jamais un chemin : on ne sort pas du dossier des configurations."""
    for arguments in ({"configuration": name}, {"scenario": name}, {"neighborhood": name}):
        with pytest.raises(ValueError, match="nom inconnu"):
            load_settings(**arguments)


@pytest.mark.parametrize("configuration", available("configurations"))
def test_every_provided_file_is_valid(configuration):
    for scenario in available("scenarios"):
        load_settings(configuration, scenario)
    for neighborhood in available("neighborhoods"):
        load_settings(configuration, neighborhood=neighborhood)


def test_every_campaign_variant_is_valid():
    """Les surcharges des expériences sont vérifiées ici, pas après dix minutes de calcul."""
    campaign = yaml.safe_load((CONFIG_DIR / "experiments" / "campagne.yaml").read_text(encoding="utf-8"))
    checked = 0

    def visit(node) -> None:
        nonlocal checked
        if isinstance(node, dict) and "configuration" in node:
            overrides = {k: v for k, v in node.items() if k in config.Settings.model_fields}
            overrides.pop("configuration")
            load_settings(node["configuration"], overrides=overrides)
            checked += 1
        elif isinstance(node, dict):
            for value in node.values():
                visit(value)

    visit(campaign)
    assert checked > 20


def test_allowed_values_match_the_code():
    """Un mécanisme ajouté au code doit l'être au schéma, et inversement."""
    assert set(get_args(config.MarketMechanism)) == {*MARKETS, "centralise"}  # M1 : l'agrégateur
    assert set(get_args(config.SolidarityMechanism)) == set(MECHANISMS)
    assert set(get_args(config.Season)) == set(SEASON_MONTHS)
