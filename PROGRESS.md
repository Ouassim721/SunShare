# Avancement de SunShare

**État au 26 décembre 2026 : version 1 terminée, version 2 en cours.** Pour reprendre : lire `CLAUDE.md` et `CAHIER_DES_CHARGES_AMELIORATIONS.md`, lancer `make test`, puis continuer au premier lot non terminé.

## Version 2 : lots d'amélioration

| Lot | Contenu | État | Étiquette git |
|---|---|---|---|
| 0 | préparation : règles, résultats de référence, captures « avant » | ✅ | `v2-lot-0` |
| 1 | mesurer juste : A2 ✅, A12 ✅, A14 ✅ | ✅ | `v2-lot-1` |
| 1 bis | tenir sans chef : A10 ✅ | ✅ | `v2-lot-1bis` |
| 2 | socle de l'interface : A5 ✅, A6 ✅, A8 ✅ | ✅ | `v2-lot-2` |
| 3 | convaincre : A1 ✅, A9 ✅ | ✅ | `v2-lot-3` |
| 4 | comprendre : A7 ✅, A11 ✅, bouton de panne de A10 ✅ | ✅ | `v2-lot-4` |
| 5 | guider : A4 ✅ | ✅ | `v2-lot-5` |
| 6 | le quartier en 3D : A3 ✅ | ✅ | `v2-lot-6` |
| 7 | science des données : A13 ✅, A21 ✅, A15 ✅, A22 ✅, A16 ✅ | ✅ | `v2-lot-7` |
| 8 | bonus : A17 ✅, A18 ✅, A19 ✅, A20 ✅ | ✅ | `v2-lot-8` |
| 9 | clôture : campagne complète, rapport des améliorations, rapport expliqué, 57 critères relus (53 remplis, 4 en partie) | ✅ | `v2-lot-9` |

Point de départ : `experiments/reference/v1/` (résultats) et `docs/images/avant_v2/` (23 captures), figés (ADR-017).

## Réponses de l'étudiant (questions uniques du §14.3)

| Question | Réponse |
|---|---|
| Date de soutenance | pas encore fixée : tous les MUST, puis les SHOULD, puis les COULD utiles |
| Ville | Safi (Maroc) |
| Installation | oui, dans le dossier du projet et dans Docker ; rien sur la machine |
| Consignes de l'enseignant | aucune en plus du cahier des charges |

## Environnement détecté

Windows 11, processeur i5-1335U (12 fils), 8 Go de mémoire, Python 3.11 et 3.14, Node 24.19, Docker 29.8. Dépôt git présent, branches `main` et `badreddine` (`dev` n'est plus utilisée).

## Version 1 : sprints

| Sprint | Contenu | État | Étiquette git |
|---|---|---|---|
| 0 | fondations, commandes, données, rapports | ✅ | `sprint-00` |
| 1 | quartier physique | ✅ | `sprint-01` |
| 2 | visualisation | ✅ | `sprint-02` |
| 3 | agents, messages, marché, SPADE | ✅ | `sprint-03` |
| 4 | batteries et coordination | ✅ | `sprint-04` |
| 5 | prévision fédérée | ✅ | `sprint-05` |
| 6 | apprentissage par renforcement | ✅ | `sprint-06` |
| 7 | solidarité, confiance, humains | ✅ | `sprint-07` |
| 8 | blackout | ✅ | `sprint-08` |
| 9 | campagnes, figures, dimensionnement, impact | ✅ | `sprint-09` |
| 10 | mode Histoire, jeu, page hors ligne, guide | ✅ | `sprint-10` |
| Clôture | rapports, bilan, fusion dans `main` | ✅ | `v1.0` |

**21 décembre 2026, après la clôture** : guide de l'interface pour un lecteur qui ne connaît pas le projet (`rapports/src/guide-interface.md`, publié en `docs/guide_interface.md` et `rapports/2026-12-21_guide-interface.pdf`), avec seize captures annotées (`docs/images/guide/`, refaites par `make captures`).

Les étiquettes désignent le commit où le contenu du sprint est complet. L'ordre des commits ne suit pas exactement celui des sprints : le moteur entier a été construit avant l'interface.

## Non réalisé dans la version 1, par choix

- Confidentialité différentielle et collusion de tricheurs (COULD).
- Ramadan et jours fériés dans les profils de consommation.
- Regroupement des messages par rue (COULD) : le carnet commun suffit à cette taille.

## Refaire les résultats

`make experiments` (durée exacte dans `experiments/results/durees.json`), puis `make report`. Les graines sont fixées : les chiffres doivent être identiques, sauf les temps de calcul.
