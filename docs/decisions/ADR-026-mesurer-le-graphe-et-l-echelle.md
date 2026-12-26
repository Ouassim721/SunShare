# ADR-026 — Mesurer le graphe et le passage à l'échelle

**Statut** : acceptée, décembre 2026.

## Contexte

« Pas de point unique de défaillance » et « ça passe à l'échelle » sont des phrases que l'on dit sans mesure. Une architecture distribuée est un graphe : la première se mesure. La seconde demande de séparer deux temps que l'on confond souvent.

## Décision

**Le graphe** (`src/sunshare/graph/`, `experiments/graph_study.py`)

- Cinq architectures : centralisée, enchère, SunShare, négociation bilatérale, consensus. Un compteur note tous les messages d'une journée, sans modifier le moteur.
- Retirer un nœud, c'est le rendre muet dès 7 h, puis mesurer **le graphe et le coût**. Un graphe encore connexe peut avoir perdu son marché.
- Le retrait se fait au hasard, ou en commençant par les nœuds les plus centraux.
- Le consensus est rejoué sur cinq voisinages, avec la deuxième valeur propre de chacun.

**L'échelle** (`experiments/complexity.py`)

- De 28 à 896 bâtiments, mêmes proportions. On chronomètre **le nœud le plus chargé**, comme si chaque maison avait sa machine. Le temps de simulation, tout sur un seul ordinateur, est publié à part.
- La pente en échelle logarithmique est ajustée sur les quatre plus grandes tailles, avec un intervalle. La courbe théorique est sur le même graphique, et chaque écart reçoit un commentaire tiré des chiffres.
- La conclusion est calculée : elle ne dit pas que le centralisé « ne passe pas à l'échelle » si la mesure ne le montre pas.

**Le bouton « Couper le nœud le plus chargé »**, dans le Laboratoire : le serveur en centralisé, le carnet d'ordres en pair à pair. La maison élue porte l'étiquette « héberge ».

## Limites

- Les temps viennent d'un seul ordinateur, en Python. Les pentes se transposent mieux que les durées.
- Le carnet d'ordres marie les voisins les plus proches en triant toutes les paires : c'est cette étape, et non le calcul du prix, qui grandit le plus vite. On pourrait s'en passer.
- Un voisinage « petit monde » relie des maisons éloignées : facile pour des messages, sans effet sur les câbles.
- Une maison muette garde son courant. On retire un agent, pas un bâtiment.
