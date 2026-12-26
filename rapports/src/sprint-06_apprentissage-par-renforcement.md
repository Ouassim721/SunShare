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
| Récompense | ce que la batterie rapporte au quartier par rapport à ne rien faire : achats évités, moins **usure**, moins risque de coupure |
| Gamma | 0,99 par heure (0,9 dans le TP) |

![La politique optimale (à gauche) et la politique apprise (à droite)](docs/images/figures/d7_politiques.png "100%")

On lit la carte de gauche ainsi, heure par heure :

- **le matin**, la maison vend ce qui reste dans la batterie : le soleil arrive ;
- **de 15 h à 19 h**, la batterie se remplit, juste avant la pointe ;
- **de 19 h à 22 h**, elle vend aux voisins, au moment où le réseau est le plus cher ;
- **la nuit**, elle attend : l'énergie du réseau est bon marché, la décharger userait la batterie pour rien.

Personne n'a écrit cette stratégie : elle sort du calcul. La carte de droite, apprise par essais, est plus bruitée. Dans beaucoup de cases, plusieurs actions rapportent presque autant, et certaines situations sont rares.

# Décisions

ADR-011 (décision horaire, énergie en fraction de la capacité). ADR-020 (version 2 : la batterie apprend pour le quartier et voit plus loin).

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

**Sur des journées jamais vues** (ce que la batterie rapporte par rapport à ne rien faire, en DH par kWh de capacité et par jour ; plus grand = meilleur) :

| Politique | Gain | Cycles par jour |
|---|---|---|
{% for name, row in politiques.iterrows() %}
| {{ name }} | {{ fr(row.gain_dh_par_kwh_j, 3) }} | {{ fr(row.cycles_j, 2) }} |
{% endfor %}

La programmation dynamique garde une petite avance : elle connaît les probabilités du modèle. Le Q-Learning s'en approche sans elles.

**Dans le quartier complet**, pendant 10 jours, sur {{ chaine[6].seeds }} tirages :

![Coût total et usure, par politique](docs/images/figures/d7_batteries.png "100%")

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| Avec un pas de 15 minutes, l'agent ne voyait pas le soir | une décision par heure (ADR-011) |
| Politiques PD et QL identiques dans seulement {{ fr(100 * rl.accord_ql_pd) }} % des cas | beaucoup d'actions se valent ; mesurées par leur coût, {{ fr(100 * rl.ql_quasi_optimal) }} % des choix sont optimaux ou presque |
| L'arrondi du niveau de batterie créait de l'énergie | la probabilité est partagée entre les deux niveaux voisins |
| Avec gamma = 0,9, la batterie se vidait le matin au lieu d'attendre la pointe | gamma = 0,99 (ADR-020) |
| Le Q-Learning donnait un résultat différent à chaque essai | pas d'apprentissage qui diminue à chaque visite ; récompense limitée à ce que la batterie contrôle |

# Fonctions clés

{{ code("src/sunshare/learning/rl/dynamic_programming.py", "value_iteration") }}

{{ code("src/sunshare/learning/rl/dynamic_programming.py", "policy_iteration") }}

{{ code("src/sunshare/learning/rl/q_learning.py", "evaluate_policy") }}

Aucune exploration ici : on mesure la politique apprise sur des journées de test séparées.

# Questions probables

**Pourquoi apprendre, si la programmation dynamique donne l'optimum ?** Elle exige de connaître les probabilités. Une vraie maison ne les a pas ; elle n'a que son expérience. Le Q-Learning atteint presque le même résultat sans ce modèle.

**Pourquoi 0,99 pour gamma, et pas 0,9 comme dans le TP ?** Avec une décision par heure et 0,9, un dirham gagné dans huit heures ne compte plus que 0,43 : la batterie devient myope. Avec 0,99, il compte 0,92. L'essai avec 0,9 est refait à chaque campagne : il coûte plus cher dans les deux saisons.

**Et le RL fédéré ?** Les maisons partagent leurs tables Q, pas leurs données. Le résultat est entre celui d'une maison seule et celui de l'apprentissage commun. Il sert de comparaison : la table utilisée en C6 est celle de l'apprentissage commun, faite sur les journées de toutes les maisons réunies.

# Points en suspens

En hiver, la règle B1 reste un peu meilleure ({{ duel("batteries", "usure_batteries (hiver)", "B3 Q-Learning", "B1 tarif", "cout_total_dh_j") }} pour la politique apprise). Une table par saison a été essayée : elle n'aide pas. Sans le lissage de la nuit, la politique apprise gagnerait ({{ contexte("hiver", "Sans lissage") }}) : elle a été apprise dans un quartier où ce lissage n'existe pas.
