# ADR-006 — Le même tarif horaire pour toutes les configurations

**Statut** : acceptée, décembre 2026

## Contexte

Comparer une configuration au tarif fixe et une autre au tarif horaire mélangerait deux effets.

## Décision

Un seul tarif horaire, dérivé du tarif domestique et des rapports de prix de la moyenne tension, pour C0 à C6.

## Conséquences

Les écarts mesurés viennent des agents, pas du tarif. C'est une hypothèse, notée dans `docs/sources.md`.

## Alternative écartée

Tarif par tranche mensuelle : incompatible avec une simulation d'un jour.
