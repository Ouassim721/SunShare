# SunShare : consignes pour travailler dans ce dépôt

- **Source de vérité** : `CAHIER_DES_CHARGES_SUNSHARE.md`. **Avancement** : `PROGRESS.md`. **Choix** : `docs/decisions/`.
- **Langue** : commentaires, docstrings, documents et messages de commit en français ; identifiants en anglais.
- **Git** : travailler sur sa propre branche (`badreddine` ou `ouassim`), fusionnée dans `main` à la fin d'un lot une fois les tests passés, commits atomiques (`feat:`, `fix:`, `docs:`, `test:`), **jamais de push**, jamais de réécriture d'historique.
- **Installation** : uniquement dans le dossier (`.venv`, `frontend/node_modules`) et dans Docker.

## Commandes

`make test` avant chaque commit. `make demo`, `make experiments`, `make report`, `make captures`, `make replay` (voir `tools/tasks.py`).

## Règles de code

- Chaque module commence par : son rôle, le problème résolu (`Résout P3 — effet rebond`), la notion du cours (`[Cours SMA — négociation un-à-plusieurs]`).
- Aucune constante magique : tout est dans `configs/`. Une valeur réelle a une source dans `docs/sources.md`, sinon elle porte `[HYP]`.
- Unités dans les noms : `_kw`, `_kwh`, `_dh`, `_pct`. Les indicateurs sont **par jour**.
- Tout hasard passe par `core/seeds.py` : même graine, même résultat.
- `energy/` contient des objets passifs, `agents/` contient ce qui décide.

## Règles sur les résultats

- Ne jamais recopier un chiffre de résultat à la main. README, bilan, impact et rapports sont générés depuis `experiments/results/` : modifier les sources dans `rapports/src/`.
- Un résultat défavorable se publie.
- Après un changement du moteur : `make experiments`, puis `make report`.

## Interface

Une couleur a un seul sens (solaire `#eda100`, voisins `#008300`, batterie `#2a78d6`, solidaire `#4a3aa7`, réseau gris, alerte rouge). Trois graphiques au maximum. Les figures matplotlib utilisent la même palette (`experiments/plots.py`).
