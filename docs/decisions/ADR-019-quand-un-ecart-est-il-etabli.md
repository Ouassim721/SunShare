# ADR-019 — Quand un écart est-il établi ?

**Statut** : acceptée, décembre 2026. La règle a été écrite avant de lancer la campagne à 30 tirages.

## Contexte

La version 1 annonçait une moyenne sur 10 tirages, et un objectif n'était « atteint » que si la solution gagnait à tous les tirages. Cette règle dépend du nombre de tirages : plus on en fait, plus elle devient sévère, même quand l'avantage est certain. Elle ne dit rien non plus des petits écarts, et rien de nos hypothèses `[HYP]`.

## Décision

- **30 tirages** par variante, comparés **deux à deux** : même graine, même journée. Pour les batteries, 30 tirages de 10 jours remplacent 5 tirages de 30 jours : deux fois plus de journées, et six fois plus de météos indépendantes.
- Un avantage est **établi** si deux conditions sont réunies : l'intervalle de confiance à 95 % de l'écart moyen (bootstrap) exclut zéro, et le test de Wilcoxon signé, corrigé par Holm, est sous 5 %. Sinon, on écrit « égalité », c'est-à-dire « aucune différence établie ».
- La correction de Holm porte sur tout ce qui est présenté ensemble (`configs/experiments/comparaisons.yaml`).
- La **taille d'effet** est publiée avec chaque écart : un écart établi peut être minuscule.
- **Robustesse** : 200 mondes tirés par hypercube latin font varier ensemble toutes les hypothèses de `configs/experiments/sensibilite.yaml`. On publie la part de mondes où SunShare gagne, et les hypothèses qui déplacent le plus l'écart.

## Conséquences

- `summary.csv` contient l'intervalle de chaque moyenne (`_bas`, `_haut`) ; `comparaisons.json` et `sensibilite.json` contiennent les verdicts.
- Les objectifs D1 à D9 suivent cette règle. D3, D6 et D8 gardent en plus leur exigence d'origine : aucune surcharge, pertes divisées par 20, 100 % des besoins vitaux au pire tirage.
- La campagne complète est longue ; sa durée est mesurée (`experiments/results/durees.json`). `make experiments --rapide` vérifie toute la chaîne sans toucher aux résultats publiés.

## Limites

- Les tirages changent la météo et les habitudes, pas le quartier. L'étude de robustesse change l'équipement, mais toujours à partir du même plan.
- Le réglage de l'IA centralisée (`reglages_centralise`) garde 8 tirages, et les vérifications (`verifications.yaml`) gardent les leurs : 5 ou 10. Leurs textes donnent ce nombre.
- Dans l'étude de robustesse, les politiques de batterie ne sont pas réapprises pour chaque monde. Cela désavantage SunShare et l'IA isolée quand les prix changent beaucoup.
- Les plages des hypothèses sont des jugements, justifiés un par un, et non des mesures.

## Alternative écartée

Le test de Student, qui suppose des écarts de loi normale : plusieurs indicateurs, comme la surcharge, valent presque toujours zéro.
