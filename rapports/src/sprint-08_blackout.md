---
title: "Sprint 8 : blackout et résilience"
subtitle: "Quand le réseau tombe, le quartier tient (P8)"
date: 2026-12-20
---
> **Résumé.** Le réseau tombe à 19 h pour six heures. En pair à pair, {{ m("blackout", "blackout_soir", "C6, serveur en panne", "vital_servi_pct") }} % des besoins vitaux sont servis. Avec un serveur central en panne, {{ m("blackout", "blackout_soir", "C3, serveur en panne", "vital_servi_pct", 1) }} %.

# Objectifs et statut

| Objectif | Statut |
|---|---|
| Îlotage et priorités vitales (F11) | fait |
| Panne de l'agrégateur, en direct | fait : bouton dans l'interface |
| Réseau de messages dégradé | fait : pertes de 5 % et 20 % |

# Ce qui a été construit

Pendant la panne, le marché s'arrête. Chaque maison classe ses besoins : **vital**, **essentiel**, **confort**. Elle se sert d'abord, puis demande à ses voisins, du plus proche au plus lointain. Personne ne dirige.

![SunShare pendant le blackout](docs/images/acte7.png "90%")

![Le même blackout en centralisé, serveur en panne](docs/images/acte7_central.png "90%")

# Décisions

Les onduleurs classiques se coupent quand le réseau tombe (norme IEEE 1547). Sans îlotage, les panneaux ne servent donc à rien pendant la panne : le modèle respecte cette règle pour C1, C2, C4 et C5.

# Lien avec le cours

**Point unique de défaillance** (cours Architectures) : le centralisé marche très bien, jusqu'au jour où son serveur s'arrête. **Négociation coopérative** (cours SMA) : pendant la panne, il n'y a plus de prix, seulement un but commun.

# Résultats

{{ table("blackout", "blackout_soir", [("Vital servi (%)", "vital_servi_pct", 1), ("Heures tenues", "vital_heures_tenues", 1), ("Essentiel non servi (kWh)", "essentiel_non_servi_kwh", 1), ("Messages par pas", "messages_par_pas", 0)]) }}

**Et si des messages se perdent ?**

{{ table("pannes_reseau_messages", ETE, [("Coût (DH/j)", "cout_total_dh_j", 0), ("Soleil utilisé (%)", "autoconsommation_pct", 0), ("Confort respecté (%)", "confort_respecte_pct", 0)]) }}

Le système se dégrade doucement. Il ne s'arrête pas. Avec un accusé de réception et une relance, il ne se dégrade presque plus (version 2).

**Combien de temps tient-on ?** (version 2) Blackout de 72 heures, selon la réserve gardée chaque jour dans la batterie commune :

| Saison | Réserve | Premier manque, en moyenne (h) | Au pire (h) | Coût d'un jour normal (DH) |
|---|---|---|---|---|
{% for x in endurance.lignes %}
| {{ x.saison }} | {{ x.reserve_pct }} % | {{ "aucun" if x.vital_premier_manque_h >= endurance.duree_h else fr(x.vital_premier_manque_h, 1) }} | {{ "aucun" if x.premier_manque_pire_h >= endurance.duree_h else fr(x.premier_manque_pire_h, 1) }} | {{ fr(x.cout_normal_dh_j, 1) }} |
{% endfor %}

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| La batterie commune se vidait avant le matin | elle réserve de quoi tenir le vital jusqu'au lever du soleil |
| Trop de messages la nuit | on ne demande plus de confort quand il n'y a pas de soleil |

# Fonctions clés

{{ code("src/sunshare/communication/protocols/islanding.py", "run_islanding") }}

{{ code("src/sunshare/communication/protocols/islanding.py", "available_for") }}

Un voisin donne tout pour un besoin vital, sa marge pour un besoin essentiel, et seulement son soleil pour le confort.

# Questions probables

**Pourquoi le centralisé réussit-il si son serveur marche ?** Parce qu'il a la même énergie et les mêmes priorités. La différence n'est pas l'intelligence, c'est la fragilité.

**Le serveur tomberait-il vraiment ?** Il a besoin d'électricité et d'Internet, les deux choses qui manquent pendant un blackout.

# Points en suspens

Le passage réel en îlot demande des onduleurs adaptés. Leur coût n'est pas compté.
