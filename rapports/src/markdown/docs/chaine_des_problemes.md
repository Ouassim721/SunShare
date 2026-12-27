# La chaîne des problèmes, de P1 à P10

> Chaque solution crée un nouveau problème. SunShare les traite un par un, et mesure à chaque fois.

| | Problème | Solution | Indicateur | Sans | Avec | Problème créé |
|---|---|---|---|---|---|---|
{% for p in chaine %}
| **{{ p.code }}** | {{ p.problem }} | {{ p.solution }} | {{ p.indicator }}{% if p.unit %} ({{ p.unit }}){% endif %} | {{ fr(p.before, 2 if p.before < 10 else 0) }} | {{ fr(p.after, 2 if p.after < 10 and p.after > 0 else 0) }} | {{ p.creates or "—" }} |
{% endfor %}

Moyennes de {{ chaine[0].seeds }} tirages (pour P7, chaque tirage dure 10 jours). « Sans » et « avec » désignent le même quartier, sans puis avec la solution.

## Où voir chaque problème

| | Dans la démo | Dans le code | Test |
|---|---|---|---|
| P1 | actes 1 et 2, compteur « Soleil perdu » | `market/double_auction.py` | `test_market.py` |
| P2 | actes 1 et 3, courbe du canard | `coordination/storage_policies.py`, `demand_response.py` | `test_problems.py` |
| P3 | actes 2 et 3, jauge du transformateur | `agents/transformer_agent.py`, `protocols/flexibility_cfp.py` | `test_problems.py` |
| P4 | acte 4, barres de facture et Gini | `solidarity/desk.py`, `metrics/fairness.py` | `test_problems.py` |
| P5 | acte 5, panneau « Apprentissage fédéré » | `learning/federated/` | `test_learning.py` |
| P6 | acte 6, contours rouges | `trust/` | `test_trust.py` |
| P7 | panneau « Politique de batterie » | `learning/rl/` | `test_learning.py` |
| P8 | acte 7, croix des charges vitales | `protocols/islanding.py` | `test_problems.py` |
| P9 | panneau « Messages », chaîne des problèmes | `metrics/grid.py`, `market/` | `test_market.py` |
| P10 | acte 8, « Défiez l'IA » | `agents/human_household.py`, `api/game.py` | `test_api.py` |

## État honnête

- **Résolus** : P1, P2, P3, P5, P6, P8. Deux précisions. P3 : à 63 kW, ce sont surtout les plans coordonnés qui suppriment la surcharge ; l'appel à flexibilité ajoute une marge. P5 : aucune courbe n'est envoyée, mais les ordres du marché d'un foyer sans équipement révèlent sa consommation.
- **Résolus en partie** : P4 (l'effort des foyers modestes baisse partout, mais la baisse de l'indice de Gini n'est établie que dans un des deux quartiers étudiés) et P7 (gain en été, pas en hiver).
- **Mesurés et réduits** : P9 (neuf fois moins de messages avec le carnet commun) et P10 (les agents font jeu égal avec un humain parfait, et mieux qu'un humain réel).

Le détail est dans le rapport « Problèmes et solutions » (`rapports/`).
