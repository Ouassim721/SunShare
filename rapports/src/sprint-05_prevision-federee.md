---
title: "Sprint 5 : prévision fédérée"
subtitle: "Prévoir sans voir les données des habitants (P5)"
date: 2026-12-20
---
> **Résumé.** {{ confidentialite.maisons }} maisons apprennent ensemble un modèle de prévision sans montrer une seule courbe. L'erreur fédérée ({{ fr(previsions.loc["Réseau fédéré (synchrone)", "mae_24h_pct"], 1) }} %) est à {{ fr(previsions.loc["Réseau fédéré (synchrone)", "mae_24h_pct"] - previsions.loc["Réseau centralisé", "mae_24h_pct"], 1) }} point de l'erreur centralisée.

# Objectifs et statut

| Objectif | Statut |
|---|---|
| Références naïves, LightGBM, LSTM (F8) | fait |
| Modèle local, centralisé, fédéré | fait, avec le même réseau |
| Parameter Server sur Ray, synchrone et asynchrone | fait |
| Indicateur de vie privée | fait |

# Ce qui a été construit

Chaque maison est un **acteur Ray** qui garde ses données en mémoire. À chaque tour, elle reçoit les paramètres (`pull`), apprend sur ses journées, et renvoie les nouveaux paramètres (`push`). Le serveur calcule la moyenne pondérée.

![Le panneau de l'acte 5](docs/images/acte5.png "100%")

# Décisions

ADR-010 (petit réseau écrit en numpy). Le réseau n'apprend que l'écart à l'habitude du foyer : même non entraîné, il n'est pas absurde.

# Lien avec le cours

**Parameter Server** (cours Architectures). Mode synchrone : tours cohérents, mais on attend la maison la plus lente. Mode asynchrone : personne n'attend, mais certains envois sont périmés ; ils comptent donc moins.

# Résultats

| Méthode | Erreur à 24 h (%) | Données sorties (Ko) |
|---|---|---|
{% for name, row in previsions.iterrows() %}
| {{ name }} | {{ fr(row.mae_24h_pct, 1) }} | {{ fr(row.octets_bruts / 1024) }} |
{% endfor %}

![Erreur et convergence](docs/images/figures/d5_federe.png "100%")

Le fédéré fait mieux que chaque maison seule, et presque aussi bien que le centralisé.

**Ce qui circule quand même.** Les paramètres représentent {{ fr(confidentialite.octets_parametres_total / 1e6, 1) }} Mo au total, bien plus que les données brutes ({{ fr(confidentialite.octets_bruts_centralise / 1e6, 2) }} Mo). Le fédéré protège la vie privée ; il n'économise pas le réseau sur un si petit jeu de données.

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| Foyers de tailles très différentes | chaque maison divise par sa propre moyenne |
| Risque de fuite entre apprentissage et test | découpage chronologique, vérifié par un test |
| Pics imprévisibles (four, sèche-cheveux) | erreur de Huber, moins sensible aux valeurs extrêmes |

# Fonctions clés

{{ code("src/sunshare/learning/federated/parameter_server.py", "federated_average") }}

FedAvg : une maison qui a plus d'exemples pèse plus lourd.

{{ code("src/sunshare/learning/federated/parameter_server.py", "ParameterServer.push_one") }}

Mode asynchrone : plus l'envoi est ancien, moins il compte.

{{ code("src/sunshare/learning/federated/client.py", "FederatedClient.train") }}

La maison renvoie des paramètres et un nombre d'exemples. Aucune autre méthode publique ne donne accès à ses données : un test le vérifie.

# Questions probables

**Plus de 40 % d'erreur, n'est-ce pas beaucoup ?** Si, mais on prévoit un **seul** foyer, heure par heure. LightGBM, en centralisé, fait {{ fr(previsions.loc["LightGBM centralisé", "mae_24h_pct"], 1) }} %. La difficulté vient des habitudes humaines, pas du modèle.

**Une meilleure prévision baisse-t-elle la facture ?** Très peu ici, car le marché corrige les erreurs chaque quart d'heure. Nous l'avons mesuré : {{ m("previsions", "donnees_privees", "Fédérée", "facture_moyenne_dh_j", 2) }} DH par jour en fédéré, {{ m("previsions", "donnees_privees", "Parfaite", "facture_moyenne_dh_j", 2) }} avec une prévision parfaite.

# Points en suspens

Les ordres du marché d'un foyer sans panneaux ni batterie révèlent sa consommation ; l'indicateur de vie privée ne les compte pas.

La confidentialité différentielle n'est pas réalisée.
