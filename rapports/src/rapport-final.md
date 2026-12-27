---
title: "SunShare, rapport final"
subtitle: "Un quartier solaire qui s'organise seul, sans chef et sans espionner ses habitants"
date: 2026-12-20
outline: true
---
> **En bref.** SunShare simule un quartier de Safi (Maroc) où chaque maison est un agent autonome. Les maisons échangent leur soleil, évitent de surcharger le transformateur, aident les foyers modestes et gardent le centre de santé alimenté pendant une panne. Part du soleil utilisée sur place un jour d'été : {{ m("configurations", ETE, "C1", "autoconsommation_pct") }} % aujourd'hui, {{ m("configurations", ETE, "C6", "autoconsommation_pct") }} % avec SunShare.

![Le quartier à 13 h : les voisins échangent leur soleil (flux verts)](docs/images/acte2.png "100%")

# Les objectifs

| | Objectif | Verdict | Preuve |
|---|---|---|---|
{% for o in objectifs %}
| {{ o.code }} | {{ o.goal }} | **{{ o.verdict }}** | {{ o.proof }} |
{% endfor %}

Chaque verdict est calculé par une règle écrite dans `experiments/objectives.py` : un objectif n'est « atteint » que si l'avantage est établi dans tous les cas prévus. Établi veut dire que l'intervalle de confiance à 95 % de l'écart exclut zéro et que le test de Wilcoxon, corrigé pour le nombre de tests (Holm), est sous 5 %.

# Pourquoi l'intelligence artificielle distribuée

Le problème est distribué par nature, pour quatre raisons :

- **les décideurs sont indépendants** : chaque foyer a sa facture, son confort et ses valeurs ;
- **les données sont privées** : une courbe de consommation raconte la vie d'une famille ;
- **un centre est fragile** : il tombe précisément le jour où l'on a besoin de lui ;
- **le nombre de foyers est grand**, et les décisions reviennent tous les quarts d'heure.

Nous avons quand même réalisé la version centralisée (C3). Elle sert de référence : sans elle, on ne saurait pas ce que coûte la décentralisation.

# Le système

## Un agent hybride par maison

| Couche | Rôle | Dans le code |
|---|---|---|
| Réactive | sécurité : batterie jamais trop vidée, eau chaude à l'heure, blackout | `HouseAgent.running_tasks`, `EnergyAgent.settle` |
| Croyances | prévisions de charge, de soleil et de prix | `Beliefs`, `HouseAgent.start_day` |
| Désirs | facture basse, confort, solidarité | `configs/default.yaml`, préférences du foyer |
| Intentions | plan des appareils sur 24 h, stratégie de batterie | `plan_tasks`, `LearnedPolicy.decide` |

## Les sept configurations comparées

| Code | Nom | Ce qu'elle montre |
|---|---|---|
| C0 | Sans solaire | la référence de facture et de CO₂ |
| C1 | Statu quo, loi 82-21 | le gaspillage de midi |
| C2 | Batteries individuelles | mieux, mais chacun pour soi |
| C3 | Agrégateur central | l'efficacité maximale, sans vie privée |
| C4 | Partage naïf | l'effet rebond |
| C5 | Agents coordonnés | plus de surcharge |
| C6 | SunShare complet | solidarité, confiance, fédéré, îlotage |

## Les technologies

- **Mesa** fait avancer le quartier par pas de 15 minutes.
- **SPADE** transporte les mêmes messages par XMPP. Sur {{ spade[1].pas }} pas, les deux transports donnent exactement les mêmes {{ spade[1].echanges }} échanges ({{ fr(spade[1].ms_par_message, 1) }} ms par message en XMPP, {{ fr(spade[0].ms_par_message, 2) }} ms en local).
- **Ray** sert trois fois : acteurs pour l'apprentissage fédéré, tâches pour les campagnes, Ray Tune pour le dimensionnement.
- **FastAPI, WebSocket et React** pour l'interface, dessinée en SVG sans bibliothèque de graphiques.

# Les résultats

