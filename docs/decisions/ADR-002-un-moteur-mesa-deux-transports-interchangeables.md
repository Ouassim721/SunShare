# ADR-002 — Un moteur Mesa, deux transports interchangeables

**Statut** : acceptée, décembre 2026

## Contexte

Le cours demande SPADE (XMPP), mais une campagne de 630 simulations sur un vrai serveur de messagerie prendrait des heures.

## Décision

Les agents parlent à un bus abstrait. `LocalBus` livre en mémoire ; `SpadeBus` envoie chaque message par XMPP. Un test vérifie que les deux donnent exactement les mêmes échanges.

## Conséquences

Campagnes rapides en local, démonstration réelle avec `make spade`, aucun code d'agent dupliqué.

## Alternative écartée

Tout faire en SPADE (trop lent), ou simuler SPADE (malhonnête).
