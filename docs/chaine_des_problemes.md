<!-- Généré par « make report » depuis rapports/src/markdown/docs/chaine_des_problemes.md : modifier ce dernier. -->
# La chaîne des problèmes, de P1 à P10

> Chaque solution crée un nouveau problème. SunShare les traite un par un, et mesure à chaque fois.

| | Problème | Solution | Indicateur | Sans | Avec | Problème créé |
|---|---|---|---|---|---|---|
| **P1** | Surplus solaire perdu à midi | Marché entre voisins et batteries | Énergie perdue (kWh/j) | 167 | 0,08 | Le soir reste à couvrir |
| **P2** | Pointe du soir | Batteries et usages décalés | Pointe du soir (kW) | 54 | 2,68 | Tout le monde réagit en même temps |
| **P3** | Effet rebond à 22 h | Plans coordonnés et appel à flexibilité | Surcharge (h/j) | 1,13 | 0 | Le marché profite aux mieux équipés |
| **P4** | Inégalité énergétique | Dons, prix social, batterie commune | Gini de l'effort | 0,29 | 0,16 | Prévoir exige des données intimes |
| **P5** | Vie privée | Apprentissage fédéré | Données brutes sorties (Ko/j) | 64 | 0 | Un marché ouvert attire des tricheurs |
| **P6** | Triche | Compteurs, réputation, exclusion | Pertes des voisins (DH/j) | 31 | 0 | Les batteries travaillent beaucoup |
| **P7** | Usure des batteries | Politique apprise (MDP, Q-Learning) | Usure (DH/j) | 41 | 36 | Et si le réseau tombe ? |
| **P8** | Panne du réseau | Micro-réseau en pair à pair | Besoins vitaux servis (%) | 5,60 | 100 | Beaucoup de messages |
| **P9** | Coût de la communication | Carnet d'ordres commun | Messages par quart d'heure | 513 | 57 | — |
| **P10** | Comportement humain | Confort garanti, l'habitant décide | Facture moyenne (DH/j) | 9,93 | 4,95 | — |

Moyennes de 30 tirages (pour P7, chaque tirage dure 10 jours). « Sans » et « avec » désignent le même quartier, sans puis avec la solution.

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
