# Du cours au code

Certains noms classiques ne figurent pas dans les supports de `cours/` : **Contract Net**, **CFP**, **BDI**, **enchère double** et **FedAvg**. Le cours en donne l'idée ; le tableau indique laquelle.

Chaque module commence par un commentaire qui cite la notion de cours et le problème traité. Les chemins partent de `src/sunshare/`.

## Systèmes multi-agents (Présentation SMA)

| Notion | Où | Ce qu'il faut regarder |
|---|---|---|
| Agent ou objet | `agents/` ou `energy/` | une batterie obéit, une maison décide |
| Autonomie, proactivité | `agents/house.py`, `HouseAgent.start_day` | la maison planifie sa journée sans qu'on le lui demande |
| Agent réactif | `agents/human_household.py`, `agents/critical_load.py` | habitudes et réflexes, sans anticipation |
| Agent cognitif (forme choisie : BDI) | `agents/base.py`, `Beliefs` ; `agents/transformer_agent.py`, `TransformerAgent.anticipate` | croyances, but, action avant le problème |
| Agent hybride | `agents/house.py` et `agents/base.py`, `EnergyAgent.settle` | plan (cognitif) et équilibre à chaque pas (réactif) |
| Speech acts, FIPA-ACL | `communication/acl.py`, `Performative`, `ACLMessage` | un message a une intention |
| Engagement (COMMIT) | `protocols/double_auction.py` et `agents/base.py`, `EnergyAgent.on_marche_accept_proposal` | le vendeur s'engage avant de livrer |
| Négociation un-à-plusieurs (forme choisie : Contract Net) | `protocols/flexibility_cfp.py`, `protocols/bilateral_cnp.py` | CFP, PROPOSE, ACCEPT ou REJECT |
| Tableau noir | `agents/market_agent.py`, `MarketAgent.clear` | un espace commun où l'on écrit et lit |
| Négociation compétitive | `market/double_auction.py`, `clear_double_auction` | chacun défend son prix |
| Négociation coopérative | `solidarity/desk.py`, `protocols/islanding.py` | un but commun |
| Confiance | `trust/reputation.py`, `trust/verification.py` | promis contre livré |
| Synchronisation, réseau imparfait | `communication/bus.py`, `communication/network.py` | délai borné, messages perdus |

## Architectures distribuées (Architectures)

| Notion | Où | Ce qu'il faut regarder |
|---|---|---|
| Mesa | `core/engine.py`, `NeighborhoodEngine.step` | un pas de simulation |
| SPADE, XMPP | `communication/spade_bus.py`, `SpadeBus` | les mêmes messages, sur un vrai serveur |
| Client-serveur | `agents/aggregator.py`, `market/centralized_lp.py` | optimal, mais point unique de défaillance |
| P2P | `protocols/bilateral_cnp.py`, `protocols/islanding.py` | aucun nœud indispensable |
| Exploration, k-means, silhouette, ACP, données non identiques | `experiments/household_data.py`, `notebooks/exploration.ipynb` | 4 443 vrais foyers de Londres |
| Gossip Learning | `learning/federated/gossip.py`, `mix` | tous reliés, c'est exactement la moyenne fédérée (test) |
| Accusé de réception, relance bornée | `communication/bus.py`, `send` | un doublon n'est traité qu'une fois |
| Agrégation sécurisée, attaque par inférence | `privacy/defenses.py`, `privacy/attacker.py` | aucune maison apprise n'est testée |
| Théorie des graphes : centralité, connectivité, valeurs propres | `graph/measures.py`, `experiments/graph_study.py` | étoile, anneau et graphe complet servent de tests (ADR-026) |
| Complexité en calcul et en messages | `experiments/complexity.py`, `slope` | temps du nœud le plus chargé, de 28 à 896 bâtiments |
| Théorie des jeux coopératifs, valeur de Shapley | `experiments/ablation.py`, `shapley` | la part de chaque brique, moyenne sur tous les ordres d'arrivée (ADR-025) |
| Tolérance aux pannes, élection de Bully | `coordination/election.py`, `run_election` ; `agents/service.py` | un vote à la majorité empêche deux élus quand des messages se perdent (ADR-023) |
| Gossip | `market/consensus.py`, `gossip_price` | le prix circule de voisin en voisin |
| Parameter Server | `learning/federated/parameter_server.py` | `pull`, `push`, synchrone ou asynchrone |
| Ray, tâches (`test_ray.py`) | `experiments/runner_ray.py`, `run_parallel` | une simulation par tâche |
| Ray, acteurs | `learning/federated/client.py`, `parameter_server.py` | une maison par acteur, avec ses données |
| Ray Tune | `experiments/sizing_tune.py` | une grille de 25 essais |
| Séquentiel ou parallèle (`test_seq.py`) | `experiments/runner_ray.py`, `benchmark` | même travail, temps comparés |

## Apprentissage automatique : la prévision de consommation (cahier des charges, F8)

Les agents planifient avec une prévision de la consommation de chaque maison (P2), et cette prévision ne doit rien révéler (P5).

| Notion | Où | Ce qu'il faut regarder |
|---|---|---|
| Apprentissage supervisé, régression | `learning/forecasting/features.py`, `make_features` et `make_targets` | entrées locales, sorties : le prochain quart d'heure et les 24 heures suivantes |
| Références naïves, avant tout apprentissage | `learning/forecasting/baselines.py`, `yesterday` et `weekly_mean` | « demain ressemble à hier » : le modèle appris doit faire mieux |
| Découpage entraînement, validation, test | `learning/forecasting/dataset.py`, en-tête | ordre chronologique, journées disjointes entre maisons : pas de fuite de données |
| Arbres de décision boostés (LightGBM) | `learning/forecasting/gbm.py`, `CentralGBM` | référence centralisée, entraînée sur les données de tous les foyers |
| Évaluation : MAE et RMSE | `learning/forecasting/evaluate.py`, `score` | toutes les méthodes jugées sur les mêmes journées de test |
| Phase d'apprentissage séparée de l'usage | `make train`, puis `learning/forecasting/service.py` | les agents chargent un modèle déjà entraîné |

