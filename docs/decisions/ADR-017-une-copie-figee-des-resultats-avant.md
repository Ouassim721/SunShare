# ADR-017 — Une copie figée des résultats avant la version 2

**Statut** : acceptée, décembre 2026

## Contexte

La version 2 change le moteur, le nombre de graines et l'interface. `make experiments` écrase les résultats, et `make captures` écrase les images : sans copie, plus de comparaison « avant et après ».

## Décision

Les résultats de départ sont copiés dans `experiments/reference/v1/`, et 23 captures dans `docs/images/avant_v2/`. Ces dossiers ne changent plus. `tools/screenshots.py --out` choisit le dossier des images.

## Conséquences

Le rapport des améliorations lira les deux dossiers pour générer ses écarts, sans chiffre recopié. Le dépôt grossit d'environ 4 Mo.

## Alternative écartée

Retrouver les anciens fichiers dans l'historique Git : possible, mais le générateur de rapports ne pourrait pas les lire directement.
