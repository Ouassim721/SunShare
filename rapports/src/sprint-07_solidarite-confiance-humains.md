---
title: "Sprint 7 : solidarité, confiance, humains"
subtitle: "Partager justement (P4), écarter les tricheurs (P6), composer avec les habitants (P10)"
date: 2026-12-20
---
> **Résumé.** Le marché seul augmente les inégalités ; la solidarité divise par plus de deux l'effort des foyers modestes. Les tricheurs sont écartés dès leur premier mensonge. Les agents font mieux que des habitants qui oublient.

# Objectifs et statut

| Objectif | Statut |
|---|---|
| Prix social, don, batterie commune, indice de Gini (F9) | fait |
| Tricheurs, réputation, exclusion, pénalités (F10) | fait ; collusion non réalisée (COULD) |
| Foyers humains et adhésion partielle (F12) | fait |

# Ce qui a été construit

- **Le guichet solidaire** (`solidarity/desk.py`) sert les foyers dont l'effort est trop élevé avant l'ouverture du marché : don, prix social, batterie commune. La règle est dans `solidarity/targeting.py`.
- **Le compteur vérificateur** (`trust/verification.py`) compare l'énergie promise et l'énergie livrée, puis met à jour la réputation.
- **Le foyer humain** (`agents/human_household.py`) suit ses habitudes, écoute une partie des conseils, et oublie parfois.

![Acte 4 : la solidarité en violet](docs/images/acte4_dons.png "90%")

![Acte 6 : trois tricheurs repérés](docs/images/acte6_exclus.png "90%")

# Décisions

ADR-009 (mesurer l'équité par le taux d'effort), ADR-014 (l'acte 4 utilise un autre quartier), ADR-016 (dons regroupés), ADR-021 (version 2 : aider selon l'effort réel, sans liste fixe).

# Lien avec le cours

- **Négociation coopérative** : la solidarité passe avant le marché (`SolidarityDesk.run_round`).
- **Engagement et rupture d'engagement** : COMMIT, puis vérification par le compteur (`SmartMeterAgent.verify`).
- **Agent réactif** : le foyer humain suit ses habitudes, sans anticiper (`HumanHouseholdAgent`).

# Résultats

**Équité**, quartier inégal :

{{ table("solidarite", "quartier_inegal", [("Gini de l'effort", "gini_effort", 2), ("Effort modestes (%)", "effort_modeste_pct", 1), ("Effort moyens (%)", "effort_moyen_pct", 1), ("Effort aisés (%)", "effort_aise_pct", 1), ("Facture des producteurs (DH/j)", "facture_producteurs_dh_j", 2)]) }}

**Le compromis.** La solidarité coûte aux producteurs {{ fr(m_brut("solidarite", "quartier_inegal", "Les trois (C6)", "facture_producteurs_dh_j") - m_brut("solidarite", "quartier_inegal", "Sans solidarité", "facture_producteurs_dh_j"), 2) }} DH par jour. Ils restent très loin de leur facture d'aujourd'hui : installer des panneaux reste intéressant.

La batterie commune est le mécanisme le plus efficace. Les trois ensemble donnent le Gini le plus bas après solidarité. « Liste fixe » est l'ancienne règle : elle aidait autant les modestes, mais laissait les foyers moyens avec l'effort le plus lourd.

**Confiance** :

{{ table("triche", "tricheurs", [("Pertes des voisins (DH/j)", "pertes_triche_dh_j", 1), ("Tricheurs exclus", "tricheurs_exclus", 1), ("Innocents exclus", "innocents_exclus", 0), ("Soleil utilisé (%)", "autoconsommation_pct", 0)]) }}

**Humains** :

{{ table("humains", "adhesion_humaine", [("Facture moyenne (DH/j)", "facture_moyenne_dh_j", 2), ("Pointe du soir (kW)", "pointe_soir_kw", 1), ("Soleil utilisé (%)", "autoconsommation_pct", 0), ("Confort respecté (%)", "confort_respecte_pct", 0)]) }}

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| Le Gini des factures montait quand on aidait les modestes | leurs factures sont déjà les plus petites : on mesure l'effort, c'est-à-dire la part du revenu |
| Dans le quartier de la démo, la solidarité faisait monter l'indice | aide selon l'effort réel (ADR-021) : l'indice ne monte plus, mais sa baisse n'est pas établie ({{ duel("solidarite", "histoire_soutenance", "Les trois (C6)", "Sans solidarité", "gini_effort") }}) |
| Un foyer aidé laissait sa propre batterie pleine | il doit d'abord utiliser sa batterie |
| Un tricheur exclu avant d'avoir triché | il se rétractait trop tôt ; corrigé et testé |

# Fonctions clés

{{ code("src/sunshare/trust/reputation.py", "ReputationRegistry.update") }}

La confiance suit la part livrée. Sous le seuil, l'exclusion double à chaque récidive ; au retour, l'agent est à l'essai.

{{ code("src/sunshare/metrics/fairness.py", "gini") }}

{{ code("src/sunshare/agents/human_household.py", "HumanHouseholdAgent.plan_day") }}

L'habitant suit parfois le conseil, avec du retard, et oublie parfois.

# Questions probables

**La solidarité est-elle imposée ?** Le don est volontaire, maison par maison. Le prix social et la batterie commune sont des règles du quartier, affichées et réglables.

**Que se passe-t-il si un compteur tombe en panne ?** Le vendeur honnête perdrait sa réputation. C'est une limite : il faudrait un recours humain.

# Points en suspens

Les tricheurs qui s'entendent entre eux ne sont pas étudiés.
