# Du cours au code

Chaque module commence par un commentaire qui cite la notion de cours et le problème traité. Les chemins partent de `src/sunshare/`.

## Systèmes multi-agents (Présentation SMA)

| Notion | Où | Ce qu'il faut regarder |
|---|---|---|
| Agent ou objet | `agents/` ou `energy/` | une batterie obéit, une maison décide |
| Autonomie, proactivité | `agents/house.py`, `HouseAgent.start_day` | la maison planifie sa journée sans qu'on le lui demande |
| Agent réactif | `agents/human_household.py`, `agents/critical_load.py` | habitudes et réflexes, sans anticipation |
| Agent cognitif, BDI | `agents/base.py`, `Beliefs` ; `agents/transformer_agent.py`, `TransformerAgent.anticipate` | croyances, but, action avant le problème |
| Agent hybride | `agents/house.py` et `EnergyAgent.settle` | plan (cognitif) et équilibre à chaque pas (réactif) |
| Speech acts, FIPA-ACL | `communication/acl.py`, `Performative`, `ACLMessage` | un message a une intention |
| Engagement (COMMIT) | `protocols/double_auction.py`, `EnergyAgent.on_marche_accept_proposal` | le vendeur s'engage avant de livrer |
| Contract Net | `protocols/flexibility_cfp.py`, `protocols/bilateral_cnp.py` | CFP, PROPOSE, ACCEPT ou REJECT |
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
| Gossip | `market/consensus.py`, `gossip_price` | le prix circule de voisin en voisin |
| Parameter Server | `learning/federated/parameter_server.py` | `pull`, `push`, synchrone ou asynchrone |
| Ray, tâches (`test_ray.py`) | `experiments/runner_ray.py`, `run_parallel` | une simulation par tâche |
| Ray, acteurs | `learning/federated/client.py`, `parameter_server.py` | une maison par acteur, avec ses données |
| Ray Tune | `experiments/sizing_tune.py` | une grille de 25 essais |
| Séquentiel ou parallèle (`test_seq.py`) | `experiments/runner_ray.py`, `benchmark` | même travail, temps comparés |

## Apprentissage par renforcement (Introduction, MDP, PD, TP)

| Notion | Où | Ce qu'il faut regarder |
|---|---|---|
| Agent, environnement, récompense | `learning/rl/mdp.py`, `hour_outcome` | une heure de vie d'une batterie |
| MDP (S, A, P, R, gamma) | `learning/rl/mdp.py`, `BatteryMDP` | 2 160 états, 4 actions |
| Propriété de Markov | `learning/rl/mdp.py`, en-tête | pourquoi l'heure fait partie de l'état |
| Équation de Bellman | `learning/rl/dynamic_programming.py`, `q_values` | une ligne |
| Value Iteration | `dynamic_programming.py`, `value_iteration` | arrêt quand delta < theta |
| Policy Iteration | `dynamic_programming.py`, `policy_iteration` | évaluation puis amélioration |
| Q-Learning | `learning/rl/q_learning.py`, `train_q_learning` | alpha = 0,1 et gamma = 0,9, comme le TP |
| Epsilon-glouton | `q_learning.py`, `epsilon_at` | de 1 à 0,05 |
| Apprentissage puis évaluation | `learning/rl/train.py`, `evaluate_policy` | journées de test séparées |

## Configurations et notions

| Configuration | Architecture illustrée |
|---|---|
| C3 | client-serveur |
| C4 | P2P sans coordination |
| C5 | P2P, tableau noir, Contract Net |
| C6 | tout ce qui précède, plus Parameter Server, confiance et coopération |
