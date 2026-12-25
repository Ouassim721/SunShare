# ADR-012 — XMPP : Prosody dans Docker, sinon un serveur embarqué

**Statut** : acceptée, décembre 2026

## Contexte

Docker peut être arrêté le jour de la démo.

## Décision

`SpadeBus` utilise le port 5322 s'il répond (Prosody) ; sinon il lance PyJabber dans un processus séparé, fermé à la fin. Ce port est propre à SunShare : le 5222 habituel peut être occupé par le serveur d'un autre projet. La variable `SUNSHARE_XMPP_PORT` permet d'en changer.

## Conséquences

`make spade` marche dans les deux cas.

## Alternative écartée

Dépendre d'un serveur public : données envoyées à l'extérieur, refusé.
