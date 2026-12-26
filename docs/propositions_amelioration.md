<!-- Généré par « make report » depuis rapports/src/markdown/docs/propositions_amelioration.md : modifier ce dernier. -->
# Propositions d'amélioration de SunShare

**Statut : propositions du 26 décembre 2026. B et D sont réalisées ; la suite est dans `CAHIER_DES_CHARGES_AMELIORATIONS.md`.** Les constats viennent du code, de la dernière campagne et des vérifications du même jour (`make experiments`, partie `verifications`). Ces vérifications ont mesuré la panne du carnet (A), les causes de l'échec en hiver (B), des blackouts plus durs (G) et la réserve de la batterie commune (H).

## Vue d'ensemble

| | Amélioration | Priorité | Cahier des charges |
|---|---|---|---|
| A | Services communs qui survivent à une panne | 1 | nouveau problème P11, F5, F11 |
| B | Batterie qui voit plus loin (réalisée, encore perdante en hiver) | 2 | §7.1, F8 |
| C | Vie privée des ordres du marché | 1 | F5, F8 (COULD → MUST) |
| D | Solidarité selon l'effort réel (réalisée) | 1 | F9 |
| E | Relance des messages perdus | 2 | F13 |
| F | Coût complet de la triche, collusion, gros vendeur | 2 | F10 |
| G | Blackouts plus difficiles (en partie mesuré) | 2 | F11, §8 |
| H | Taille de la batterie commune (mesuré, choix à confirmer) | 2 | F16 |
| I | Plusieurs quartiers reliés | 3 | F1, F5 |
| J | Scénario Ramadan | 3 | F3, §8 |
| K | Assistant en langage naturel | 3 (déconseillé) | F4 |

## Priorité 1 : corriger les points faibles

### A. Des services communs qui survivent à une panne