## Apprentissage profond (cahier des charges, F8)

| Notion | Où | Ce qu'il faut regarder |
|---|---|---|
| Réseau de neurones à une couche cachée (ReLU) | `learning/forecasting/network.py`, `NumpyForecastNet` | prévision résiduelle : le réseau n'apprend que l'écart à l'habitude |
| Rétropropagation du gradient | `network.py`, `_gradients` | écrite à la main en numpy |
| Optimiseur Adam, mini-lots, régularisation | `network.py`, `train` | `learning_rate`, `batch`, `decay` |
| Réseau récurrent LSTM (PyTorch) | `learning/forecasting/lstm.py`, `CentralLSTM` | lit la semaine passée heure par heure ; sert de comparaison |

## Apprentissage fédéré (Architectures : Parameter Server ; cahier des charges, F8)

| Notion | Où | Ce qu'il faut regarder |
|---|---|---|
| Apprentissage fédéré | `learning/federated/client.py`, `FederatedClient.train` | la maison apprend sur SES données et ne renvoie que des paramètres |
| Parameter Server : `pull` et `push` | `learning/federated/parameter_server.py`, `ParameterServer` | le serveur garde les paramètres globaux, jamais les données |
| Moyenne du Parameter Server (forme choisie : FedAvg) | `parameter_server.py`, `federated_average` | moyenne pondérée par le nombre d'exemples de chaque maison |
| Synchrone ou asynchrone | `parameter_server.py`, `push_all` et `push_one` | asynchrone : une mise à jour périmée compte moins ; deux maisons sont ralenties exprès |
| Ray, acteurs | `parameter_server.py`, `run_federated` | une maison par acteur, et le serveur lui-même est un acteur |
| Local, centralisé ou fédéré | `learning/forecasting/evaluate.py`, `main` | même réseau, trois façons d'apprendre, résultats dans `experiments/results/forecasting/` |
| Prévision conforme, quantiles | `learning/forecasting/conformal.py` | promesse de 90 %, couverture réelle mesurée (ADR-033) |
| Détection d'anomalies, précision, rappel, ROC | `trust/anomaly.py`, `experiments/cheating.py` | tricheurs que la réputation ne voit pas (ADR-034) |
| Décalage de distribution | `experiments/ramadan.py` | d'autres habitudes, sans réapprendre (ADR-035) |
| Mesure de la vie privée | `metrics/privacy.py` ; `learning/forecasting/dataset.py`, `HouseData.raw_bytes` | octets de données brutes sortis des maisons : 0 en fédéré |
| Utilisation par les agents | `learning/forecasting/service.py`, `FederatedForecaster` | en C6, chaque maison applique le modèle global à ses propres données |

Dans l'interface : acte 5, espace Concepts, page « Apprentissage fédéré » et compteur « Courbes privées envoyées ».

## Apprentissage par renforcement (Introduction, MDP, PD, TP)

| Notion | Où | Ce qu'il faut regarder |
|---|---|---|
| Agent, environnement, récompense | `learning/rl/mdp.py`, `hour_outcome` | une heure de vie d'une batterie |
| MDP (S, A, P, R, gamma) | `learning/rl/mdp.py`, `BatteryMDP` | 2 160 états, 4 actions |
| Propriété de Markov | `learning/rl/mdp.py`, en-tête | pourquoi l'heure fait partie de l'état |
| Équation de Bellman | `learning/rl/dynamic_programming.py`, `q_values` | une ligne |
| Value Iteration | `dynamic_programming.py`, `value_iteration` | arrêt quand delta < theta |
| Policy Iteration | `dynamic_programming.py`, `policy_iteration` | évaluation puis amélioration |
| Q-Learning | `learning/rl/q_learning.py`, `train_q_learning` | alpha part de 0,1 (TP) et diminue à chaque visite ; gamma = 0,99, car 0,9 (TP) rend la batterie myope (ADR-020) |
| Epsilon-glouton | `q_learning.py`, `epsilon_at` | de 1 à 0,05 |
| Apprentissage puis évaluation | `learning/rl/train.py`, `main` ; `learning/rl/q_learning.py`, `evaluate_policy` | journées de test séparées |
| Épisodes tirés de la simulation | `learning/rl/traces.py`, `record_traces` | les heures vécues estiment P (programmation dynamique) et nourrissent le Q-Learning |
| Politique utilisée par les maisons | `learning/rl/policy.py`, `LearnedPolicy` | en C6, la table du Q-Learning (B3), apprise sur les journées de toutes les maisons réunies, et non la version fédérée ; celle de la programmation dynamique sert de comparaison |

Dans l'interface : espace Concepts, page « Batterie qui apprend », boutons « Programmation dynamique » et « Q-Learning ».

## Configurations et notions

| Configuration | Architecture illustrée |
|---|---|
| C2I | agents isolés, sans communication : la même IA, sans distribution |
| C3R | client-serveur réaliste : le serveur voit tout, mais doit prévoir |
| C3 | client-serveur idéal : limite théorique, il connaît l'avenir |
| C4 | P2P sans coordination |
| C5 | P2P, tableau noir, Contract Net |
| C6 | tout ce qui précède, plus apprentissage fédéré (Parameter Server), batterie pilotée par Q-Learning, confiance et coopération |
