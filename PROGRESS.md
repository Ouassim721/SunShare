# Avancement de SunShare

**État au 20 décembre 2026 : projet terminé.** Pour reprendre : lire `CLAUDE.md`, lancer `make test`, puis `make demo`.

## Réponses de l'étudiant (questions uniques du §14.3)

| Question | Réponse |
|---|---|
| Date de soutenance | pas encore fixée : tous les MUST, puis les SHOULD, puis les COULD utiles |
| Ville | Safi (Maroc) |
| Installation | oui, dans le dossier du projet et dans Docker ; rien sur la machine |
| Consignes de l'enseignant | aucune en plus du cahier des charges |

## Environnement détecté

Windows 11, processeur i5-1335U (12 fils), 32 Go de mémoire, Python 3.11 et 3.14, Node 24.19, Docker 29.8. Dépôt git présent, branches `main` et `dev`.

## Sprints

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

## Non réalisé, par choix

- Confidentialité différentielle et collusion de tricheurs (COULD).
- Ramadan et jours fériés dans les profils de consommation.
- Regroupement des messages par rue (COULD) : le carnet commun suffit à cette taille.

## Refaire les résultats

`make experiments` (environ 10 minutes), puis `make report`. Les graines sont fixées : les chiffres doivent être identiques, sauf les temps de calcul.
