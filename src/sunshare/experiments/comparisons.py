"""Comparaisons appariées de la campagne : écart, intervalle, test et verdict (§9.2 ; A12).

    python -m sunshare.experiments.comparisons    ->  experiments/results/campaign/comparaisons.json

Les familles de tests sont décrites dans configs/experiments/comparaisons.yaml. Une ligne défavorable à
SunShare est publiée comme les autres.
"""

from __future__ import annotations

import json
import math

from sunshare.experiments.objectives import CAMPAIGN, Campaign
from sunshare.experiments.statistics import compare, correct_family, mean_interval, rules


def _number(value: float, digits: int = 4) -> float | None:
    """Arrondi pour le JSON, qui ne connaît ni l'infini ni « non mesuré »."""
    return round(value, digits) if math.isfinite(value) else None


def family_lines(campaign: Campaign, name: str) -> list[dict]:
    """Toutes les comparaisons d'une famille, corrigées ensemble."""
    family, indicators = rules()["familles"][name], rules()["indicateurs"]
    scenarios = campaign.scenarios(family["experience"])
    keys = [(s, a, b, k) for s in scenarios for a, b in family["paires"] for k in family["indicateurs"]]
    values = {
        key: tuple(campaign.series(family["experience"], key[0], variant, key[3]) for variant in key[1:3])
        for key in keys
    }
    results = correct_family({"|".join(key): compare(*values[key]) for key in keys})
    lines = []
    for key in keys:
        (scenario, judged, other, indicator), result = key, results["|".join(key)]
        low_is_better = indicators[indicator]["sens"] == "bas"
        line = {
            "famille": name,
            "scenario": scenario,
            "variante": judged,
            "contre": other,
            "indicateur": indicator,
        }
        for label, series in zip(("variante", "contre"), values[key], strict=True):
            low, high = mean_interval(series.to_numpy(float))
            line |= {f"moyenne_{label}": _number(float(series.mean())),
                     f"intervalle_{label}": [_number(float(low)), _number(float(high))]}  # fmt: skip
        lines.append(line | {
            "ecart": _number(result.mean), "intervalle": [_number(result.low), _number(result.high)],
            "p": _number(result.p, 6), "p_holm": _number(result.p_holm, 6),
            "effet": _number(result.effect, 2), "effet_rang": _number(result.rank_effect, 2),
            "gagnes": result.below if low_is_better else result.above, "tirages": result.pairs,
            "verdict": result.verdict(low_is_better),
        })  # fmt: skip
    return lines


def main() -> None:
    campaign = Campaign()
    lines = [line for name in rules()["familles"] for line in family_lines(campaign, name)]
    facts = {"confiance": rules()["confiance"], "seuil": rules()["seuil"], "lignes": lines}
    (CAMPAIGN / "comparaisons.json").write_text(
        json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    for x in lines:
        low, high = x["intervalle"]
        print(f"{x['famille']:<28}{x['scenario'][:14]:<15}{x['variante']} / {x['contre']} : {x['indicateur']} "
              f"{x['ecart']:+.2f} [{low:.2f} ; {high:.2f}] p={x['p_holm']:.4f} {x['verdict']}")  # fmt: skip


if __name__ == "__main__":
    main()
