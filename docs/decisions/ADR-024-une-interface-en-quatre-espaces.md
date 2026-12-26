# ADR-024 — Une interface en quatre espaces, deux niveaux et deux thèmes

**Statut** : acceptée, décembre 2026.

## Contexte

Un seul écran portait tout : l'histoire, les réglages, les preuves et les explications, dans six panneaux. Les codes (C1, P3, D4) perdaient un lecteur qui découvre le projet.

## Décision

- **Quatre espaces** : Histoire, Laboratoire, Preuves, Concepts. Une seule simulation est partagée : changer d'espace, de niveau ou de thème ne la relance pas.
- **Adresses avec `#`** : elles marchent aussi dans la page hors ligne, ouverte d'un double-clic, sans bibliothèque de routage.
- **Deux niveaux de lecture.** Simple, par défaut, n'affiche aucun code. Expert les ajoute, avec intervalles, tests et messages complets. Les mots affichés sont dans `frontend/src/words.ts`, les définitions dans `docs/glossaire.md`, seule source des infobulles.
- **Couleurs en variables CSS**, une série par thème, en tête de `styles.css`. Aucune couleur dans un composant.
- **Le thème est appliqué avant le premier affichage** par un petit script dans la page : pas d'éclair blanc.

## Conséquences

- `tests/test_theme.py` calcule les contrastes (4,5 pour le texte, 3 pour les formes) et la distance entre les six couleurs de l'énergie, pour une vision normale et deux daltonismes.
- `tests/test_interface.py` ouvre un vrai navigateur : aucun code au niveau Simple sur aucun écran, raccourcis, clavier, thèmes, largeurs de 900 à 1920 pixels.
- Le jaune du soleil est trop clair pour un trait fin sur fond blanc : il remplit, et une teinte plus foncée (`solar-edge`) borde et trace.
- En sombre, le vert et le bleu proposés par le cahier se confondaient avec le rouge et le violet pour un daltonien : ils ont été ajustés.

## Limites

- Dans le thème clair, le vert et le rouge restent les deux couleurs les plus proches pour un daltonien. Une alerte porte donc toujours aussi un mot ou une icône.
- L'espace Preuves montre déjà les verdicts de la campagne ; ses courbes et son analyse complète viennent avec A1.

## Alternatives écartées

- Deux interfaces séparées, une simple et une experte : tout serait à maintenir deux fois.
- Une bibliothèque de composants ou de routage : plus de poids pour quatre adresses.
