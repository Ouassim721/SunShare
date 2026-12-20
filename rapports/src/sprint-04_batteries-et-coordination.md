---
title: "Sprint 4 : batteries et coordination"
subtitle: "La pointe du soir baisse (P2), l'effet rebond apparaît puis disparaît (P3)"
date: 2026-12-19
---
> **Résumé.** Les batteries rendent le soir le soleil de midi. Mais un même signal de prix pousse tout le monde à recharger à 22 h. L'agent transformateur négocie des créneaux : la surcharge passe de {{ m("effet_rebond", "effet_rebond_22h", "C4", "surcharge_h", 2) }} h à {{ m("effet_rebond", "effet_rebond_22h", "C6", "surcharge_h", 2) }} h par jour.

# Objectifs et statut

| Objectif | Statut |
|---|---|
| Politiques de batterie B0, B1, B2 (F6) | fait |
| Batterie commune | fait |
| Effet rebond visible | fait : configuration C4 |
| Appel à flexibilité, créneaux, prix de congestion (F7) | fait |

# Ce qui a été construit

- **B0** : charger au soleil, décharger sinon. **B1** : suivre le tarif. **B2** : garder de l'énergie pour la pointe prévue.
- **L'agent transformateur** regarde trois heures devant lui et lance un appel d'offres avant la surcharge.

![22 h sans coordination : surcharge](docs/images/acte2_rebond.png "90%")

# Décisions

ADR-004 (journée de 7 h à 7 h, pour garder la pointe et la recharge dans le même récit).

# Lien avec le cours

**Contract Net** (cours SMA et TP SPADE) : le transformateur est le gestionnaire, les maisons sont les contractants.

| Message | De | Vers |
|---|---|---|
| CFP : « il me faut 15 kW de moins à 22 h » | transformateur | maisons |
| PROPOSE ou REFUSE | maison | transformateur |
| ACCEPT ou REJECT | transformateur | maison |
| REQUEST : un nouveau créneau | maison | transformateur |
| AGREE : le créneau libre | transformateur | maison |

# Résultats

![L'effet rebond, avec et sans coordination](docs/images/figures/d3_rebond.png "100%")

{{ table("effet_rebond", "effet_rebond_22h", [("Surcharge (h)", "surcharge_h", 2), ("Charge maximale (%)", "charge_max_pct", 0), ("Appels lancés", "cfp_lances", 1), ("Énergie déplacée (kWh)", "flexibilite_kwh", 1)]) }}

La ligne « C5 sans CFP » est un test important : mêmes agents, mêmes batteries, mais sans appel d'offres. La surcharge revient.

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| Les recharges déplacées créaient une nouvelle bosse plus tard | remplissage des creux : la prévision est mise à jour après chaque créneau attribué |
| Des maisons refusent le pilotage | elles répondent REFUSE ; l'offre suivante est prise |

# Fonctions clés

{{ code("src/sunshare/agents/transformer_agent.py", "TransformerAgent.anticipate") }}

L'agent compare sa prévision à 85 % de sa capacité. S'il voit un dépassement, il prépare l'appel avec l'heure et la puissance exactes.

{{ code("src/sunshare/agents/transformer_agent.py", "TransformerAgent.choose_offers") }}

Les offres les moins chères d'abord, jusqu'à couvrir l'excès.

{{ code("src/sunshare/coordination/charging_slots.py", "allocate_slot") }}

Chaque appareil reçoit les pas les moins chargés de sa fenêtre. S'il n'y a plus de place, la réponse est REFUSE.

# Questions probables

**Pourquoi ne pas simplement changer le prix de 22 h ?** Un prix identique pour tous déplace la bosse, il ne l'étale pas. Il faut donner à chacun une réponse différente : c'est le rôle de la négociation.

**Le transformateur est-il un chef ?** Il lance un appel et attribue des créneaux, mais chaque maison peut refuser. S'il ne répond plus, les maisons gardent leur plan.

# Points en suspens

Le modèle électrique ignore les tensions.
