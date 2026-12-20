---
title: "Sprint 10 : démo et finitions"
subtitle: "Le mode Histoire, en huit actes"
date: 2026-12-20
---
> **Résumé.** La démo raconte la chaîne des problèmes en huit actes. Chaque acte montre un problème, une solution, et le problème suivant. Une page de secours fonctionne sans serveur ni connexion.

# Objectifs et statut

| Objectif | Statut |
|---|---|
| Mode Histoire en 8 actes | fait, joué de bout en bout par un test |
| Défiez l'IA | fait |
| Écran partagé (SHOULD) | fait |
| Replay de secours | fait : `demo_hors_ligne.html` |
| Guide de soutenance, README avec captures | fait |

# Ce qui a été construit

| Acte | Ce que l'on voit | Problème |
|---|---|---|
| 1. Le quartier aujourd'hui | le soleil perdu à midi, la pointe du soir | P1, P2 |
| 2. On partage | les flux verts, puis la surcharge de 22 h | P1, P3 |
| 3. On se coordonne | l'appel d'offres, la jauge qui reste verte | P2, P3 |
| 4. Personne n'est laissé de côté | les flux violets, l'indice de Gini | P4 |
| 5. Sans espionner personne | la précision du modèle fédéré | P5 |
| 6. Les tricheurs | les contours rouges, puis l'exclusion | P6 |
| 7. Le blackout | les charges vitales qui tiennent | P8, P9 |
| 8. À vous, Monsieur | une personne pilote une maison contre l'IA | P10 |

![Défiez l'IA : huit décisions pour une journée](docs/images/acte8.png "90%")

![Le bilan de la démo](docs/images/bilan.png "90%")

# Décisions

ADR-014 (la même journée pour tous les actes).

# Lien avec le cours

L'acte 8 met côte à côte l'apprentissage humain et la politique apprise par Q-Learning, sur le même environnement.

# Résultats

Les huit actes sont joués de bout en bout par les tests automatiques, et chaque vue est capturée dans un vrai navigateur, sans erreur.

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| Aller trop vite : le public ne voit pas l'essentiel | chaque acte a des moments clés, accessibles d'une touche |
| Panne possible le jour J | page de secours dans un seul fichier |
| On pouvait gagner en gardant la batterie pleine | l'énergie restante est comptée au tarif du moment, moins l'usure ; un test le vérifie |

# Fonctions clés

{{ code("src/sunshare/api/game.py", "Game.decide") }}

Le joueur décide pour trois heures. L'agent joue la même maison, la même météo et les mêmes habitudes.

{{ code("src/sunshare/api/session.py", "Session.goto") }}

# Questions probables

**La démo est-elle truquée ?** Non. Le quartier est simulé en direct ; changez la graine dans les réglages, et la journée change.

**Puis-je gagner contre l'IA ?** Oui, avec une bonne stratégie : placer les appareils au soleil et vendre le soir. En gardant ses habitudes, on perd. L'agent décide sans connaître les prix à venir, alors qu'un joueur qui a déjà vu la journée les connaît.

# Points en suspens

Enregistrer une vidéo de secours, en plus de la page hors ligne.
