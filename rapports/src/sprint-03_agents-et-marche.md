---
title: "Sprint 3 : agents et marché"
subtitle: "Les voisins négocient ; le surplus de midi n'est plus perdu (P1)"
date: 2026-12-19
---
> **Résumé.** Chaque maison est un agent. Les agents s'échangent des messages FIPA-ACL et trouvent un prix à chaque quart d'heure. Le soleil utilisé sur place passe de {{ m("configurations", ETE, "C1", "autoconsommation_pct") }} % à {{ m("configurations", ETE, "C5", "autoconsommation_pct") }} % un jour d'été.

# Objectifs et statut

| Objectif | Statut |
|---|---|
| Messages FIPA-ACL avec COMMIT (F13) | fait, signés |
| Bus local et bus SPADE | fait, résultats identiques |
| Agents maison hybrides (F4) | fait |
| Marchés M0 à M3 (F5) | fait, plus M4 (consensus) |
| Inspecteur de messages et carnet d'ordres | fait |

# Ce qui a été construit

![Le carnet d'ordres : offres, demandes et prix d'équilibre](docs/images/marche.png "100%")

Un pas de marché suit trois phases : les maisons **proposent**, le carnet **accepte ou rejette**, les vendeurs **s'engagent**. Chaque phase a une durée bornée. Un message perdu annule un échange ; il ne bloque jamais le quartier.

![L'inspecteur de messages](docs/images/messages.png "100%")

# Décisions

ADR-002 (deux transports), ADR-007 (enchère double par défaut), ADR-008 (optimiseur central en deux étapes).

# Lien avec le cours

| Notion | Dans le code |
|---|---|
| Speech acts, FIPA-ACL | `communication/acl.py`, `Performative`, `ACLMessage` |
| Tableau noir | `agents/market_agent.py`, `MarketAgent.clear` |
| Contract Net entre voisins | `protocols/bilateral_cnp.py`, `run_bilateral_negotiation` |
| Gossip | `market/consensus.py`, `gossip_price` |
| Client-serveur | `agents/aggregator.py`, `AggregatorAgent` |
| SPADE | `communication/spade_bus.py`, `SpadeBus` |

# Résultats

{{ table("marches", ETE, [("Soleil utilisé (%)", "autoconsommation_pct", 0), ("Messages par pas", "messages_par_pas", 0), ("Coût (DH/j)", "cout_total_dh_j", 0), ("Données privées (Ko/j)", "donnees_brutes_ko", 0)]) }}

**SPADE et bus local.** Sur {{ spade[0].pas }} pas : {{ spade[0].messages }} messages et {{ spade[0].echanges }} échanges dans les deux cas. Un message coûte {{ fr(spade[1].ms_par_message, 1) }} ms en XMPP, et {{ fr(spade[0].ms_par_message, 2) }} ms en mémoire.

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| L'optimiseur central coûtait plus cher que les agents | l'arrondi des appareils cassait le plan ; calcul en deux étapes (ADR-008) |
| Agents SPADE et Mesa : deux boucles différentes | SPADE tourne dans son propre fil ; `drain` attend que tout soit livré, avec un délai maximal |
| Un message vers soi-même ne passait pas par XMPP | envoi forcé par le serveur |

# Fonctions clés

{{ code("src/sunshare/market/double_auction.py", "clear_double_auction") }}

On trie les ventes du moins cher au plus cher, les achats du plus offrant au moins offrant, et on avance tant que l'acheteur paie au moins ce que demande le vendeur. Le prix unique est au milieu de la dernière paire servie.

{{ code("src/sunshare/communication/spade_bus.py", "SpadeBus.drain") }}

Le délai borné, en pratique : après `timeout_s`, on continue sans les messages manquants.

# Questions probables

**Un vendeur a-t-il intérêt à mentir sur son prix ?** Dans une enchère à prix unique, un seul ordre influence rarement le prix. Le mensonge rapporte peu, et un engagement non tenu fait perdre la réputation (sprint 7).

**Pourquoi le Contract Net bilatéral est-il moins efficace ?** Chaque maison n'interroge que ses six plus proches voisins. Elle peut rater un vendeur plus loin dans le quartier.

# Points en suspens

La vente entre voisins n'est pas encore prévue par la loi marocaine.
