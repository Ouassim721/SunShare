# SunShare : consignes pour travailler dans ce dépôt

- **Source de vérité** : `CAHIER_DES_CHARGES_SUNSHARE.md`, complété par `CAHIER_DES_CHARGES_AMELIORATIONS.md` (version 2), **prioritaire en cas de contradiction**. **Avancement** : `PROGRESS.md`. **Choix** : `docs/decisions/`.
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

Une couleur a un seul sens, le même dans les deux thèmes (clair / sombre) : solaire `#eda100` / `#f5b83d`, voisins `#008300` / `#219932`, batterie `#2a78d6` / `#94b9f8`, solidaire `#4a3aa7` / `#a393f5`, réseau gris `#7a7a78` / `#9c9c98`, alerte rouge `#dc3c3d` / `#ff6b66`. Toutes les valeurs sont en tête de `frontend/src/styles.css` ; `tests/test_theme.py` contrôle contraste et daltonisme.

Trois graphiques au maximum **sur l'écran du quartier**. Les écrans Preuves et Concepts peuvent en avoir plus, avec un seul message par graphique. Les figures matplotlib utilisent la même palette (`experiments/plots.py`).