## Un jour d'été

{{ table("configurations", ETE, [("Soleil utilisé (%)", "autoconsommation_pct", 0), ("Soleil perdu (kWh)", "energie_perdue_kwh", 0), ("Pointe du soir (kW)", "pointe_soir_kw", 1), ("Pointe sur 24 h (kW)", "pointe_jour_kw", 1), ("Surcharge (h)", "surcharge_h", 2), ("Coût du quartier (DH)", "cout_total_dh_j", 0), ("CO₂ (kg)", "co2_kg_j", 0)]) }}

## Un jour d'hiver

{{ table("configurations", HIVER, [("Soleil utilisé (%)", "autoconsommation_pct", 0), ("Soleil perdu (kWh)", "energie_perdue_kwh", 0), ("Pointe du soir (kW)", "pointe_soir_kw", 1), ("Pointe sur 24 h (kW)", "pointe_jour_kw", 1), ("Surcharge (h)", "surcharge_h", 2), ("Coût du quartier (DH)", "cout_total_dh_j", 0), ("CO₂ (kg)", "co2_kg_j", 0)]) }}

L'agrégateur central C3 reste le moins cher, mais il connaît l'avenir : c'est une limite théorique. Face à une IA centralisée qui doit prévoir, comme nous, le coût du quartier est de {{ m("concurrents", ETE, "C6", "cout_total_dh_j", 1) }} DH contre {{ m("concurrents", ETE, "C3R", "cout_total_dh_j", 1) }} en été (écart non établi) et de {{ m("concurrents", HIVER, "C6", "cout_total_dh_j", 1) }} contre {{ m("concurrents", HIVER, "C3R", "cout_total_dh_j", 1) }} en hiver : là, elle gagne. SunShare a pour lui une pointe sur 24 h bien plus basse ({{ m("concurrents", ETE, "C6", "pointe_jour_kw", 1) }} kW contre {{ m("concurrents", ETE, "C3R", "pointe_jour_kw", 1) }} en été), aucune courbe collectée, et pas de serveur dont tout dépend : si un service commun tombe, les maisons élisent un remplaçant.

