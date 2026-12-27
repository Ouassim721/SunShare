# ADR-028 — Le quartier en 3D, à la demande

**Statut** : acceptée, décembre 2026. Complétée par l'ADR-037 (rendu, cadrage, fluidité).

## Contexte

Le plan 2D est exact, mais abstrait. Une vue en relief montre d'un coup d'œil le soleil, les toits et la nuit qui tombe. Elle ne doit ni ralentir la démonstration, ni la bloquer.

## Décision

- **`three` et `@react-three/fiber`**, deux bibliothèques libres (licence MIT). Cette version de `fiber` demande React avant 19.4 : la version de React est donc bornée.
- **La 3D ne remplace pas la 2D.** Mêmes rues, mêmes couleurs, mêmes épaisseurs de flux, même fiche au clic. La 2D reste la vue de départ et la vue accessible au clavier.
- **Chaque objet porte une information** : sol, fenêtres, panneaux, colonne de batterie, jauge. Aucun décor.
- **Le soleil est calculé** par pvlib, comme la production. Les ombres sont visuelles : elles n'entrent pas dans le calcul, et l'écran le dit.
- **Chargée à la demande** : le code 3D est un fichier séparé, lu au premier clic sur « 3D ».
- **Rien n'est dessiné en pause** : une image par changement, et une animation seulement pendant la lecture.
- **Un échec ramène au plan 2D** : pas de WebGL 2, ou une erreur pendant le rendu.

## Conséquences

- La page hors ligne contient la 3D. Elle vient d'un second build en un seul fichier (`vite build --mode offline`), ce qui l'alourdit d'environ 1 Mo.
- Sur le PC de démonstration (Intel Iris Xe, 28 bâtiments, fenêtre de 1366 x 768), la lecture tourne à 57 images par seconde ; l'objectif était 50. Mesure faite à la main, en décembre 2026.
- `tests/test_interface.py` vérifie que le choix est gardé, qu'une journée en pause ne dessine rien, que le clic ouvre la fiche, et que le plan reste sans WebGL.

## Limites

- La comparaison côte à côte reste en 2D : deux scènes 3D seraient trop petites pour être lues.
- Une maison éloignée se lit moins bien qu'en 2D ; les vues prêtes et la molette servent à cela.
