# ADR-011 — Un MDP à décision horaire, sans unité

**Statut** : acceptée, décembre 2026

## Contexte

Avec gamma = 0,9 (valeur du TP) et une décision tous les quarts d'heure, le soir ne compterait presque plus à midi.

## Décision

Une décision par heure ; énergie exprimée en fraction de la capacité ; état : niveau, heure, soleil, prix (2 160 états).

## Conséquences

Une seule politique sert à toutes les maisons ; la programmation dynamique et le Q-Learning se comparent sur le même problème.

## Alternative écartée

Gamma proche de 1 : s'éloigne du TP sans nécessité.
