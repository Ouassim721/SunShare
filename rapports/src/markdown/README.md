# SunShare

**Un quartier solaire qui s'organise seul, sans chef et sans espionner ses habitants.**

Projet d'intelligence artificielle distribuée (Master SDA). Ouassim Derja et Badreddine Benhila.

![Les voisins échangent leur soleil](docs/images/acte2.png)

À Safi, un quartier de 28 bâtiments a des panneaux solaires. À midi, il y a trop de soleil et une partie est perdue. Le soir, tout le monde achète au réseau. Dans SunShare, chaque maison est un **agent** : elle négocie avec ses voisins, aide les foyers modestes et garde le centre de santé allumé quand le réseau tombe.

## Lancer la démo

```bash
make setup     # une seule fois : installe tout dans ce dossier
make demo      # ouvre http://localhost:8000
```

Il faut Python 3.11 et Node 24. Sous Windows, ces commandes marchent telles quelles dans un terminal `cmd` ouvert ici ; dans PowerShell, écrivez `.\make demo`.

**Sans rien installer** : ouvrez `demo_hors_ligne.html` (fabriqué par `make replay`).

**Première visite ?** Le [guide de l'interface](docs/guide_interface.md) explique, captures annotées à l'appui, chaque élément de l'écran et comment jouer et lire les huit actes (en PDF : `rapports/2026-12-21_guide-interface.pdf`).

## Ce que la démo montre

| Acte | Problème | Solution |
|---|---|---|
| 1 et 2 | le soleil de midi est perdu | un marché entre voisins |
| 3 | tout le monde recharge à 22 h | le transformateur négocie des créneaux |
| 4 | le marché profite aux mieux équipés | dons, prix social, batterie commune |
| 5 | prévoir demande des données intimes | l'apprentissage fédéré |
| 6 | des agents trichent | engagements vérifiés et réputation |
| 7 | le réseau tombe | un micro-réseau sans serveur |
| 8 | un humain fait-il mieux ? | à vous de jouer |

## Les résultats

Un jour d'été, moyenne de {{ chaine[0].seeds }} tirages :

| | Aujourd'hui (C1) | Partage naïf (C4) | SunShare (C6) |
|---|---|---|---|
{% for nom, cle, d in [("Soleil utilisé sur place (%)", "autoconsommation_pct", 0), ("Pointe du soir (kW)", "pointe_soir_kw", 1), ("Pointe sur 24 h (kW)", "pointe_jour_kw", 1), ("Surcharge du transformateur (h)", "surcharge_h", 2), ("Facture moyenne (DH)", "facture_moyenne_dh_j", 2), ("Revenu des modestes dépensé en électricité (%)", "effort_modeste_pct", 1), ("CO₂ du quartier (kg)", "co2_kg_j", 0)] %}
| {{ nom }} | {{ m("configurations", ETE, "C1", cle, d) }} | {{ m("configurations", ETE, "C4", cle, d) }} | **{{ m("configurations", ETE, "C6", cle, d) }}** |
{% endfor %}

![La courbe du canard s'aplatit](docs/images/figures/d2_canard.png)

Pendant un blackout de six heures avec le serveur central en panne, {{ m("blackout", "blackout_soir", "C6, serveur en panne", "vital_servi_pct") }} % des besoins vitaux sont servis en pair à pair, et {{ m("blackout", "blackout_soir", "C3, serveur en panne", "vital_servi_pct") }} % avec un système centralisé.

**Ce qui marche moins bien** : une IA centralisée reste moins chère en hiver ; la politique de batterie apprise perd contre une règle simple en hiver ; et dans un des deux quartiers étudiés, la baisse de l'indice d'inégalité n'est pas établie. Le rapport « Problèmes et solutions » l'explique.

## Les commandes

| Commande | Effet |
|---|---|
| `make demo` | lance la démo |
| `make test` | vérifie le style et lance les tests |
| `make experiments` | refait tous les résultats et toutes les figures (environ {{ durees.total_min }} minutes ; avec `--rapide`, vérifie la chaîne en moins de 10 minutes, dans un dossier à part) |
| `make report` | refait les rapports PDF, ce README et le bilan |
| `make train` | réentraîne les prévisions et les politiques de batterie |
| `make spade` | compare SPADE (XMPP) et le bus local |
| `make replay` | refait la page de secours hors ligne |
| `make captures` | refait les captures d'écran |

Pour utiliser le serveur XMPP Prosody : `docker compose -f docker/docker-compose.yml up -d xmpp`. Sans Docker, `make spade` démarre un petit serveur embarqué.

## L'organisation

```
configs/        tous les réglages (quartiers, tarifs, scénarios, actes, expériences)
src/sunshare/   agents, marché, coordination, solidarité, confiance, apprentissage, API
frontend/       l'interface (React, SVG)
experiments/    les résultats mesurés
models/         les modèles entraînés
tests/          les tests
docs/           architecture, sources, décisions, traçabilité, guides de l'interface et de soutenance
rapports/       les rapports PDF datés
```

Pour aller plus loin : [guide de l'interface](docs/guide_interface.md), [architecture](docs/architecture.md), [chaîne des problèmes](docs/chaine_des_problemes.md), [du cours au code](docs/tracabilite_cours.md), [sources et hypothèses](docs/sources.md), [impact](docs/impact.md), [guide de soutenance](docs/guide_soutenance.md), [glossaire](docs/glossaire.md).
