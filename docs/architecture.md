# Architecture de SunShare

## Vue d'ensemble

```
 configs/*.yaml ──► load_settings ──► NeighborhoodEngine (Mesa) ──► Recorder ──► indicateurs
                                          │       ▲                                  │
                                          ▼       │ messages FIPA-ACL                ▼
                                       agents ◄──► bus (LocalBus ou SpadeBus)   API + interface
                                          │
                                          ▼
                              batteries, panneaux, compteurs (objets passifs)
```

- **Le moteur** (`core/engine.py`) est un modèle Mesa. Un pas dure 15 minutes, une journée va de 7 h à 7 h. L'interface glisse d'un pas au suivant (`frontend/src/api/glide.ts`, ADR-037) ; à l'arrêt, elle montre toujours un état calculé.
- **Les agents** (`agents/`) décident. Les objets physiques (`energy/`) obéissent : une batterie refuse d'être trop vidée, mais ne choisit rien.
- **Le bus** (`communication/`) transporte les messages. `LocalBus` et `SpadeBus` (XMPP) ont la même interface : les agents ne savent pas lequel est utilisé.
- **Les mécanismes** (marché, coordination, solidarité, confiance) sont interchangeables par simple réglage YAML.

## Un pas de simulation

| Phase | Ce qui se passe | Où |
|---|---|---|
| 1. Intentions | une fois par jour : croyances et plan des appareils ; à chaque pas : flexibilité | `HouseAgent.start_day`, `run_flexibility_round` |
| 2. Perception | charge, soleil, batterie, prix | `HouseAgent.perceive`, `decide_storage` |
| 3. Négociation | solidarité, puis marché | `SolidarityDesk.run_round`, `market/` |
| 4. Exécution | chaque bâtiment équilibre ses flux | `EnergyAgent.settle` |
| 5. Vérification | promis contre livré, paiements | `SmartMeterAgent.verify` |
| 6. Mesure | enregistrement de tous les flux | `Recorder` |

Pendant un blackout, les phases 3 à 5 sont remplacées par le protocole d'îlotage (`protocols/islanding.py`).

## Synchronisation : délai borné et repli sûr

Chaque phase de négociation se termine par `bus.drain()`, qui attend au plus un temps fixé. Un message perdu ou en retard n'arrête jamais la simulation :

- pas de réponse du marché : la maison achète au réseau ;
- `COMMIT` perdu : l'échange est annulé, les deux maisons se rabattent sur le réseau ;
- agrégateur en panne : chacun retrouve son comportement de base.

La campagne `pannes_reseau_messages` mesure l'effet de 5 % puis 20 % de messages perdus.

## Les architectures du cours, comparées sur le même quartier

| Architecture | Où | Force | Faiblesse |
|---|---|---|---|
| Client-serveur | `agents/aggregator.py`, configuration C3 | proche de l'optimum | aucune vie privée, point unique de défaillance |
| Tableau noir | `agents/market_agent.py`, C5 et C6 | peu de messages, un seul prix | si son hôte tombe, les maisons en élisent un autre (ADR-023) |
| P2P, Contract Net | `protocols/bilateral_cnp.py` | aucune infrastructure commune | beaucoup de messages |
| Gossip | `market/consensus.py` | totalement décentralisé | le plus bavard |
| Parameter Server | `learning/federated/` | apprend sans voir les données | envoi répété des paramètres |

## Ce que la version 2 ajoute

| Besoin | Où | Décision |
|---|---|---|
| Relever un service en panne | `coordination/election.py`, `agents/service.py` | ADR-023 |
| Renvoyer un message perdu | `communication/bus.py` | ADR-029 |
| Attaquer, puis protéger la vie privée | `privacy/` | ADR-030 |
| Apprendre sans serveur | `learning/federated/gossip.py` | ADR-031 |
| Dire l'incertitude, et garder une réserve | `learning/forecasting/conformal.py`, `coordination/reserve.py` | ADR-033 |
| Repérer un tricheur prudent, un participant trop gros | `trust/anomaly.py`, `market/watch.py` | ADR-034 |

## L'interface

`api/session.py` tient une simulation par navigateur. La simulation est déterministe et rapide : changer un réglage en cours de journée **rejoue** la même journée jusqu'à l'heure affichée. Le serveur envoie un état complet à chaque pas ; l'interface (`frontend/`) ne calcule rien, elle affiche.
