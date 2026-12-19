# ADR-008 — L'optimiseur central en deux étapes

**Statut** : acceptée, décembre 2026

## Contexte

Un premier programme linéaire laissait les appareils tourner à puissance fractionnaire ; l'arrondi cassait le plan et C3 devenait plus cher que C5.

## Décision

Étape 1 : programme relâché. Étape 2 : on fixe les appareils arrondis, puis on recalcule les batteries.

## Conséquences

C3 redevient la référence d'efficacité attendue, et la comparaison avec le pair à pair est honnête.

## Alternative écartée

Programme en nombres entiers : exact mais trop lent.
