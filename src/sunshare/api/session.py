"""Session : une simulation pilotée en direct par l'interface (F14).

Idée clé : la simulation est DÉTERMINISTE (même graine = même journée) et très rapide. Pour « injecter
des tricheurs » ou « régler l'adhésion » en cours de journée, on rejoue donc la journée avec le nouveau
réglage jusqu'à l'heure affichée : l'écran reste cohérent, et l'on peut revenir en arrière.
"""

from __future__ import annotations

import math
from typing import Any

from sunshare.api.snapshot import describe, house_card, market_view, message_view, snapshot
from sunshare.core.config import deep_merge, load_settings
from sunshare.core.engine import NeighborhoodEngine

PANELS = {"market", "messages"}


def build(
    configuration: str, scenario: str, neighborhood: str, overrides: dict[str, Any]
) -> NeighborhoodEngine:
    """Construit un quartier sans le simuler."""
    return NeighborhoodEngine(load_settings(configuration, scenario, neighborhood, overrides))


class Session:
    """Quartier affiché, quartier de référence (pointillés) et, en écran partagé, second quartier."""

    def __init__(self) -> None:
        self.request: dict[str, Any] = {}
        self.model: NeighborhoodEngine | None = None
        self.other: NeighborhoodEngine | None = None
        self.interventions: list[tuple[int, str, Any]] = []  # actions en direct, rejouées si besoin
        self.selected: str | None = None
        self.panels: set[str] = set()

    # --- Démarrage ------------------------------------------------------------------------------------

    def start(
        self, configuration: str = "C6", scenario: str = "histoire_soutenance", neighborhood: str = "petit",
        seed: int = 1, reference: str = "C1", overrides: dict | None = None, compare: str | None = None,
        alone: bool = False,
    ) -> dict:  # fmt: skip
        """Prépare une nouvelle journée et renvoie sa description."""
        self.request = {
            "configuration": configuration, "scenario": scenario, "neighborhood": neighborhood,
            "seed": seed, "reference": reference, "overrides": overrides or {}, "compare": compare,
            "alone": alone,  # en écran partagé, les réglages ne touchent que le premier quartier
        }  # fmt: skip
        self.interventions = []
        return self._rebuild()

    def _rebuild(self) -> dict:
        r = self.request
        overrides = deep_merge({"simulation": {"seed": r["seed"]}}, r["overrides"])
        self.model = build(r["configuration"], r["scenario"], r["neighborhood"], overrides)
        # La référence vit la même météo et les mêmes habitudes, sans les perturbations de l'acte.
        plain = {"simulation": {"seed": r["seed"]}}
        twin = build(r["reference"], r["scenario"], r["neighborhood"], plain).run()
        beside = plain if r["alone"] else overrides
        self.other = build(r["compare"], r["scenario"], r["neighborhood"], beside) if r["compare"] else None
        result = {"type": "init", "request": r, **describe(self.model, twin)}
        if self.other:
            result["other"] = describe(self.other, twin)
        return result

    # --- Déroulement -----------------------------------------------------------------------------------

    @property
    def finished(self) -> bool:
        return self.model is None or self.model.t >= self.model.total_steps

    def advance(self) -> None:
        """Joue un pas, avec les interventions prévues à ce moment."""
        for when, action, value in self.interventions:
            if when == self.model.t:
                self._apply(action, value)
        self.model.step()
        if self.other:
            self.other.step()

    def step(self) -> dict:
        """Avance d'un pas et renvoie l'état à afficher."""
        self.advance()
        return self.view()

    def view(self) -> dict:
        """État courant, avec les seuls compléments demandés par l'écran (fiche, panneaux ouverts)."""
        result = {"type": "step", **snapshot(self.model)}
        if self.other:
            result["other"] = snapshot(self.other)
        if self.selected:
            result["card"] = house_card(self.model, self.selected)
        if "market" in self.panels:
            result["market"] = market_view(self.model)
        if "messages" in self.panels:
            result["acl"] = message_view(self.model)
        return result

    def step_of_hour(self, hour: float) -> int:
        """Pas correspondant à une heure de la journée AFFICHÉE (le dernier pas joué est t - 1)."""
        clock = self.model.clock
        return clock.day(max(0, self.model.t - 1)) * clock.steps_per_day + clock.slot_of_hour(hour)

    def goto(self, hour: float | None = None, event: str | None = None) -> dict:
        """Avance rapide (ou retour) jusqu'à une heure de la journée affichée, ou jusqu'au premier appel à flexibilité."""
        if event == "cfp":
            self._rebuild()
            while not self.finished and self.model.transformer_agent.cfp_count == 0:
                self.advance()
            return self.view()
        target = self.step_of_hour(hour)
        if target < self.model.t - 1:
            self._rebuild()  # retour en arrière : même simulation, rejouée depuis le début
        while self.model.t <= target and not self.finished:
            self.advance()
        return self.view()

    def adjust(self, overrides: dict) -> dict:
        """Change un réglage et rejoue la journée jusqu'à l'heure affichée."""
        now = self.model.t
        self.request["overrides"] = deep_merge(self.request["overrides"], overrides)
        init = self._rebuild()
        while self.model.t < now:
            self.advance()
        return init

    # --- Interventions en direct ---------------------------------------------------------------------------

    def intervene(self, action: str, value: Any = None) -> None:
        """Blackout (`value` : durée en heures), panne du serveur ou du nœud le plus chargé, dès le prochain pas."""
        if action == "blackout":
            value = self.model.settings.blackout.duration_h if value is None else float(value)
            if not math.isfinite(value) or value < self.model.clock.dt_h:
                raise ValueError(f"un blackout dure au moins {self.model.clock.step_minutes} minutes")
        elif action not in ("fail_aggregator", "fail_busiest"):
            raise ValueError(f"intervention inconnue « {action} »")
        self.interventions.append((self.model.t, action, value))

    def _apply(self, action: str, value: Any) -> None:
        for model in filter(None, (self.model, self.other)):
            if action == "blackout":
                model.start_blackout(value)
            elif action == "fail_aggregator":
                model.fail_aggregator()
            elif action == "fail_busiest":
                model.fail_busiest()
