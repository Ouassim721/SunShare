# ADR-031 — Apprendre sans serveur : le commérage

**Statut** : acceptée, décembre 2026.

## Contexte

L'apprentissage fédéré garde les courbes chez soi, mais passe par un serveur : un nœud central dans un projet qui n'en veut pas.

## Décision

- **Commérage** (`learning/federated/gossip.py`) : chaque maison améliore son modèle, puis fait la moyenne avec ses voisines. Les poids de Metropolis donnent une vraie moyenne (ADR-026).
- Six façons d'apprendre sont comparées aux données centralisées, sur les mêmes foyers et avec le même nombre de tours. Les écarts sont calculés foyer par foyer, avec leur intervalle.
- **La panne est traitée loyalement** : une maison qui perd le serveur garde son dernier modèle. La laisser apprendre seule la dégradait beaucoup, et aurait gonflé notre avantage.

## Conséquences

- Sur un petit monde, le commérage fait jeu égal avec le serveur ; il demande plus d'envois, et la perte de la maison la plus reliée ne se voit presque pas.
- **C6 garde le modèle du serveur** : la précision est la même, et la prévision change très peu le coût du quartier. Le commérage prouve que le serveur n'est pas indispensable.

## Limite

Les écarts entre méthodes sont de l'ordre d'un point d'erreur. Il ne faut pas en faire un argument de précision.