- **Constat.** Hors blackout, toutes les enchères passent par un seul agent, `MarketAgent`. Sa panne est maintenant mesurée : s'il tombe dès 7 h, un jour d'été coûte 224 DH au quartier, au lieu de 131 ; à 18 h, 148. Aucun service n'est coupé, et 100 % des besoins vitaux sont servis en blackout. On perd de l'argent, pas la lumière.
- **Autre point fragile.** L'agent transformateur : s'il tombe avant 7 h, les maisons planifient sans son bilan et la surcharge revient (0,00 h par jour dans le scénario de l'effet rebond). S'il tombe à 18 h, il n'y a pas de surcharge.
- **Proposition.** Élire une maison remplaçante, ou basculer sur le Contract Net bilatéral. Prévoir aussi un remplaçant pour la prévision du matin de l'agent transformateur.
- **Mesures.** Temps de reprise, énergie non échangée, messages supplémentaires.
- **Réussite.** Le marché reprend sans intervention, et le coût se rapproche de celui d'une journée sans panne.
- **Où.** `agents/market_agent.py`, `communication/protocols/`, `core/engine.py`.

### C. La vie privée des ordres du marché

- **Constat.** Aucune courbe n'est envoyée, mais un foyer sans panneaux ni batterie demande au marché exactement ce qu'il consomme : ses ordres révèlent sa courbe.
- **Proposition.** Regrouper les ordres par rue avec une agrégation sécurisée (des masques aléatoires qui s'annulent dans la somme). Ajouter un bruit de confidentialité différentielle aux paramètres du modèle fédéré.
- **Mesures.** Ce qu'un espion reconstruit de la courbe d'un foyer, avant et après ; perte d'efficacité du marché ; perte de précision.
- **Réussite.** L'espion ne fait pas mieux qu'en supposant un foyer moyen.
- **Risque.** Il faut encore répartir l'énergie et les paiements à l'intérieur de la rue sans tout révéler. La vérification des tricheurs devra aussi être adaptée.
- **Où.** `market/`, `trust/verification.py`, `metrics/privacy.py`, `learning/federated/`.

### D. Une solidarité selon l'effort réel — réalisée (A14, ADR-021)

- **Avant.** Une liste fixe de foyers prioritaires. Dans le quartier de la démo, le Gini de l'effort montait à 0,25, contre 0,21 sans solidarité.
- **Maintenant.** L'aide suit la part du revenu dépensée en électricité. Le Gini est de 0,20 dans ce quartier ; dans le quartier inégal, il passe de 0,28 à 0,16.
- **Réussite en partie.** La baisse est établie dans le quartier inégal, pas dans celui de la démo. L'effort des modestes y est de 1,6 %, contre 1,5 avec l'ancienne liste : c'est l'arbitrage.
- **Vie privée.** Chaque foyer déclare une tranche de revenu et un pourcentage arrondi, jamais un montant.

## Priorité 2 : rendre les preuves plus solides

### B. Une batterie qui voit plus loin — réalisée (A14, ADR-020)

- **Essayé, une cause à la fois** (coût du quartier en hiver, en DH par jour) : règle B1, 204,9 ; table du dépôt, 205,7 ; sans la prime de réserve, 205,6 ; avec le soleil annoncé dans l'état, 207,2 ; avec gamma = 0,9, 210,8 ; une table d'hiver avec autant de journées, 205,9.
- **Ce qui a aidé.** Regarder plus loin (gamma de 0,99) et compter la valeur d'un kWh pour le quartier, pas pour la maison. Le soleil annoncé et la saison n'aident pas.
- **Réussite en partie.** L'avance d'été est gardée. En hiver, la table perd encore contre B1. Sans le lissage de la nuit, elle gagnerait (9 tirages sur 10).
- **Reste à essayer.** Apprendre dans un quartier où le lissage et la solidarité existent déjà.
- **Prévision.** Elle change toujours peu le coût : 123,9 DH par jour avec la prévision fédérée, 124,4 avec la naïve et 123,6 avec une prévision parfaite.

### E. Relance des messages perdus

Avec 5 % de messages perdus, le quartier paie 11 % de plus ; avec 20 %, 42 % de plus. Ajouter un accusé de réception et une relance, puis comparer le gain au nombre de messages supplémentaires.

### F. Coût complet de la triche

Avec la réputation, les pertes directes des voisins tombent à 0,0 DH par jour. Mais le quartier paie encore 124 DH par jour, contre 113 sans tricheur. Publier ce coût, et ajouter la collusion de deux vendeurs.

Surveiller aussi les gros vendeurs. Une maison qui ment de 10 % sur son prix y perd en moyenne, mais la batterie commune gagnerait 3,6 DH de plus par jour en demandant 40 % de plus.

### G. Blackouts plus difficiles

**En partie mesuré.** La campagne ne teste que l'été, par ciel clair, pendant 6 heures. Les vérifications ajoutent l'hiver nuageux et 24 heures. Avec 60 kWh, tout le vital est servi pendant 6 heures d'hiver nuageux et 24 heures d'été. Pour 24 heures d'hiver nuageux, on tombe à 77 % (55 % dans le pire tirage).

Il reste à essayer 48 heures, à trouver la durée exacte où le vital commence à manquer, et à mieux économiser la réserve.

### H. Taille de la batterie commune

Au taux d'équipement actuel, une batterie de 30 kWh coûte 280 DH par jour au quartier, contre 290 pour les 60 kWh choisis, équipements compris. **La réserve de blackout justifie les 60 kWh**, et c'est maintenant mesuré : c'est la plus petite taille essayée qui sert tout le vital pendant 6 heures d'hiver nuageux. Avec 30 kWh, on en sert 83 %.

Proposition : garder 60 kWh et écrire cette raison dans le cahier des charges.

## Priorité 3 : nouveautés

- **I. Plusieurs quartiers reliés.** Chaque quartier garde son marché et négocie son surplus avec les autres. C'est l'ajout le plus fort pour le thème « distribué », et le plus long.
- **J. Scénario Ramadan.** La consommation se déplace vers le ftour et le shour. Le scénario est parlant et propre au Maroc, mais ses profils seraient des hypothèses `[HYP]`.
- **K. Assistant en langage naturel.** « Pourquoi ma facture a-t-elle monté ? » Agréable en démo, mais peu lié au cours : déconseillé pour l'instant.

## Recommandation

1. Faire **A et C**. B et D sont faites.
2. Ajouter **la fin de G et J** s'il reste du temps.
3. Si la soutenance est très proche, se limiter à **A** : les mesures de G et H sont déjà utilisables à l'oral.

## Ce qui changerait

- **Cahier des charges, version 1.1** : problème P11, sections F5, F8, F9, F11 et §7.1, nouveaux scénarios et critères d'acceptation.
- **Résultats** : `make experiments` et `make report`. Les chiffres des rapports et du guide de soutenance changeront.
- **Ce document** : ses chiffres sont régénérés par `make report`. Une fois une amélioration réalisée, son constat devra être réécrit.
