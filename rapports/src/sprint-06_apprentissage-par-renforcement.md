---
title: "Sprint 6 : apprentissage par renforcement"
subtitle: "Une batterie qui apprend à ne pas trop travailler (P7)"
date: 2026-12-20
---
> **Résumé.** La gestion d'une batterie est écrite comme un MDP, calculée par programmation dynamique et apprise par Q-Learning. En été, la politique apprise bat la règle de base dans {{ duel("batteries", "usure_batteries (ete)", "B3 Q-Learning", "B0 immédiate", "cout_total_dh_j") }}. En hiver, une règle simple fait un peu mieux.

# Objectifs et statut

| Objectif | Statut |
|---|---|
| MDP documenté : états, actions, transitions, récompense | fait |
| Value Iteration et Policy Iteration | fait, mêmes politiques |
| Carte de politique | fait, visible dans l'interface |
| Q-Learning (B3) | fait |
| Comparaison et usure | fait |
| RL fédéré (SHOULD) | fait |

# Ce qui a été construit

| Élément | Choix |
|---|---|
| États | niveau (10) x heure (24) x soleil (3) x prix (3) = {{ fr(rl.etats) }} états, dont {{ rl.etats_observes }} rencontrés |
| Actions | charger, décharger pour soi, vendre, attendre |
| Transitions | physique de la batterie ; soleil et prix estimés sur des simulations |
| Récompense | ventes, moins achats, moins **usure**, moins risque de coupure |
| Gamma | 0,9 par heure, comme dans le TP |

![La politique optimale (à gauche) et la politique apprise (à droite)](docs/images/figures/d7_politiques.png "100%")

On lit la carte de gauche ainsi, heure par heure :

- **au milieu de la journée**, la maison vend son soleil directement aux voisins, sans passer par la batterie : pas d'usure ;
- **de 16 h à 19 h**, la batterie se remplit, juste avant la pointe ;
- **le soir et la nuit**, elle sert la maison et les voisins ;
- **presque vide**, elle attend, pour garder une réserve en cas de coupure.

Personne n'a écrit cette stratégie : elle sort du calcul. La carte de droite, apprise par essais, est plus bruitée. Dans beaucoup de cases, plusieurs actions rapportent presque autant, et certaines situations sont rares.

# Décisions

ADR-011 (décision horaire, énergie en fraction de la capacité).

# Lien avec le cours

| Notion | Dans le code |
|---|---|
| MDP (S, A, P, R, gamma) | `learning/rl/mdp.py`, `BatteryMDP` |
| Équation de Bellman | `dynamic_programming.py`, `q_values` |
| Value Iteration, Policy Iteration | `value_iteration`, `policy_iteration` |
| Q-Learning, epsilon-glouton | `q_learning.py`, `train_q_learning`, `epsilon_at` |
| Phase d'évaluation séparée | `q_learning.py`, `evaluate_policy` |

# Résultats

**Les deux algorithmes du cours s'accordent.** Value Iteration converge en {{ rl.iterations_valeur }} itérations, Policy Iteration en {{ rl.iterations_politique }}, vers la même politique ({{ fr(100 * rl.accord_vi_pi) }} % des états).

**Sur des journées jamais vues** (gain en DH par kWh de capacité et par jour ; c'est un coût, donc plus proche de zéro = meilleur) :

| Politique | Gain | Cycles par jour |
|---|---|---|
{% for name, row in politiques.iterrows() %}
| {{ name }} | {{ fr(row.gain_dh_par_kwh_j, 3) }} | {{ fr(row.cycles_j, 2) }} |
{% endfor %}

Le Q-Learning dépasse très légèrement la programmation dynamique. Ce n'est pas une erreur : la programmation dynamique est optimale pour le **modèle** estimé, pas pour la réalité, qui est plus riche.

**Dans le quartier complet**, pendant 10 jours, sur {{ chaine[6].seeds }} tirages :

![Coût total et usure, par politique](docs/images/figures/d7_batteries.png "100%")

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| Avec un pas de 15 minutes, l'agent ne voyait pas le soir | une décision par heure (ADR-011) |
| Politiques PD et QL identiques dans seulement {{ fr(100 * rl.accord_ql_pd) }} % des cas | beaucoup d'actions se valent ; mesurées par leur coût, {{ fr(100 * rl.ql_quasi_optimal) }} % des choix sont optimaux ou presque |
| L'arrondi du niveau de batterie créait de l'énergie | la probabilité est partagée entre les deux niveaux voisins |

# Fonctions clés

{{ code("src/sunshare/learning/rl/dynamic_programming.py", "value_iteration") }}

{{ code("src/sunshare/learning/rl/dynamic_programming.py", "policy_iteration") }}

{{ code("src/sunshare/learning/rl/q_learning.py", "evaluate_policy") }}

Aucune exploration ici : on mesure la politique apprise sur des journées de test séparées.

# Questions probables

**Pourquoi apprendre, si la programmation dynamique donne l'optimum ?** Elle exige de connaître les probabilités. Une vraie maison ne les a pas ; elle n'a que son expérience. Le Q-Learning atteint presque le même résultat sans ce modèle.

**Pourquoi 0,9 pour gamma ?** C'est la valeur du TP. Avec une décision par heure, un dirham dans huit heures compte encore 0,43 : midi voit le soir.

**Et le RL fédéré ?** Les maisons partagent leurs tables Q, pas leurs données. Le résultat est entre celui d'une maison seule et celui de l'apprentissage commun. Il sert de comparaison : la table utilisée en C6 est celle de l'apprentissage commun, faite sur les journées de toutes les maisons réunies.

# Points en suspens

En hiver, la règle B1 reste un peu meilleure. Une politique par saison serait une amélioration simple.
