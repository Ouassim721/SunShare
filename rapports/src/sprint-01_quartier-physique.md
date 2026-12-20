---
title: "Sprint 1 : le quartier physique"
subtitle: "Soleil, consommation, batteries, réseau : le statu quo mesuré"
date: 2026-12-20
---
> **Résumé.** Le quartier produit, consomme et échange avec le réseau, avec un bilan d'énergie exact à chaque pas. Le statu quo perd {{ m("configurations", ETE, "C1", "energie_perdue_kwh") }} kWh de soleil par jour d'été : c'est le problème de départ.

# Objectifs et statut

| Objectif | Statut |
|---|---|
| Quartier paramétrable de 24 à 40 bâtiments (F1) | fait : 28, 40 et 500 bâtiments |
| Production solaire avec pvlib et PVGIS (F2) | fait, pour Safi |
| Consommation réelle et appareils flexibles (F3) | fait, à partir du jeu UCI |
| Réseau, transformateur, loi 82-21 | fait |
| Configurations C0 et C1 | fait |
| Énergie conservée (test) | fait |

# Ce qui a été construit

- **Le soleil** (`energy/solar.py`) : rayonnement d'une année type à Safi (PVGIS), position du soleil et rendement des panneaux calculés par pvlib.
- **Les foyers** (`energy/loads.py`) : journées réelles au quart d'heure, mises à l'échelle de chaque foyer ; climatisation selon la température extérieure.
- **Les appareils flexibles** (`energy/appliances.py`) : chauffe-eau, lave-linge, voiture, pompe, chacun avec sa fenêtre de confort.
- **Le réseau** (`energy/grid.py`) : tarif horaire et plafond d'injection de 20 %.

![Le quartier aujourd'hui, à 13 h](docs/images/acte1.png "90%")

# Décisions

ADR-004 (journée de 7 h à 7 h), ADR-005 (loi 82-21), ADR-006 (même tarif pour tous).

# Lien avec le cours

**Objet ou agent ?** Un panneau, une batterie ou un compteur sont des **objets** : ils obéissent. `energy/` ne contient que des objets. Les **agents** décident, et vivent dans `agents/`. Cette séparation suit la définition du cours SMA.

# Résultats

{{ table("configurations", ETE, [("Soleil utilisé (%)", "autoconsommation_pct", 0), ("Soleil perdu (kWh)", "energie_perdue_kwh", 0), ("Pointe du soir (kW)", "pointe_soir_kw", 1), ("Coût (DH)", "cout_total_dh_j", 0)], ["C0", "C1", "C2"]) }}

Avec ou sans panneaux, la pointe du soir est presque la même : le soleil ne résout rien après 18 h. C'est la courbe du canard.

![La pointe du soir dans le statu quo](docs/images/acte1_soir.png "90%")

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| Le plafond de 20 % est annuel, la démo dure un jour | cumul glissant : injection totale sous 20 % de la production totale |
| Données UCI incomplètes | journées trouées écartées |
| Journée coupée à minuit | journée de 7 h à 7 h, pour voir la recharge de nuit |

# Fonctions clés

{{ code("src/sunshare/energy/grid.py", "NationalGrid.export_allowance") }}

La règle de la loi, en trois lignes. Au-delà, le surplus est perdu.

{{ code("src/sunshare/metrics/energy.py", "conservation_error") }}

Tout ce qui entre doit sortir : production, décharge, achats d'un côté ; consommation, charge, ventes, pertes de l'autre. Les tests exigent un écart nul, à la précision de calcul près, dans toutes les configurations.

# Questions probables

**Vos données sont-elles marocaines ?** Le soleil et les tarifs, oui. Les courbes de consommation viennent d'un foyer français, adaptées en niveau, car aucun jeu marocain public n'a été trouvé. C'est une limite écrite.

**kW ou kWh ?** Les puissances sont en kW, les énergies en kWh. Un quart d'heure à 4 kW fait 1 kWh. Le nom de chaque variable porte son unité.

# Points en suspens

Le ramadan et les jours fériés ne sont pas modélisés.
