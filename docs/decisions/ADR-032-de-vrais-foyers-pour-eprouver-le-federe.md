# ADR-032 — De vrais foyers pour éprouver l'apprentissage fédéré

**Statut** : acceptée, décembre 2026.

## Contexte

Les 23 foyers simulés viennent d'un seul foyer français. Pour l'apprentissage fédéré, ce sont des clients presque identiques : le cas le plus facile.

## Décision

- **Jeu choisi** : *Low Carbon London*, version remaniée de 4TU.ResearchData, 4 443 foyers à tarif fixe en 2013. Licence CC BY 4.0, vérifiée avant le téléchargement ; source citée dans `docs/sources.md`.
- **Dans le dépôt**, deux petits fichiers sans identifiant : la journée moyenne de chaque foyer fiable, et 31 journées de 115 foyers. Le fichier d'origine (137 Mo) reste hors de Git ; `python tools/prepare_data.py --londres` refait tout.
- **Exploration** : qualité, saisons, distribution, k-means sur la forme des journées, silhouette, projection en deux dimensions (`notebooks/exploration.ipynb`, `experiments/household_data.py`).
- **Même protocole d'apprentissage** sur nos foyers et sur 5 quartiers de 23 vrais foyers, avec une méthode de plus : adapter le modèle commun chez soi.
- **Le simulateur garde ses données.** Ces foyers se chauffent, celui de Safi se climatise ; et tous nos résultats changeraient de base.

## Ce que la mesure dit

- Un seul groupe est net : des foyers qui consomment surtout la nuit. Les autres forment une suite continue. L'écran le dit au lieu d'inventer des « types ».
- Sur de vrais foyers, apprendre ensemble aide encore, mais moins, et pour moins de monde. Une adaptation chez soi rattrape une partie de l'écart.

## Limites

- Ces foyers ne sont pas marocains.
- L'étude couvre un seul mois de septembre, comme les 31 jours de nos foyers simulés.
- Les foyers au tarif variable, qui montreraient de vraies réactions aux prix, sont dans un autre fichier (765 Mo). Il n'a pas été téléchargé : `humans.adhesion` reste donc une hypothèse.
