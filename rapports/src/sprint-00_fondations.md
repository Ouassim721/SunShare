---
title: "Sprint 0 : fondations"
subtitle: "Environnement, organisation du dépôt et premiers outils"
date: 2026-12-20
---
> **Résumé.** Le projet s'installe entièrement dans son dossier, se lance avec une seule commande et se teste avec une autre. Les supports de cours ont été lus et reliés aux modules à construire.

# Objectifs et statut

| Objectif | Statut |
|---|---|
| Questions uniques posées à l'étudiant | fait : ville Safi, installation locale et Docker, soutenance non fixée, aucune consigne de plus |
| Lecture des cours (SMA, Architectures, MDP, PD, TP) | fait |
| Dépôt, branche `dev`, structure des dossiers | fait |
| Environnement Python 3.11, Node 24, Docker | fait |
| Serveur XMPP | fait : Prosody dans Docker, serveur embarqué en secours |
| Générateur de rapports PDF | fait : Markdown, puis Typst |
| Mesure de Ray | fait |

Les rapports de sprint ont été rédigés à la clôture, d'après le code et les mesures finales.

# Ce qui a été construit

- **Une commande par besoin** : `make setup`, `make demo`, `make test`, `make experiments`, `make report`. GNU Make n'existe pas sous Windows ; `make.bat` appelle donc un script Python (`tools/tasks.py`).
- **Une configuration validée** : tous les réglages sont en YAML et vérifiés au chargement. Une faute de frappe donne une erreur claire.
- **Des données locales** : la démo fonctionne sans connexion.

# Décisions

ADR-001 (environnement local), ADR-002 (deux transports de messages), ADR-003 (données versionnées), ADR-012 (XMPP), ADR-015 (rapports générés).

# Lien avec le cours

Les fichiers `cours/test_seq.py` et `cours/test_ray.py` comparent un calcul séquentiel et un calcul avec Ray. Nous avons repris la même expérience avec nos simulations.

# Résultats

| | Temps (médiane) | Accélération | Une mesure sur deux |
|---|---|---|---|
| Séquentiel | {{ fr(ray.sequentiel_s, 1) }} s | 1 | |
{% for r in ray.ray %}
| Ray, {{ r.processus }} processus | {{ fr(r.calcul_s, 1) }} s | {{ fr(r.acceleration, 1) }} | entre {{ fr(r.acceleration_q1, 1) }} et {{ fr(r.acceleration_q3, 1) }} |
{% endfor %}

![Temps de calcul de {{ ray.simulations }} simulations](docs/images/figures/ray_benchmark.png "78%")

La vitesse d'un ordinateur portable varie d'une minute à l'autre. Chaque mesure avec Ray est donc comparée à la mesure séquentielle faite juste avant, {{ ray.repetitions }} fois par nombre de processus, une fois les données chargées. Le tableau donne la médiane, puis l'intervalle qui contient la moitié des mesures.

L'accélération n'est pas proportionnelle au nombre de processus. La machine annonce {{ ray.processeurs_logiques }} processeurs logiques, mais sur un processeur courant deux d'entre eux partagent un même cœur physique : passer de quatre à huit processus ne double donc pas la vitesse. De plus, Ray demande {{ fr(ray.ray[2].demarrage_s) }} s de démarrage avec huit processus. Pour un petit calcul, le séquentiel reste le meilleur choix : c'est la leçon des deux fichiers du cours.

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| `make` absent de Windows | script Python appelé par `make.bat` et par `Makefile` |
| Python 3.14 installé, mais Ray ne le prend pas en charge | environnement en Python 3.11 |
| Port XMPP occupé ou Docker arrêté | serveur embarqué PyJabber, lancé à la demande |

# Fonctions clés

{{ code("src/sunshare/experiments/runner_ray.py", "run_parallel") }}

Une tâche Ray par simulation. `remote` ne bloque pas : il rend une promesse. `ray.get` attend tous les résultats et garde l'ordre.

# Questions probables

**Pourquoi Ray, alors que le module `multiprocessing` existe ?** Ray offre le même service, et aussi des acteurs (utiles pour l'apprentissage fédéré) et Ray Tune (utile pour le dimensionnement). Un seul outil pour trois besoins.

**Pourquoi ne pas tout faire en SPADE ?** Une campagne représente {{ fr(630) }} simulations et des millions de messages. Le bus local les traite en quelques minutes. Un test vérifie que SPADE donne les mêmes résultats.

# Points en suspens

Aucun.
