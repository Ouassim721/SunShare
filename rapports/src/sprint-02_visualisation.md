---
title: "Sprint 2 : la visualisation"
subtitle: "Un plan de quartier sobre, lisible d'un coup d'œil"
date: 2026-12-20
---
> **Résumé.** L'interface montre le quartier comme un plan de ville. Une couleur a un seul sens : jaune pour le soleil, vert pour les voisins, bleu pour les batteries, violet pour la solidarité, gris pour le réseau.

# Objectifs et statut

| Objectif | Statut |
|---|---|
| API et flux en direct | fait : FastAPI et WebSocket |
| Quartier et flux colorés | fait, en SVG |
| Bandeau du jour et trois graphiques | fait |
| Fiche maison avec explication | fait |
| Contrôle du temps | fait : lecture, pause, pas à pas, retour |

# Ce qui a été construit

![Le quartier, les compteurs et les trois graphiques](docs/images/acte3.png "100%")

- **Les flux suivent les rues**, comme les lignes d'un plan de métro. Leur épaisseur suit la puissance. Survoler une maison isole ses échanges.
- **Trois graphiques, pas plus** : la courbe du canard, la charge du transformateur, la facture par catégorie. La référence est en pointillés.
- **Une fiche par maison** : production, batterie, réputation, et une phrase qui explique la décision en cours.

![Une maison explique sa décision](docs/images/fiche.png "100%")

# Décisions

ADR-013 (flux comme un plan de métro). Les couleurs ont été vérifiées pour les principales formes de daltonisme ; chaque couleur est aussi accompagnée d'un texte ou d'une icône.

# Lien avec le cours

L'interface est un **client** : elle affiche et ne calcule rien. Le serveur lui envoie un état complet à chaque pas (architecture client-serveur).

# Résultats

Les captures de toutes les vues sont refaites par `make captures`, qui échoue à la moindre erreur JavaScript. La démo est vérifiée en 1600 x 900 et en 1366 x 768.

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| Plus de cinquante échanges à midi : arcs illisibles | flux regroupés le long des rues |
| Jaune peu contrasté sur fond blanc | toujours accompagné d'une étiquette |
| Revenir en arrière dans le temps | la journée est rejouée : même graine, même résultat |

# Fonctions clés

{{ code("src/sunshare/api/session.py", "Session.goto") }}

Avancer calcule les pas manquants. Reculer reconstruit la même journée depuis 7 h. C'est simple, et toujours juste.

{{ code("src/sunshare/api/session.py", "Session.adjust") }}

Changer un réglage pendant la démo applique ce réglage à toute la journée, puis revient à l'heure affichée.

# Questions probables

**Pourquoi ne pas utiliser une bibliothèque de graphiques ?** Il n'y a que trois graphiques simples. Les dessiner en SVG donne un contrôle total et un fichier léger.

**L'affichage montre-t-il de vraies valeurs ?** Oui. Le serveur simule pendant l'affichage. Rien n'est préenregistré, sauf dans la page de secours `demo_hors_ligne.html`, qui contient des journées enregistrées.

# Points en suspens

L'interface est prévue pour un grand écran, pas pour un téléphone.