![La courbe du canard, moyenne des journées d'été](docs/images/figures/d2_canard.png "78%")

## Cinq marchés, un même quartier

![Performance, messages et vie privée](docs/images/figures/p9_marches.png "78%")

Le carnet d'ordres commun (tableau noir) est le meilleur compromis : presque l'efficacité du centralisé, aucune donnée privée, peu de messages.

## La batterie : calculer ou apprendre

Le même problème est résolu par programmation dynamique et par Q-Learning. Sur des journées jamais vues, les deux donnent presque le même gain : {{ fr(politiques.loc["Programmation dynamique", "gain_dh_par_kwh_j"], 3) }} et {{ fr(politiques.loc["Q-Learning", "gain_dh_par_kwh_j"], 3) }} DH par kWh de capacité et par jour, contre {{ fr(politiques.loc["Règle simple (B0)", "gain_dh_par_kwh_j"], 3) }} pour la règle simple (ce que la batterie rapporte par rapport à ne rien faire : plus grand = meilleur). Le Q-Learning choisit une action optimale, ou presque, dans {{ fr(100 * rl.ql_quasi_optimal) }} % des situations rencontrées.

## Quelle taille de batterie commune ?

{% set retenu = taille.essais | selectattr("kwh", "equalto", 60) | selectattr("pv", "equalto", 1.0) | first %}
{% set sans = taille.essais | selectattr("kwh", "equalto", 0) | selectattr("pv", "equalto", 1.0) | first %}
{% set petite = taille.essais | selectattr("kwh", "equalto", 30) | selectattr("pv", "equalto", 1.0) | first %}
Ray Tune a testé {{ taille.essais | length }} combinaisons de batterie commune et de toits équipés. Avec les toits d'aujourd'hui, la batterie commune ne s'amortit pas : {{ fr(petite.cout_dh_j) }} DH par jour avec 30 kWh et {{ fr(retenu.cout_dh_j) }} avec 60 kWh, notre choix, contre {{ fr(sans.cout_dh_j) }} sans batterie. Elle se justifie seulement par ce que ce coût ne compte pas : l'équité (Gini de {{ fr(sans.gini_effort, 2) }} à {{ fr(retenu.gini_effort, 2) }}) et la réserve pendant un blackout.

![Coût, autonomie et équité selon le dimensionnement](docs/images/figures/dimensionnement.png "100%")

# Le lien avec le cours

| Notion | Où la voir |
|---|---|
| Agent hybride (forme choisie : BDI) | `agents/house.py`, `HouseAgent` |
| Agent réactif, agent cognitif | `agents/human_household.py`, `agents/transformer_agent.py` |
| FIPA-ACL et engagement COMMIT | `communication/acl.py`, `ACLMessage` |
| Négociation un-à-plusieurs (forme choisie : Contract Net) | `protocols/flexibility_cfp.py`, `protocols/bilateral_cnp.py` |
| Tableau noir | `agents/market_agent.py`, `MarketAgent` |
| Négociation coopérative | `solidarity/desk.py`, `protocols/islanding.py` |
| Confiance | `trust/reputation.py`, `ReputationRegistry` |
| Client-serveur, P2P, gossip | `agents/aggregator.py`, `market/consensus.py` |
| Parameter Server | `learning/federated/parameter_server.py` |
| MDP, Bellman, Value et Policy Iteration | `learning/rl/mdp.py`, `dynamic_programming.py` |
| Q-Learning | `learning/rl/q_learning.py`, `train_q_learning` |
| Ray : tâches, acteurs, Tune | `experiments/runner_ray.py`, `sizing_tune.py` |

La correspondance complète est dans `docs/tracabilite_cours.md`.

# L'impact

- **Pour les foyers.** Facture moyenne d'un jour d'été : {{ m("configurations", ETE, "C1", "facture_moyenne_dh_j", 2) }} DH aujourd'hui, {{ m("configurations", ETE, "C6", "facture_moyenne_dh_j", 2) }} DH avec SunShare. Les foyers modestes y gagnent aussi.
- **Pour le réseau.** Plus de surcharge : le renforcement du transformateur peut attendre.
- **Pour le climat.** Le quartier émet {{ m("configurations", ETE, "C6", "co2_kg_j") }} kg de CO₂ par jour d'été, contre {{ m("configurations", ETE, "C1", "co2_kg_j") }} aujourd'hui.
- **Pour l'emploi.** La transition déplace des métiers : installation, maintenance, animation de communautés énergétiques. Analyse dans `docs/impact.md`.

# Les limites

1. **Le droit.** La loi 82-21 ne prévoit pas la vente entre voisins. SunShare montre ce que l'autoconsommation collective pourrait apporter.
2. **Les données.** La forme des journées vient d'un foyer français (UCI), adaptée en niveau. Aucune courbe marocaine publique n'a été trouvée.
3. **Le réseau.** On suit des puissances, pas des tensions ni des pertes en ligne.
4. **L'équité.** Un seul indice ne dit pas tout : dans le quartier de la démo, l'effort des modestes baisse nettement, mais la baisse du Gini n'est pas établie.
5. **L'apprentissage.** Il apporte quelques pour cent en été ; en hiver, une règle simple fait un peu mieux. La table est apprise pour un prix de batterie donné : si ce prix change, son avance disparaît. La table de batterie utilisée est apprise sur les journées de toutes les maisons réunies, pas en fédéré.
6. **La vie privée.** Aucune courbe n'est envoyée, mais les ordres du marché d'un foyer sans panneaux ni batterie révèlent sa consommation.

# La suite possible

- Des données réelles d'un quartier marocain, avec l'accord des habitants.
- La confidentialité différentielle pour protéger aussi les paramètres échangés.
- Plusieurs quartiers qui s'entraident, avec un marché par quartier pour limiter les messages.
- Un essai sur de petits ordinateurs (un par maison), puisque les agents parlent déjà XMPP.
