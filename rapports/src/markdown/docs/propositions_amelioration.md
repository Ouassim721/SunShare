{% set P = "pannes_reseau_messages" %}
{% set base = m_brut(P, ETE, "0 % perdus", "cout_total_dh_j") %}
{% set t30 = (taille.essais | selectattr("pv", "equalto", 1.0) | selectattr("kwh", "equalto", 30) | first).cout_dh_j %}
{% set t60 = (taille.essais | selectattr("pv", "equalto", 1.0) | selectattr("kwh", "equalto", 60) | first).cout_dh_j %}
# Propositions d'amélioration de SunShare

**Statut : propositions du 26 décembre 2026, aucune amélioration n'est encore réalisée.** Le cahier des charges n'est pas modifié. Les constats viennent du code, de la campagne de la version 1.0 et des vérifications du même jour (`make experiments`, partie `verifications`). Ces vérifications ont mesuré la panne du carnet (A), les causes de l'échec en hiver (B), des blackouts plus durs (G) et la réserve de la batterie commune (H).

## Vue d'ensemble

| | Amélioration | Priorité | Cahier des charges |
|---|---|---|---|
| A | Services communs qui survivent à une panne | 1 | nouveau problème P11, F5, F11 |
| B | Batterie qui utilise la prévision (la saison seule n'aide pas) | 2 | §7.1, F8 |
| C | Vie privée des ordres du marché | 1 | F5, F8 (COULD → MUST) |
| D | Solidarité selon l'effort réel | 1 | F9 |
| E | Relance des messages perdus | 2 | F13 |
| F | Coût complet de la triche, collusion, gros vendeur | 2 | F10 |
| G | Blackouts plus difficiles (en partie mesuré) | 2 | F11, §8 |
| H | Taille de la batterie commune (mesuré, choix à confirmer) | 2 | F16 |
| I | Plusieurs quartiers reliés | 3 | F1, F5 |
| J | Scénario Ramadan | 3 | F3, §8 |
| K | Assistant en langage naturel | 3 (déconseillé) | F4 |

## Priorité 1 : corriger les points faibles

### A. Des services communs qui survivent à une panne

- **Constat.** Hors blackout, toutes les enchères passent par un seul agent, `MarketAgent`. Sa panne est maintenant mesurée : s'il tombe dès 7 h, un jour d'été coûte {{ verif("pannes", "cout_total_dh_j", scenario=ETE, panne="Carnet dès 7 h") }} DH au quartier, au lieu de {{ verif("pannes", "cout_total_dh_j", scenario=ETE, panne="Sans panne") }} ; à 18 h, {{ verif("pannes", "cout_total_dh_j", scenario=ETE, panne="Carnet à 18 h") }}. Aucun service n'est coupé, et {{ verif("pannes", "vital_servi_pct", scenario="blackout_soir", panne="Carnet dès 7 h") }} % des besoins vitaux sont servis en blackout. On perd de l'argent, pas la lumière.
- **Autre point fragile.** L'agent transformateur : s'il tombe avant 7 h, les maisons planifient sans son bilan et la surcharge revient ({{ verif("pannes", "surcharge_h", 2, scenario="effet_rebond_22h", panne="Transformateur dès 7 h") }} h par jour dans le scénario de l'effet rebond). S'il tombe à 18 h, il n'y a pas de surcharge.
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

### D. Une solidarité selon l'effort réel

- **Constat.** Dans le quartier de la démo, la solidarité fait passer le Gini de l'effort de {{ m("solidarite", "histoire_soutenance", "Sans solidarité", "gini_effort", 2) }} à {{ m("solidarite", "histoire_soutenance", "Les trois (C6)", "gini_effort", 2) }}. L'effort des foyers modestes baisse bien, mais les foyers moyens deviennent les plus chargés ({{ m("solidarite", "histoire_soutenance", "Les trois (C6)", "effort_moyen_pct", 1) }} % du revenu, contre {{ m("solidarite", "histoire_soutenance", "Les trois (C6)", "effort_modeste_pct", 1) }} % pour les modestes).
- **Proposition.** Répartir l'aide selon la part du revenu réellement dépensée en électricité, et non selon une liste fixe de foyers prioritaires.
- **Mesures.** Gini de l'effort, effort par catégorie, gain des producteurs.
- **Réussite.** Le Gini baisse dans les deux quartiers, sans que l'effort des modestes dépasse celui d'aujourd'hui.
- **Risque.** Le revenu est une donnée sensible : chaque foyer devrait déclarer une tranche, pas un montant.
- **Où.** `solidarity/desk.py`, `solidarity/community_battery_policy.py`.

## Priorité 2 : rendre les preuves plus solides

### B. Une batterie qui utilise la prévision

- **Constat.** La prévision fédérée est précise, mais ne réduit pas le coût du quartier : {{ m("previsions", "donnees_privees", "Fédérée", "cout_total_dh_j", 1) }} DH par jour, contre {{ m("previsions", "donnees_privees", "Naïve", "cout_total_dh_j", 1) }} avec la prévision naïve et {{ m("previsions", "donnees_privees", "Parfaite", "cout_total_dh_j", 1) }} avec une prévision parfaite. L'état du MDP contient la charge de la batterie, l'heure, le soleil et le prix, mais ni la prévision ni la saison. En hiver, la politique apprise perd contre une règle simple (D7).
{% set H = "hiver" %}
- **Ce que les vérifications ont montré.** Coût du quartier en hiver : {{ verif(H, "cout_total_dh_j", 1, saison=H, table="B1 tarif") }} DH par jour avec la règle B1, {{ verif(H, "cout_total_dh_j", 1, saison=H, table="commune, avec prime") }} avec la table actuelle. Sans la prime de réserve, la table descend à {{ verif(H, "cout_total_dh_j", 1, saison=H, table="commune, sans prime") }} : la prime explique une partie de l'écart. Une table apprise sur l'hiver seul, avec autant de journées, monte à {{ verif(H, "cout_total_dh_j", 1, saison=H, table="de saison, plus de jours, avec prime") }} : **ajouter la saison seule n'aide pas**. Le reste de l'écart est inexpliqué.
- **Proposition.** Ajouter à l'état le soleil prévu pour le lendemain (non testé) et régler la prime de réserve, puis réentraîner. Ne plus compter sur la saison.
- **Mesures.** Coût par saison face à B1 ; écart entre prévision naïve, fédérée et parfaite.
- **Réussite.** B3 fait au moins aussi bien que B1 en hiver, sans perdre son avance en été.
- **Risque.** Seuls {{ rl.etats_observes }} des {{ rl.etats }} états actuels sont observés : un état plus grand demande plus de journées d'apprentissage.
- **Où.** `learning/rl/mdp.py`, `traces.py`, `policy.py`.

### E. Relance des messages perdus

Avec 5 % de messages perdus, le quartier paie {{ fr(100 * (m_brut(P, ETE, "5 % perdus", "cout_total_dh_j") / base - 1)) }} % de plus ; avec 20 %, {{ fr(100 * (m_brut(P, ETE, "20 % perdus", "cout_total_dh_j") / base - 1)) }} % de plus. Ajouter un accusé de réception et une relance, puis comparer le gain au nombre de messages supplémentaires.

### F. Coût complet de la triche

Avec la réputation, les pertes directes des voisins tombent à {{ m("triche", "tricheurs", "Avec réputation", "pertes_triche_dh_j", 1) }} DH par jour. Mais le quartier paie encore {{ m("triche", "tricheurs", "Avec réputation", "cout_total_dh_j") }} DH par jour, contre {{ m("triche", "tricheurs", "Sans tricheur", "cout_total_dh_j") }} sans tricheur. Publier ce coût, et ajouter la collusion de deux vendeurs.

Surveiller aussi les gros vendeurs. Une maison qui ment de 10 % sur son prix y perd en moyenne, mais la batterie commune gagnerait {{ verif("mensonge", "gain_commune_dh_j", 1, mensonge_pct=40) }} DH de plus par jour en demandant 40 % de plus.

### G. Blackouts plus difficiles

{% set DUR = "hiver nuageux, 24 h" %}
**En partie mesuré.** La campagne ne teste que l'été, par ciel clair, pendant 6 heures. Les vérifications ajoutent l'hiver nuageux et 24 heures. Avec 60 kWh, tout le vital est servi pendant 6 heures d'hiver nuageux et 24 heures d'été. Pour 24 heures d'hiver nuageux, on tombe à {{ verif("reserve", "vital_servi_pct", condition=DUR, kwh=60) }} % ({{ verif("reserve", "vital_servi_pire_pct", condition=DUR, kwh=60) }} % dans le pire tirage).

Il reste à essayer 48 heures, à trouver la durée exacte où le vital commence à manquer, et à mieux économiser la réserve.

### H. Taille de la batterie commune

Au taux d'équipement actuel, une batterie de 30 kWh coûte {{ fr(t30) }} DH par jour au quartier, contre {{ fr(t60) }} pour les 60 kWh choisis, équipements compris. **La réserve de blackout justifie les 60 kWh**, et c'est maintenant mesuré : c'est la plus petite taille essayée qui sert tout le vital pendant 6 heures d'hiver nuageux. Avec 30 kWh, on en sert {{ verif("reserve", "vital_servi_pct", condition="hiver nuageux, 6 h", kwh=30) }} %.

Proposition : garder 60 kWh et écrire cette raison dans le cahier des charges.

## Priorité 3 : nouveautés

- **I. Plusieurs quartiers reliés.** Chaque quartier garde son marché et négocie son surplus avec les autres. C'est l'ajout le plus fort pour le thème « distribué », et le plus long.
- **J. Scénario Ramadan.** La consommation se déplace vers le ftour et le shour. Le scénario est parlant et propre au Maroc, mais ses profils seraient des hypothèses `[HYP]`.
- **K. Assistant en langage naturel.** « Pourquoi ma facture a-t-elle monté ? » Agréable en démo, mais peu lié au cours : déconseillé pour l'instant.

## Recommandation

1. Faire **A, C et D**.
2. Ajouter **B, la fin de G et J** s'il reste du temps. B passe en priorité 2 : sa piste principale, la saison, n'a rien donné.
3. Si la soutenance est très proche, se limiter à **A** : les mesures de G et H sont déjà utilisables à l'oral.

B et D peuvent ne pas donner le gain espéré : le résultat sera publié dans tous les cas.

## Ce qui changerait

- **Cahier des charges, version 1.1** : problème P11, sections F5, F8, F9, F11 et §7.1, nouveaux scénarios et critères d'acceptation.
- **Résultats** : `make train` pour B, puis `make experiments` et `make report`. Les chiffres des rapports et du guide de soutenance changeront.
- **Ce document** : ses chiffres sont régénérés par `make report`. Une fois une amélioration réalisée, son constat devra être réécrit.
