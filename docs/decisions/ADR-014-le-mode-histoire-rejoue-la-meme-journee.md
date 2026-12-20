# ADR-014 — Le mode Histoire rejoue la même journée

**Statut** : acceptée, décembre 2026

## Contexte

Comparer les actes exige la même météo et les mêmes habitudes.

## Décision

Une graine fixe pour tous les actes. Changer un réglage rejoue la journée jusqu'à l'heure affichée. L'acte 4 utilise le scénario « quartier inégal », car dans celui de l'histoire les foyers moyens ont tant de voitures que l'indice d'inégalité monte malgré la solidarité.

## Conséquences

Le retour en arrière est possible à tout moment. L'exception de l'acte 4 est écrite dans `configs/story.yaml` et dans le rapport.

## Alternative écartée

Cacher le cas défavorable : refusé.
