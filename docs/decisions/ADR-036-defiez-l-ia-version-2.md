# ADR-036 — « Défiez l'IA », version 2

**Statut** : acceptée, décembre 2026 (A17).

## Contexte

Le jeu avait un seul adversaire et un seul rôle. On perdait ou on gagnait sans savoir pourquoi.

## Décision

- **Trois adversaires dans la même maison** : règles simples, IA isolée, SunShare. Seul le cerveau change (`agents/human_player.py`, `RivalAgent`) : même météo, mêmes appareils, même quartier autour.
- **Un second rôle, chef du quartier** : un seul ordre pour toutes les batteries, une heure par famille d'appareils, avec la possibilité d'étaler les départs. Une surcharge du transformateur se paie, au même prix que pour l'IA centralisée.
- **Un avis après chaque tour** : ce que l'adversaire aurait fait avec la batterie du joueur, telle qu'elle est maintenant, et pourquoi. L'avis est calculé à chaque quart d'heure, puis résumé. Il ne donne aucun conseil avant le choix.
- **Les scores restent dans le navigateur** (trois par duel). Rien n'est envoyé.

## Conséquences

- Le duel d'origine est inchangé : une maison contre SunShare, et la recette du guide fonctionne toujours (test).
- Le jeu demande toujours le serveur : l'acte 8 n'est pas dans la page hors ligne.
