# ADR-003 — Les données préparées sont versionnées

**Statut** : acceptée, décembre 2026

## Contexte

Le cahier des charges exclut les données du dépôt, mais la démo doit marcher sans connexion.

## Décision

Les données brutes (PVGIS, UCI) restent ignorées par git ; les deux petits fichiers préparés (`data/processed/`) sont versionnés.

## Conséquences

`make demo` marche juste après le clonage. `make data` refait la préparation.

## Alternative écartée

Tout télécharger au premier lancement : risqué le jour de la soutenance.
