# ADR-012 — XMPP : Prosody dans Docker, sinon un serveur embarqué

**Statut** : acceptée, décembre 2026

## Contexte

Docker peut être arrêté le jour de la démo.

## Décision

`SpadeBus` utilise le port 5222 s'il répond (Prosody) ; sinon il lance PyJabber dans un processus séparé, fermé à la fin.

## Conséquences

`make spade` marche dans les deux cas.

## Alternative écartée

Dépendre d'un serveur public : données envoyées à l'extérieur, refusé.
