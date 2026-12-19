# CAHIER DES CHARGES — Projet IAD « SunShare »
## Un quartier solaire intelligent : des maisons-agents qui produisent, stockent, échangent et partagent leur énergie entre voisins, sans chef central

> **Module** : Intelligence Artificielle Distribuée (Master SDA)
> **Étudiants** : Ouassim Derja & Badreddine Benhila
> **Destinataire principal** : Claude Code (agent de développement), puis l'étudiant et l'enseignant.
> **Version** : 1.0, 19/12/2026 (projet de **réalisation**, exécution **autonome** par Claude Code)

> ⚠️ **Nature du projet** : **projet de réalisation**, pas projet de recherche. On ne vise aucune contribution scientifique. Les comparaisons servent uniquement à **valider et justifier** le système (montrer qu'il résout de vrais problèmes mieux que la situation actuelle, qu'un système centralisé et que des humains). Priorités : une application qui fonctionne, **une visualisation claire et sobre**, une histoire simple à raconter, un code propre et expliqué.

---

## 0. Comment Claude Code doit lire et utiliser ce document

1. Ce document est **la source de vérité**. Lis-le en entier avant d'écrire du code.
2. Les supports de cours sont dans le dossier (PDF `1_Introduction`, `2_MDP`, `3_PD`, `Architectures_`, `Présentation_-SMA`, `TP-QL-Spade`, scripts `test_seq.py` / `test_ray.py`). **Lis-les** : chaque choix doit être relié à une notion du cours (matrice §18). Au Sprint 0, déplace-les dans `cours/`.
3. Au **Sprint 0**, crée `CLAUDE.md` (règles permanentes des §13 et §14) et `PROGRESS.md` (journal d'avancement, décisions, réponses de l'étudiant) pour pouvoir reprendre après une interruption.
4. Projet **pédagogique** : l'étudiant doit **expliquer chaque ligne de Python**. La lisibilité prime sur la virtuosité.
5. Priorités **MoSCoW** : aucun COULD tant qu'un MUST n'est pas terminé, testé et documenté.
6. Aucun chiffre réel (tarifs, réglementation, consommation, émissions, prix des équipements) sans **source citée** ; sinon : **« hypothèse de simulation »**, paramétrable dans un YAML.
7. **Mode autonome** (§14) : l'étudiant n'intervient qu'**une seule fois, au début**. Ensuite tu travailles seul jusqu'à la fin. Face à un choix : décision raisonnable, ADR, et tu continues. Ce que tu ne peux pas faire toi-même va dans le bilan final.
8. Vérifie les versions actuelles des bibliothèques (Mesa 3.x, SPADE 4.x, Ray, pvlib…) et note-les au Sprint 0.
9. **Trois exigences de l'étudiant, à respecter partout :**
   - **Clarté visuelle sobre** : on comprend d'un coup d'œil qui produit, qui consomme, qui échange avec qui, sans effets distrayants (§10) ;
   - **Résolution de problèmes réels**, y compris des **problèmes créés par nos propres solutions** (§2.2) : chaque problème doit être montré, mesuré et résolu, et un **rapport dédié** doit en parler (§14.2) ;
   - **Simple à présenter** : la démo suit une **histoire en actes** (§10.4), une couche du système à la fois.

---

## 1. Contexte et idée

### 1.1 Le constat
- Les toits se couvrent de panneaux solaires, mais le soleil produit **à midi**, alors que les foyers consomment surtout **le soir**. Les gestionnaires de réseau appellent ce décalage la **« courbe du canard »** (*duck curve*) : un creux de la demande nette en milieu de journée, puis une montée brutale au coucher du soleil.
- **Au Maroc**, la loi **82-21** sur l'autoproduction d'électricité (promulguée en février 2023) dispose depuis 2026 de son décret d'application. L'autoproducteur peut injecter son surplus sur le réseau, mais **dans une limite de 20 % de sa production annuelle**, rachetée à un tarif réglementé (à **vérifier et citer** : Bulletin officiel, presse spécialisée). Conséquence : une partie du surplus solaire d'un ménage est **perdue** ou écrêtée, alors que le voisin, au même moment, achète de l'électricité au réseau.
- Plusieurs acteurs plaident pour une réforme favorisant la production **décentralisée** (ex. étude de Greenpeace MENA sur la loi 82-21). Le partage local entre voisins (communauté énergétique) est un modèle déjà pratiqué ailleurs.

> **Prudence réglementaire** : le partage d'électricité entre particuliers n'est pas forcément autorisé tel quel par la réglementation marocaine actuelle. SunShare est présenté comme un **démonstrateur / outil d'aide à la décision** qui montre ce qu'apporterait une communauté énergétique locale si le cadre le permettait. Le dire explicitement dans `docs/` et dans la démo.

### 1.2 L'idée SunShare
Chaque **maison est un agent autonome** : elle connaît sa production solaire, sa consommation, sa batterie et ses préférences. Les maisons **négocient entre elles** pour vendre ou donner leur surplus au voisin qui en a besoin, coordonnent leurs batteries et leurs appareils flexibles (chauffe-eau, machine à laver, recharge de voiture électrique, pompe), respectent la capacité du **transformateur** du quartier, protègent la **vie privée** des foyers, aident les **foyers modestes**, et continuent à garder les **services essentiels** (centre de santé, pompe à eau) alimentés si le réseau national tombe.

**Pourquoi c'est un problème d'IA distribuée par nature** :
- les décisions appartiennent à des **foyers indépendants** aux intérêts propres : aucun ne veut confier le contrôle de sa maison ni ses données à un acteur central ;
- les données de consommation sont **privées** (elles révèlent les habitudes : présence, sommeil) ;
- un **coordinateur central** est un point unique de défaillance, précisément au moment d'une panne ;
- l'**échelle** : des milliers de foyers, des décisions toutes les 15 minutes.

### 1.3 Nom
**SunShare** : partager le soleil. Le nom dit tout le projet.

---

## 2. Problèmes adressés

### 2.1 Problème principal
Faire en sorte qu'un quartier équipé de panneaux solaires **utilise localement un maximum de son énergie solaire**, **réduise sa dépendance au réseau et sa pointe du soir**, **sans surcharger** le réseau de distribution, **sans sacrifier** les foyers modestes ni la vie privée, et **en restant robuste** aux pannes.

### 2.2 La chaîne des problèmes (cœur du projet : chaque solution crée un nouveau problème, que l'on résout à son tour)
| # | Problème | Solution SunShare | Nouveau problème créé |
|---|---|---|---|
| P1 | **Surplus solaire gaspillé à midi** (plafond d'injection de 20 %, écrêtement) pendant que le voisin achète au réseau | **Marché local P2P** entre voisins (enchère double) + batteries | Les échanges ne couvrent pas le soir (P2) |
| P2 | **Pointe du soir** (cou de la courbe du canard) : quand le soleil se couche, tout le monde consomme | **Batteries** qui se déchargent le soir + **décalage des usages flexibles** vers midi (pilotage de la demande) | Si tout le monde réagit au même signal de prix, toutes les batteries et voitures se rechargent en même temps (P3) |
| P3 | **Effet rebond** : pic synchronisé qui **surcharge le transformateur** du quartier | **Agent transformateur** qui publie sa capacité ; **négociation de créneaux** et **flexibilité** (Contract Net) ; prix local qui tient compte de la congestion | Les règles du marché profitent surtout à ceux qui ont des panneaux et des batteries (P4) |
| P4 | **Inégalité énergétique** : les foyers sans panneaux ni batterie (souvent modestes) ne gagnent rien, voire paient plus | **Mécanismes de solidarité** : batterie communautaire, quota de « soleil solidaire » donné ou vendu à prix social aux foyers prioritaires, indice d'équité surveillé | Pour bien prévoir et planifier, il faut les courbes de consommation des foyers, qui sont des données intimes (P5) |
| P5 | **Vie privée** : une courbe de charge révèle quand on dort, quand on part, ce qu'on fait | **Apprentissage fédéré** des prévisions (Parameter Server) : les données restent dans chaque maison, seuls les paramètres du modèle circulent | Un marché ouvert attire des tricheurs (P6) |
| P6 | **Triche** : un agent promet de l'énergie qu'il ne livre pas, ou annonce de faux surplus pour manipuler les prix | **Engagements + réputation/confiance** vérifiés par le compteur intelligent ; pénalités ; exclusion temporaire | Les batteries s'usent si on les fait trop travailler (P7) |
| P7 | **Usure des batteries** : chaque cycle a un coût caché | **Politique de batterie apprise** (MDP : programmation dynamique puis Q-Learning) qui intègre le coût d'usure | Et si le réseau national tombe ? (P8) |
| P8 | **Panne du réseau** (blackout) ; un système centralisé tombe avec | **Îlotage** : le quartier devient un micro-réseau autonome ; **priorité négociée aux charges vitales** (centre de santé, pompe à eau, réfrigérateur de médicaments) ; fonctionnement P2P sans serveur central | Communication intense, donc coût réseau (P9, à mesurer) |
| P9 | **Coût de la communication** : beaucoup de messages | Mesure, comparaison centralisé / P2P, regroupement par rue (COULD) | — |
| P10 | **Comportement humain** : les habitants ne suivent pas toujours les recommandations (confort, habitudes) | Les agents respectent des **contraintes de confort** fixées par l'habitant ; comparaison avec des foyers gérés « à la main » | — |

**Exigence** : chaque ligne de ce tableau doit être (1) **visible** dans la démo, (2) **mesurée** par un indicateur, (3) **résolue** par un module identifié, (4) **expliquée** dans le rapport `AAAA-MM-JJ_rapport-problemes-et-solutions.pdf` (§14.2).

### 2.3 Objectifs de démonstration (preuves de valeur, mesurées simplement, §9)
- **D1** : le partage P2P augmente l'**autoconsommation locale** du solaire et réduit l'énergie gaspillée, par rapport à la situation actuelle (autoconsommation individuelle avec plafond d'injection).
- **D2** : batteries et décalage des usages **aplatissent la courbe du canard** (pointe du soir réduite).
- **D3** : la coordination **supprime les surcharges du transformateur** dues à l'effet rebond.
- **D4** : la solidarité **réduit les inégalités de facture** sans ruiner les producteurs.
- **D5** : l'apprentissage **fédéré** prédit presque aussi bien qu'un apprentissage centralisé, **sans partager les données**.
- **D6** : la réputation **neutralise les tricheurs**.
- **D7** : la politique de batterie **apprise** (DP / Q-Learning) fait mieux que des règles simples, en tenant compte de l'usure.
- **D8** : en cas de **blackout**, le quartier P2P maintient les charges vitales, alors que le système centralisé s'effondre si son serveur tombe.
- **D9** : les agents font mieux que des **foyers gérés par des humains** (simulés, puis un humain réel avec le mode « Défiez l'IA »).

---

## 3. Périmètre fonctionnel (modules)

### F1 — Quartier et réseau de distribution — **MUST**
- Quartier paramétrable (par défaut 24 à 40 bâtiments, lisible à l'écran) : maisons (avec ou sans panneaux, avec ou sans batterie, avec ou sans voiture électrique), petits commerces, **école**, **centre de santé** (charge vitale), **pompe à eau** (charge vitale), **batterie communautaire**, **transformateur** (capacité maximale en kW) relié au **réseau national**.
- Lignes de distribution modélisées simplement (bilan de puissance par pas de temps ; pas de calcul électrotechnique complexe). Capacité du transformateur = contrainte principale.
- **Diversité sociale** : profils de foyers (taille, revenus faibles / moyens / aisés, équipements), en hypothèses paramétrables. Les foyers modestes ont moins souvent des panneaux ou des batteries.
- Configuration YAML ; plusieurs quartiers fournis (petit pour la démo, grand pour les tests de passage à l'échelle).

### F2 — Production solaire réaliste — **MUST**
- Production calculée avec **pvlib** (modèle physique) pour une **ville marocaine** (par défaut Casablanca ou Settat, réglable) : position du soleil, orientation et inclinaison des panneaux, puissance installée.
- Météo : irradiance réelle d'une **année type** via l'API publique **PVGIS** (Commission européenne, couvre le Maroc) ou Open-Meteo ; repli hors ligne : ciel clair pvlib + modèle de nuages stochastique. Citer la source.
- Saisons : été (forte production, climatisation le soir), hiver (production plus faible).

### F3 — Consommation réaliste — **MUST**
- Profils de charge au pas de 15 min construits à partir de données publiques réelles (ex. *Individual Household Electric Power Consumption*, UCI, ou jeu public de compteurs intelligents type *Low Carbon London* si accessible), adaptés au contexte (climatisation l'été, ramadan COULD, week-end) et déclinés en profils variés.
- Appareils **flexibles** décalables avec contraintes de confort : chauffe-eau (doit être chaud le soir), lave-linge (terminé avant une heure donnée), recharge de voiture (chargée à 80 % pour 7 h), pompe d'irrigation ou de citerne.
- Appareils **non flexibles** : éclairage, cuisson, télévision, réfrigérateur.

### F4 — Agents « maison » (prosommateurs) — **MUST**
- **Agent hybride** (cours SMA) : couche réactive (sécurité, confort minimal garanti) + couche cognitive (croyances : prévisions de production et de consommation ; désirs : facture minimale, confort, solidarité ; intentions : plan des 24 h à venir).
- Décisions à chaque pas de 15 min : consommer, stocker, vendre, acheter, décaler un appareil, donner (solidarité).
- **Préférences de l'habitant** : niveau de confort, degré de solidarité, accepte ou non le pilotage de tel appareil.
- **Explicabilité** : chaque maison expose sa décision en clair (« Je vends 1,2 kWh à la maison 14 à 0,9 DH/kWh car ma batterie est pleine et le soleil est fort ; je décale mon chauffe-eau à 13 h »).

### F5 — Marché local de l'énergie (P1) — **MUST**
| # | Mécanisme | Idée | Rôle |
|---|---|---|---|
| M0 | **Pas de marché** | Chacun pour soi : autoconsommation, injection plafonnée à 20 % (paramètre), le reste est perdu (écrêté) | **Situation actuelle (statu quo)** |
| M1 | **Optimiseur centralisé (agrégateur)** | Un serveur reçoit toutes les données et calcule la répartition optimale (programmation linéaire, `scipy.optimize.linprog` ou PuLP) | Client-serveur : **référence d'efficacité**, mais aucune vie privée et point unique de défaillance |
| M2 | **Enchère double P2P** | À chaque pas, les vendeurs annoncent (quantité, prix minimal) et les acheteurs (quantité, prix maximal) ; appariement et prix d'équilibre ; le **carnet d'ordres** est un **tableau noir** (cours) | Cœur SMA |
| M3 | **Négociation bilatérale** | Une maison en manque envoie un `CFP` à ses voisins ; ils répondent par un `PROPOSE` (quantité, prix) ; `ACCEPT_PROPOSAL` / `REJECT_PROPOSAL` | Contract Net (cours, SPADE) |
| M4 | **COULD — Consensus de prix sans commissaire-priseur** | Les maisons convergent vers un prix commun par échanges successifs avec leurs voisins (consensus distribué, type gossip) | Le plus décentralisé : aucun nœud central |
- Le prix local est encadré : entre le tarif de rachat réglementé (plancher) et le tarif de vente du réseau (plafond), valeurs **sourcées ou hypothèses**.
- **Engagements** : un échange accepté est un engagement (`COMMIT`) vérifié au pas suivant par le compteur (F10).

### F6 — Batteries et politique de stockage (P2, P7) — **MUST**
- Modèle de batterie : capacité, puissance max, rendement de charge/décharge, état de charge (SoC), **coût d'usure par cycle** (hypothèse sourcée).
- Politiques comparées :
  | # | Politique | Idée |
  |---|---|---|
  | B0 | **Règle simple** | Charger quand il y a du surplus, décharger quand il manque |
  | B1 | **Règle horaire** | Décharger uniquement aux heures de pointe |
  | B2 | **Prédictive** | Planifie les 24 h avec les prévisions (F8) |
  | B3 | **Apprise (RL)** | MDP §7 : programmation dynamique puis Q-Learning |
- **Batterie communautaire** : agent dédié, partagée par le quartier, prioritaire pour la solidarité (F7) et pour l'îlotage (F11).

### F7 — Pilotage de la demande et transformateur (P2, P3) — **MUST**
- **Décalage des usages flexibles** vers les heures solaires, sous contraintes de confort.
- **Agent transformateur** : connaît sa capacité, observe la charge et **prévoit une congestion**.
- **Démonstration de l'effet rebond** (scénario dédié) : avec un simple signal de prix « électricité moins chère de 22 h à 6 h », toutes les voitures et batteries démarrent à 22 h 00 pile, d'où une **surcharge**.
- **Résolution** :
  1. le transformateur lance un **appel à flexibilité** (`CFP` : « il me faut −15 kW entre 22 h et 23 h ») ; les maisons proposent ce qu'elles peuvent décaler et à quel prix ; le transformateur accepte les meilleures offres ;
  2. **attribution de créneaux de recharge** négociée (`REQUEST` / `AGREE` / `REFUSE`) ;
  3. composante de congestion dans le prix local.

### F8 — Prévision de production et de consommation (P5) — **MUST**
- Prévision à 15 min, 1 h et 24 h de la consommation de chaque foyer et de la production solaire.
- Modèles : **naïf saisonnier (baseline obligatoire)** → Gradient Boosting (LightGBM / XGBoost) → **SHOULD** : **LSTM/GRU** (PyTorch, petit modèle entraînable sur CPU).
- Validation **chronologique**.
- **Apprentissage fédéré (MUST)** : chaque maison entraîne localement ; un **Parameter Server** (Ray Actor) fait la moyenne pondérée des paramètres (FedAvg) et renvoie le modèle global. Comparaison :
  - **local seul** (chaque maison n'apprend que de ses propres données) ;
  - **centralisé** (toutes les données sur un serveur : meilleure précision, aucune vie privée) ;
  - **fédéré synchrone** (le compromis) ; **COULD** : fédéré asynchrone.
- **COULD** : bruit de confidentialité différentielle sur les paramètres envoyés, avec mesure de la perte de précision.
- Indicateur de vie privée simple et visuel : volume de **données brutes** sorties de chaque maison (centralisé : tout ; fédéré : zéro).

### F9 — Solidarité énergétique (P4) — **MUST**
- **Foyers prioritaires** (revenus modestes, personne malade ou âgée : paramètre YAML).
- Mécanismes comparés :
  1. **aucun** (marché pur) ;
  2. **prix social** : une part du surplus est vendue aux foyers prioritaires à prix réduit ;
  3. **don solaire** : les maisons volontaires donnent un pourcentage de leur surplus (paramètre de préférence) ;
  4. **batterie communautaire solidaire** : stocke le surplus à midi et le restitue en priorité aux foyers prioritaires le soir.
- **Indicateurs d'équité** : facture moyenne par catégorie de revenu, **indice de Gini** des factures, part de l'énergie solaire reçue par les foyers sans panneaux, et **gain des producteurs** (la solidarité ne doit pas tuer l'incitation à installer des panneaux : compromis visible).

### F10 — Confiance, réputation et triche (P6) — **SHOULD**
- **Agents tricheurs** injectables : (a) promet et ne livre pas ; (b) annonce de faux surplus pour faire baisser les prix ; (c) COULD : collusion de deux vendeurs.
- **Défenses** : compteur intelligent qui vérifie la livraison ; **score de réputation** (cours : confiance, rupture d'engagement) ; les agents évitent les vendeurs peu fiables ; pénalité et exclusion temporaire ; signature des messages (HMAC) contre l'usurpation.
- Indicateurs : pertes causées par les tricheurs, avec et sans défense.

### F11 — Blackout et îlotage (P8) — **MUST**
- Déclenchement d'une **panne du réseau national** en direct.
- Le quartier passe en **mode îlot** : seules la production locale et les batteries sont disponibles.
- **Allocation de l'énergie rare par priorités négociées** : charges vitales d'abord (centre de santé, pompe à eau, réfrigérateurs de médicaments déclarés), puis besoins essentiels de chaque foyer (éclairage, réfrigérateur), puis confort.
- Démonstration architecture : en mode **centralisé (M1)**, si le serveur de l'agrégateur tombe en même temps, plus aucune coordination ; en mode **P2P**, les maisons continuent à se coordonner localement.
- Indicateurs : durée pendant laquelle les charges vitales restent alimentées, énergie non servie par catégorie.

### F12 — Agents humains et mode « Défiez l'IA » (P10) — **MUST (simulés) / SHOULD (joueur)**
- **Foyer géré par un humain simulé** : utilise ses appareils selon ses habitudes ; réagit aux signaux de prix avec retard ou pas du tout (taux d'adhésion paramétrable) ; oublie parfois ; recharge la voiture en rentrant du travail.
- **Comparaison** : quartier 100 % humain / adhésion partielle (30 %, 60 %) / 100 % agents.
- **Défiez l'IA** : l'utilisateur (l'enseignant !) gère **une maison** pendant une journée accélérée : il choisit quand lancer le chauffe-eau, la machine, la recharge, quand vendre ou stocker. Une copie identique gérée par l'agent tourne en parallèle. Score : facture, confort respecté, CO₂.

### F13 — Communication FIPA-ACL et transports — **MUST**
- Messages ACL : `performative`, `sender`, `receiver`, `content`, `ontology`, `conversation_id`, `reply_with`, `in_reply_to`.
- Performatives : `CFP`, `PROPOSE`, `ACCEPT_PROPOSAL`, `REJECT_PROPOSAL`, `REQUEST`, `AGREE`, `REFUSE`, `INFORM`, `QUERY_IF`, `CANCEL`, `FAILURE`, et engagement (`COMMIT`).
- **Une interface, deux transports** : `LocalBus` (mémoire, rapide, campagnes Ray) et `SpadeBus` (vrais agents SPADE sur XMPP, démonstration). Logique identique.
- Réseau imparfait simulé (latence, pertes) ; comptage des messages.

### F14 — Visualisation claire et sobre — **MUST**
Voir §10.

### F15 — Analyse d'impact — **MUST**
Voir §11.

### F16 — Expériences distribuées (Ray) et dimensionnement — **MUST / SHOULD**
- Campagnes (stratégies × scénarios × graines) en parallèle avec Ray (§9).
- **SHOULD — Ray Tune** : quelle taille de **batterie communautaire** et quel taux d'équipement en panneaux donnent le meilleur compromis coût / autonomie / équité ? Résultat affiché sous forme de carte simple.

---

## 4. Catalogue des agents

| Agent | Type (cours SMA) | Perceptions | Actions | Communication | Framework |
|---|---|---|---|---|---|
| `HouseAgent` (prosommateur) | Hybride (réactif + BDI) | Production, consommation, SoC, prévisions, prix | Consommer, stocker, vendre, acheter, décaler, donner | `CFP`, `PROPOSE`, `ACCEPT/REJECT`, `COMMIT`, `INFORM` | Mesa + SPADE / LocalBus |
| `ConsumerAgent` (sans panneaux) | Réactif / cognitif léger | Consommation, prix | Acheter, décaler | `PROPOSE` (offres d'achat) | Idem |
| `HumanHouseholdAgent` | Réactif (habitudes, adhésion partielle) | Habitudes, prix (avec retard) | Utiliser ses appareils | Aucune ou partielle | Mesa |
| `CommunityBatteryAgent` | Cognitif | SoC, demandes, priorités | Stocker, restituer, prioriser | `REQUEST` / `AGREE` | SPADE |
| `TransformerAgent` | Cognitif | Charge, capacité, prévisions | Appel à flexibilité, attribution de créneaux | `CFP`, `AGREE` / `REFUSE`, `INFORM` | SPADE |
| `CriticalLoadAgent` (centre de santé, pompe) | Réactif prioritaire | Besoin vital | Demander l'énergie prioritaire | `REQUEST` (priorité haute) | SPADE |
| `MarketAgent` / carnet d'ordres | Tableau noir | Offres et demandes | Apparier, publier le prix | `INFORM` | Service (modes M2) |
| `AggregatorAgent` | Cognitif centralisé | Tout | Optimiser globalement | Client-serveur | Mode M1 uniquement |
| `SmartMeterAgent` | Réactif (vérification) | Flux mesurés | Vérifier les engagements, mettre à jour la réputation | `INFORM`, `FAILURE` | Service |
| `CheaterAgent` | Cognitif malveillant | Prix, carnet | Fausses offres, non-livraison | ACL falsifiés | Scénario F10 |
| `GridAgent` (réseau national) | Réactif | Disponibilité (blackout) | Acheter / vendre au tarif réglementé | `INFORM` | Mesa |
| `ParameterServerActor` | Agrégateur | Paramètres des modèles locaux | FedAvg, redistribution | Push / Pull | Ray Actor |

> À la soutenance : distinction **objet vs agent** (un panneau solaire est un objet ; la maison qui décide quoi faire de son énergie est un agent) et **négociation compétitive vs coopérative** (le marché vs la solidarité et l'îlotage), deux notions du cours SMA.

---

## 5. Configurations comparées (de la situation actuelle au système complet)

| # | Configuration | Contenu | Montre |
|---|---|---|---|
| C0 | **Sans solaire** | Tout vient du réseau | Référence de facture et de CO₂ |
| C1 | **Statu quo 82-21** | Solaire individuel, injection plafonnée, surplus perdu | Le gaspillage (P1) |
| C2 | **Batteries individuelles, règles simples** | C1 + B0 | Mieux, mais pas de partage |
| C3 | **Agrégateur centralisé** | M1 (optimum global) | Référence d'efficacité, sans vie privée, fragile |
| C4 | **P2P naïf** | M2 + signal de prix simple | Gaspillage réduit… mais effet rebond (P3) |
| C5 | **P2P coordonné** | C4 + transformateur + flexibilité + prévisions | Surcharges supprimées |
| C6 | **SunShare complet** | C5 + solidarité + fédéré + réputation + batterie RL + îlotage | Tous les problèmes P1 à P8 traités |
| H | **Quartier humain** | Foyers humains simulés (adhésion 0 / 30 / 60 %) | Comparaison humains vs agents |

Cette progression C0 → C6 est aussi **la trame de la démo** (§10.4).

---

## 6. Démonstration des architectures du cours (D5, D8)

| Paradigme | Implémentation | Lien cours |
|---|---|---|
| Client-serveur | `AggregatorAgent` (M1) | Client-serveur : efficace, mais vie privée nulle et point unique de défaillance |
| P2P direct | Négociation bilatérale (M3), appels à flexibilité | P2P, SPADE, speech acts |
| Indirect : tableau noir | Carnet d'ordres du marché (M2) | Blackboard |
| Décentralisé total (COULD) | Consensus de prix (M4) | P2P / Gossip |
| Parameter Server | Prévision fédérée (F8) | Parameter Server, synchrone vs asynchrone |

**Livrables** : (1) graphique simple **performance vs messages échangés vs données privées partagées** pour C3 / C5 / C6 ; (2) **démonstration en direct** de la panne du serveur central pendant un blackout.

---

## 7. Spécifications ML / RL

### 7.1 MDP de la batterie d'une maison (cours ch. 2)
Documenter **(S, A, P, R, γ)** dans le code et dans `docs/` :
- **États S** : SoC discrétisé (ex. 10 niveaux), tranche horaire (nuit / matin / midi / soir), production prévue (faible / moyenne / forte), prix local (bas / moyen / haut).
- **Actions A** : `charger`, `décharger` (pour soi), `vendre`, `attendre`.
- **Transitions P** : évolution du SoC (rendement), de l'heure, de la production et du prix.
- **Récompense R** : − facture nette + revenus de vente − **coût d'usure** par kWh cyclé − forte pénalité si un besoin essentiel n'est pas couvert.
- Discuter la **propriété de Markov** (pourquoi l'heure doit être dans l'état) et **γ** (arbitrage entre vendre maintenant et garder pour le soir).

### 7.2 Programmation dynamique (cours ch. 3) — **MUST**
Sur une version simplifiée où le **modèle est connu** (profils moyens, transitions estimées), résoudre par **Value Iteration** et **Policy Iteration**. Afficher la politique optimale sous forme de **carte lisible** (SoC × heure → action), compréhensible par tous.

### 7.3 Q-Learning (prolongement du TP) — **MUST**
Dans la simulation complète (modèle inconnu, météo variable) : mise à jour de Q, ε-greedy décroissant, α = 0,1 et γ = 0,9 par défaut (comme le TP), phases d'apprentissage et d'évaluation séparées, Q-tables sauvegardées. **Comparer à la politique de programmation dynamique** et expliquer les écarts. **SHOULD** : chaque maison apprend, puis partage sa Q-table via le Parameter Server (RL fédéré).

### 7.4 Prévisions (F8)
Spécifiées dans F8. Tout s'entraîne **sur CPU** pour que le projet soit livré sans intervention ; des notebooks Colab optionnels peuvent être fournis.

---

## 8. Scénarios (YAML dans `configs/scenarios/`)

| Scénario | Contenu | Problème |
|---|---|---|
| `journee_ete_ensoleillee` | Fort soleil, climatisation le soir | P1, P2 |
| `journee_hiver_nuageuse` | Production faible et irrégulière | Prévisions, batteries |
| `effet_rebond_22h` | Tarif réduit à 22 h, voitures électriques nombreuses | P3 |
| `quartier_inegal` | 40 % de foyers modestes sans équipement | P4 |
| `donnees_privees` | Comparaison centralisé / local / fédéré | P5 |
| `tricheurs` | 10 % d'agents malveillants | P6 |
| `usure_batteries` | Un mois simulé, comparaison des politiques | P7 |
| `blackout_soir` | Panne du réseau à 19 h, ± panne de l'agrégateur | P8 |
| `adhesion_humaine` | Quartier humain, partiellement adhérent, 100 % agents | P10 |
| `defiez_ia` | Un humain réel gère une maison | D9 |
| `histoire_soutenance` | Enchaîne les actes de la démo (§10.4) | Tous |

---

## 9. Métriques et protocole d'évaluation

### 9.1 Indicateurs
- **Énergie** : taux d'**autoconsommation locale** du solaire (individuelle et collective), énergie **perdue** (écrêtée ou au-delà du plafond), import / export avec le réseau, **pointe du soir** du quartier, forme de la **courbe de charge nette** (« le canard »).
- **Réseau** : **surcharges du transformateur** (nombre, durée, ampleur), taux de charge maximal.
- **Économie** : facture par foyer, gains des producteurs, valeur échangée localement (hypothèses de prix sourcées).
- **Équité** : facture par catégorie de revenu, **indice de Gini** des factures, énergie solidaire distribuée.
- **Vie privée** : volume de données brutes sorties des maisons ; précision des prévisions (MAE, RMSE) local / centralisé / fédéré.
- **Confiance** : pertes dues aux tricheurs, temps de détection.
- **Batteries** : cycles équivalents, coût d'usure estimé.
- **Résilience** : durée d'alimentation des charges vitales pendant un blackout, énergie non servie.
- **Environnement** : CO₂ évité (facteur d'émission du réseau marocain **sourcé**).
- **Communication** : messages par pas de temps et par type.
- **Humains** : confort respecté (contraintes satisfaites), facture.

### 9.2 Protocole (simple et honnête)
- Chaque couple (configuration × scénario) est exécuté sur **5 à 10 graines** (météo et comportements différents), en parallèle avec **Ray**.
- Résultats : moyenne ± écart-type, en **graphiques clairs**. Même graine = même météo et mêmes habitudes pour comparer équitablement.
- Tout est régénéré par `make experiments`.
- **Benchmark Ray** (lien avec `test_seq.py` / `test_ray.py`) : campagne en séquentiel vs Ray.
- Ne **jamais** inventer de résultats.

---

## 10. Visualisation : claire, sobre, et une histoire

### 10.1 Principes de design (exigence de l'étudiant : clair et pas distrayant)
- **Style plat et calme** : fond clair ou sombre doux (au choix, cohérent), peu de couleurs, **chaque couleur a un seul sens**, légende permanente. Pas d'effets gratuits (pas de particules, de secousses, d'animations décoratives).
- **Code couleur unique de l'énergie** :
  - **jaune** : énergie solaire produite ;
  - **vert** : énergie échangée entre voisins (P2P) ;
  - **bleu** : batterie (charge / décharge) ;
  - **gris** : énergie achetée au réseau national ;
  - **violet** : énergie solidaire (don, prix social) ;
  - **rouge** : uniquement pour les alertes (surcharge, tricheur, charge vitale menacée).
- **Mouvement porteur de sens uniquement** : de petits points qui circulent lentement le long des lignes indiquent le sens et le volume des flux (épaisseur ∝ puissance).
- Une information secondaire n'apparaît qu'**au survol ou au clic**.
- Contrôle du temps : pause, **pas à pas** (15 min), vitesses de 1 min/s à 1 h/s.

### 10.2 Architecture
- **Backend** : FastAPI + WebSocket (état à chaque pas).
- **Frontend** : application web séparée (Vite + React + TypeScript ; rendu SVG ou PixiJS selon les performances ; une bibliothèque de graphiques sobre).

### 10.3 L'écran
**Zone principale : le quartier vu de dessus (plan simplifié)**
- Chaque bâtiment est un **carré arrondi** avec une icône minimaliste : panneau solaire sur le toit si équipé, petite jauge de batterie si équipé, petite prise si voiture électrique. **Couleur de fond** selon le bilan instantané (jaune pâle : produit plus qu'il ne consomme ; neutre : équilibre ; gris : achète).
- Marqueur discret (cœur ou croix) pour les **charges vitales**, contour violet pour les **foyers prioritaires**.
- Le **transformateur** avec une **jauge de charge** (verte → orange → rouge au-delà de la capacité), relié au **réseau national** (une prise ; barrée pendant un blackout).
- La **batterie communautaire** avec sa jauge.
- Les **flux** entre bâtiments (vert), vers ou depuis la batterie (bleu), depuis le réseau (gris).
- En haut : **bandeau de la journée** : soleil qui se déplace sur un arc, horloge, météo (icône nuage simple). Pas d'animation décorative.

**Panneau droit : trois graphiques seulement**
1. **La courbe du canard du quartier** : charge nette du jour, **comparée en direct** à celle du statu quo (C1) en pointillés : on voit le canard s'aplatir.
2. **Charge du transformateur** vs sa capacité (ligne rouge).
3. **Factures par catégorie de revenu** (barres) + indice de Gini.

**Au clic sur une maison : fiche détaillée**
- Production / consommation / batterie de la journée, appareils et leur planification, achats et ventes (avec qui, à quel prix), réputation, **phrase d'explication** de la dernière décision, **historique des messages FIPA-ACL** de cette maison.

**Panneaux repliables** (fermés par défaut pour rester sobre) :
- **Marché** : carnet d'ordres et prix d'équilibre du pas courant ;
- **Inspecteur de messages** ;
- **Apprentissage fédéré** : précision du modèle par tour, « données brutes partagées : 0 octet » ;
- **Chaîne des problèmes** (§10.4) ;
- **Contrôles** : configuration (C0 à C6), scénario, vitesse, déclencher un blackout, couper l'agrégateur, injecter des tricheurs, régler l'adhésion humaine.

### 10.4 Mode « Histoire » (MUST) : la démo de soutenance en actes
Un bouton « Acte suivant » active une couche du système à la fois. Chaque acte affiche un **bandeau court** (une phrase : le problème, puis la solution) et met en évidence l'indicateur concerné.
1. **Acte 1 — Le quartier aujourd'hui (C1)** : à midi, les maisons produisent trop et le surplus est perdu (compteur « kWh perdus » qui monte) ; le soir, tout le monde achète au réseau. Le canard apparaît.
2. **Acte 2 — On partage (C4)** : les flux verts apparaissent entre voisins, le compteur de pertes s'arrête… mais à 22 h, avec le tarif réduit, toutes les voitures se branchent ensemble et la jauge du transformateur passe **au rouge** (effet rebond : **notre solution a créé un problème**).
3. **Acte 3 — On se coordonne (C5)** : le transformateur lance un appel à flexibilité (bulles `CFP` / `PROPOSE`), les recharges s'étalent, la jauge reste verte. Le canard s'aplatit.
4. **Acte 4 — Personne n'est laissé de côté** : le graphique des factures montre l'inégalité ; on active la solidarité (flux violets vers les foyers prioritaires), le Gini baisse.
5. **Acte 5 — Sans espionner personne** : prévision fédérée ; on compare la précision avec le centralisé ; « données privées partagées : 0 ».
6. **Acte 6 — Les tricheurs** : un agent malveillant apparaît (contour rouge), puis sa réputation chute et il est écarté.
7. **Acte 7 — Le blackout** : le réseau national est coupé ; le centre de santé et la pompe restent alimentés grâce aux batteries et au P2P ; on coupe aussi l'agrégateur en mode centralisé : tout s'arrête.
8. **Acte 8 — À vous, Monsieur** : Défiez l'IA (gérer une maison contre l'agent).
9. **Bilan** : tableau récapitulatif des indicateurs C1 vs C6.

### 10.5 Autres modes
- **Écran partagé** (SHOULD) : C1 à gauche, C6 à droite, même météo.
- **Replay** (SHOULD) : rejouer une journée enregistrée (secours le jour J).

---

## 11. Impact, éthique, limites

### 11.1 Impact économique et social (`docs/impact.md`, `src/sunshare/metrics/economics.py`)
- Gains par foyer et par catégorie de revenu ; valeur économique de l'énergie locale non gaspillée ; investissements évités pour renforcer le transformateur (hypothèses sourcées).
- **Emplois** : la transition crée plutôt des métiers (installateurs solaires, techniciens de maintenance, gestionnaires de communauté énergétique, opérateurs du réseau de distribution formés à la flexibilité) ; les agents relèvent conseillers et facturiers vers l'accompagnement. Analyse qualitative et hypothèses explicites.
- **Environnement** : CO₂ évité, en particulier sur la pointe du soir.

### 11.2 Éthique
- **Consentement** : l'habitant choisit ce que l'agent peut piloter et peut toujours reprendre la main.
- **Vie privée par conception** (apprentissage fédéré, minimisation des données).
- **Équité** : la solidarité est mesurée et non imposée de manière opaque ; transparence des règles du marché.
- **Sécurité** : priorité absolue aux charges vitales en cas de crise.

### 11.3 Limites (honnêteté)
- Réseau électrique simplifié (pas de tension, de pertes en ligne, d'électrotechnique fine) ; données de consommation non marocaines adaptées ; prix et usure approximatifs ; cadre réglementaire actuel du Maroc qui ne permet pas forcément le P2P ; écart simulation / réalité.

---

## 12. Architecture technique

### 12.1 Pile (versions à confirmer au Sprint 0)
- **Python 3.11+** (`uv` recommandé).
- **Mesa 3.x**, **numpy / pandas**, **pvlib** (solaire), **scipy / PuLP** (optimiseur centralisé M1).
- **SPADE 4.x** (XMPP intégré si disponible, sinon Prosody / ejabberd via Docker).
- **Ray** (Core, Actors, Tune).
- **scikit-learn, LightGBM / XGBoost, PyTorch** (CPU).
- **FastAPI + uvicorn + WebSocket** ; frontend **Vite + React + TypeScript**.
- **pydantic + YAML**, **pytest**, **ruff**.
- **Docker Compose** (XMPP + backend + frontend).
- **Rapports PDF** : Markdown/Jinja2 → PDF via **Typst** (paquet Python `typst`) ou WeasyPrint dans Docker.
- **Google Colab** : optionnel uniquement.

### 12.2 Architecture logicielle
```
             ┌──────────────── Frontend web (sobre) ────────────────┐
             │ quartier · flux · canard · transfo · factures · actes│
             └──────────────────────────▲───────────────────────────┘
                                        │ WebSocket / REST
┌───────────────────────────────────────┴──────────────────────────────────────┐
│ API FastAPI ──► NeighborhoodEngine (Mesa 3, pas de 15 min)                   │
│   ├─ Solar (pvlib, PVGIS)  ├─ Loads (profils, appareils flexibles)           │
│   ├─ Agents (maisons, batterie communautaire, transformateur, charges vitales)│
│   ├─ Market (M0–M4) ── Flexibility (CFP transformateur) ── Solidarity        │
│   ├─ Trust (compteurs, réputation)    ├─ Islanding (blackout, priorités)      │
│   └─ Metrics (énergie, réseau, équité, vie privée, CO₂)                      │
│             MessageBus ─┬─ LocalBus (mémoire)                                 │
│                         └─ SpadeBus (XMPP) ◄──► serveur XMPP (Docker)         │
│ Forecasting (local / centralisé / fédéré via ParameterServer Ray Actor)       │
│ RL batterie (MDP, Value/Policy Iteration, Q-Learning)                         │
└──────────────────────────────────────────────────────────────────────────────┘
Ray : campagnes, Ray Tune (dimensionnement), apprentissage fédéré.
```
**Synchronisation** : à chaque pas de 15 min, phase d'annonce → phase de négociation (timeout borné) → phase d'exécution → vérification par les compteurs. Sans réponse à temps, **comportement de repli sûr** (autoconsommation simple). Documenter ce choix (défi « synchronisation » de l'IAD).

### 12.3 Organisation du répertoire
```
sunshare/
├── README.md
├── CLAUDE.md
├── PROGRESS.md
├── BILAN_FINAL.md
├── CAHIER_DES_CHARGES_SUNSHARE.md
├── pyproject.toml
├── Makefile                    # setup | test | run | demo | experiments | report
├── docker/ (docker-compose.yml, xmpp/)
├── cours/
├── configs/
│   ├── default.yaml
│   ├── neighborhoods/          # petit (démo), moyen, grand
│   ├── scenarios/
│   ├── tariffs/                # tarifs et règles (82-21 : plafond, rachat) — sourcés
│   └── experiments/
├── data/ (raw/, processed/)    # non versionné
├── models/                     # modèles de prévision, Q-tables, politiques DP
├── src/sunshare/
│   ├── core/                   # config, horloge, graines, événements, journalisation
│   ├── energy/                 # solar.py (pvlib), loads.py, appliances.py, battery.py, grid.py, transformer.py
│   ├── agents/                 # house.py, consumer.py, human_household.py, community_battery.py,
│   │                           # transformer_agent.py, critical_load.py, aggregator.py, smart_meter.py, cheater.py
│   ├── communication/          # acl.py, bus.py, spade_bus.py, network.py,
│   │                           # protocols/ (double_auction.py, bilateral_cnp.py, flexibility_cfp.py, islanding.py)
│   ├── market/                 # no_market.py, centralized_lp.py, double_auction.py, bilateral.py, consensus.py
│   ├── coordination/           # demand_response.py, charging_slots.py, congestion_price.py
│   ├── solidarity/             # social_price.py, donation.py, community_battery_policy.py
│   ├── trust/                  # reputation.py, verification.py, signatures.py
│   ├── learning/
│   │   ├── forecasting/        # features.py, baselines.py, gbm.py, lstm.py, evaluate.py
│   │   ├── federated/          # parameter_server.py, client.py
│   │   └── rl/                 # mdp.py, dynamic_programming.py, q_learning.py
│   ├── metrics/                # energy.py, grid.py, fairness.py, privacy.py, co2.py, economics.py
│   ├── experiments/            # runner_ray.py, campaigns.py, sizing_tune.py, plots.py
│   └── api/
├── frontend/
├── notebooks/
├── experiments/results/
├── tests/
├── docs/
│   ├── architecture.md
│   ├── chaine_des_problemes.md # P1 → P10 : problème, solution, nouveau problème, indicateurs
│   ├── decisions/              # ADR
│   ├── tracabilite_cours.md
│   ├── guide_soutenance.md
│   ├── impact.md
│   └── glossaire.md
├── rapports/
│   ├── src/
│   ├── AAAA-MM-JJ_sprint-NN_<titre>.pdf
│   ├── AAAA-MM-JJ_rapport-problemes-et-solutions.pdf
│   └── AAAA-MM-JJ_rapport-final.pdf
└── tools/make_report.py
```

---

## 13. Standards de code et exigences pédagogiques

1. Noms en anglais ; **commentaires, docstrings et documentation en français**.
2. **Chaque module** commence par une docstring : rôle, **problème de la chaîne qu'il résout** (ex. `Résout P3 — effet rebond`), notion du cours (ex. `[Cours SMA — Contract Net]`, `[Cours PD — Value Iteration]`, `[Cours Architectures — Parameter Server]`).
3. **Chaque classe et fonction** : docstring (rôle, paramètres, retour, unités : kW vs kWh !). Commentaires qui expliquent le **pourquoi**.
4. **Formules** (bilan énergétique, enchère double, FedAvg, Bellman, Q-Learning, Gini) en commentaire au-dessus de leur implémentation, avec la référence.
5. **Simplicité d'abord** ; une classe = une responsabilité.
6. Typage partout ; `ruff` sans erreur.
7. **Tests** : conservation de l'énergie à chaque pas (production + import = consommation + stockage + export + pertes), aucun échange non couvert, capacité du transformateur respectée en C5/C6, charges vitales servies en premier en îlotage, intégrité des engagements ; intégration par scénario.
8. **Reproductibilité** : graines ; aucune constante magique (tout dans les YAML).
9. **Performance cible** : 40 bâtiments fluides à l'écran ; 500+ en mode sans interface.
10. **Documentation vivante** : `docs/chaine_des_problemes.md`, `docs/tracabilite_cours.md`, `docs/guide_soutenance.md` mis à jour à chaque sprint.
11. **Git** : le dépôt existe déjà (`.git` présent), ne le réinitialise pas. Branche `dev`, commits fréquents et atomiques (en français, `feat:`, `fix:`, `docs:`…), un tag par sprint, fusion dans la branche principale à la clôture si les tests passent. **Aucun `push`**, aucune réécriture d'historique. `.gitignore` (données, modèles lourds, environnements, secrets).

---

## 14. Processus de travail (autonome)

### 14.1 Mode autonome
1. Au début, pose **en une seule fois** les questions du §14.3, puis **ne t'arrête plus**.
2. Enchaîne **tous les sprints** (§15) sans validation. Fin de sprint : tests, rapport PDF daté, tag, `PROGRESS.md`, sprint suivant.
3. Face à un choix : décision raisonnable, ADR, et tu continues.
4. Face à un blocage : plans B (§16), sinon contournement documenté noté pour le bilan. Ne reste jamais bloqué.
5. Ce que tu ne peux pas faire : prépare tout, puis ajoute l'action au bilan final.
6. **Vérifie ton travail** : tests, scénarios exécutés, backend lancé (API et WebSocket), frontend construit sans erreur, captures d'écran pour les rapports et le README. Rien n'est « terminé » sans avoir été exécuté.
7. **Reprise** : `PROGRESS.md` à jour après chaque tâche significative.
8. **Sécurité** : n'agis que dans le dossier du projet ; pas de `push` ; pas d'installation système globale sans nécessité.

### 14.2 Rapports datés (trois types)
1. **Un rapport par sprint** : `rapports/AAAA-MM-JJ_sprint-NN_<titre>.pdf` : résumé exécutif, objectifs et statut, ce qui a été construit (schémas, **captures**), décisions (ADR), lien avec le cours (fichier:fonction), résultats, problèmes et solutions, parcours guidé des 3 à 5 fonctions clés, questions probables de l'enseignant avec réponses, points en suspens.
2. **Le rapport « Problèmes et solutions »** (exigence de l'étudiant) : `rapports/AAAA-MM-JJ_rapport-problemes-et-solutions.pdf`. Pour **chaque problème P1 à P10** :
   - le problème réel (contexte, pourquoi il compte, sources) ;
   - comment il se manifeste dans la simulation (capture + indicateur avant) ;
   - la solution SunShare et la notion du cours qu'elle mobilise ;
   - le résultat mesuré (indicateur après, graphique) ;
   - **le nouveau problème que cette solution a créé** et comment il a été traité à son tour ;
   - les limites qui restent.
   Le rapport se termine par un schéma de la **chaîne complète** P1 → P10 et une discussion : « Un système qui résout des problèmes en crée d'autres ; voici comment SunShare les anticipe. »
3. **Le rapport final** : `rapports/AAAA-MM-JJ_rapport-final.pdf` : système complet, architecture, résultats D1 à D9, correspondance avec le cours, impact, limites, améliorations.

### 14.3 Questions à poser une seule fois, au début
Détecte d'abord toi-même OS, CPU, RAM, versions de Python / Node / Docker, Docker Desktop lancé, état du dépôt git. Puis demande en un seul message :
1. **Date de soutenance** (calibrage MoSCoW).
2. **Ville marocaine** pour le gisement solaire (par défaut : Casablanca).
3. Accord pour installer les dépendances manquantes et utiliser Docker.
4. Toute autre information indispensable identifiée dans les cours.
Consigne les réponses dans `PROGRESS.md`. Sans réponse : valeur par défaut, notée, et tu continues.

### 14.4 Bilan final (obligatoire)
Écris `BILAN_FINAL.md` **et** affiche-le dans ton dernier message :
1. **Réalisé** : modules avec statut (✅ / ⚠️ + raison / ❌ + raison).
2. **Comment lancer** : commandes exactes, URL, déroulé du **mode Histoire**.
3. **Résultats clés** D1 à D9 (chiffres mesurés + figures), et **état de chaque problème P1 à P10** (résolu / partiellement / non, avec l'indicateur).
4. **Où trouver quoi** : les trois types de rapports (avec dates), guide de soutenance, traçabilité.
5. **Actions requises de l'étudiant** (s'il y en a) : liste **numérotée, précise et exécutable**.
6. **Limites et améliorations.**
7. **Conseils** : lire le guide de soutenance, répéter le mode Histoire, enregistrer une vidéo de secours.

---

## 15. Planning des sprints (enchaînés sans pause, ajustables selon la date de soutenance)

| Sprint | Contenu | Priorité | Terminé quand |
|---|---|---|---|
| **0 — Fondations** | Questions uniques, lecture des cours, dépôt, `CLAUDE.md`, `PROGRESS.md`, branche `dev`, environnement, Docker (XMPP), outils, générateur de rapports, benchmark Ray « hello world » | MUST | `make setup` et `make test` passent ; premier rapport PDF |
| **1 — Le quartier physique** | F1, F2 (pvlib + météo), F3 (profils + appareils), réseau et transformateur, C0 et C1 (statu quo 82-21), indicateurs énergie, courbe du canard | MUST | Journée simulée, énergie conservée (test), canard tracé |
| **2 — Visualisation v1** | API + WebSocket, frontend sobre : quartier, flux colorés, bandeau du jour, 3 graphiques, fiche maison, contrôle du temps | MUST | On comprend d'un coup d'œil qui produit, consomme, achète |
| **3 — Agents et marché** | F13 (ACL, LocalBus, SpadeBus), F4 agents maison, F5 M0 / M1 / M2 / M3, inspecteur de messages, carnet d'ordres | MUST | P2P fonctionnel sur les deux transports ; P1 mesuré et résolu |
| **4 — Batteries et coordination** | F6 B0 / B1 / B2, batterie communautaire, F7 (effet rebond puis appel à flexibilité, créneaux, prix de congestion) | MUST | P2 et P3 démontrés puis résolus, visibles |
| **5 — Prévision fédérée** | F8 baselines, GBM, LSTM ; local / centralisé / fédéré (Parameter Server Ray) ; indicateur de vie privée | MUST | Tableau de précision ; P5 résolu |
| **6 — Apprentissage par renforcement** | MDP documenté, Value / Policy Iteration (carte de politique), Q-Learning (B3), comparaison PD / QL, usure ; SHOULD : RL fédéré | MUST | P7 traité ; politiques comparées |
| **7 — Solidarité, confiance, humains** | F9 (4 mécanismes, Gini), F10 tricheurs et réputation, F12 foyers humains et adhésion partielle | MUST / SHOULD | P4, P6, P10 démontrés |
| **8 — Blackout et résilience** | F11 îlotage, priorités vitales, panne de l'agrégateur en direct, réseau dégradé | MUST | P8 démontré ; charges vitales tenues |
| **9 — Évaluation et impact** | Campagnes Ray C0 à C6 × scénarios, graphiques D1 à D9, F16 Ray Tune, F15 impact | MUST / SHOULD | `make experiments` régénère tout |
| **10 — Démo et finitions** | **Mode Histoire** (8 actes), Défiez l'IA, écran partagé, replay, polissage visuel sobre, guide de soutenance, README avec captures | MUST (Histoire, doc) / SHOULD | Mode Histoire complet exécuté de bout en bout sans erreur |
| **Clôture** | Rapport « Problèmes et solutions », rapport final, fusion `dev`, `BILAN_FINAL.md` + message final | MUST | Bilan affiché |

> Si le temps manque, couper dans cet ordre : consensus de prix M4, confidentialité différentielle, collusion, RL fédéré, écran partagé, Ray Tune. **Ne jamais couper** : mode Histoire, chaîne des problèmes P1 à P8 démontrée, marché P2P + SPADE, prévision fédérée, MDP (PD + QL), blackout, comparaison humains, code commenté, les trois types de rapports, bilan final.

---

## 16. Risques et plans de secours

| Risque | Plan B |
|---|---|
| API PVGIS / Open-Meteo inaccessible | Ciel clair pvlib + nuages stochastiques, documenté |
| Données de consommation introuvables | Profils synthétiques réalistes documentés ; téléchargement manuel ajouté au bilan |
| SPADE / XMPP instable | `LocalBus` pour les campagnes, SPADE pour la démo avec moins d'agents |
| Optimiseur centralisé trop lent | Horizon réduit, solveur plus simple, nombre de maisons réduit pour M1 |
| Le RL n'apprend pas | Récompense revue, espace d'états réduit, politique de PD comme référence |
| Interface surchargée | Revenir aux 3 graphiques, masquer le reste dans des panneaux repliés |
| Docker non lancé | Serveur XMPP intégré à SPADE ou `LocalBus` seul ; signalé dans le bilan |
| Démo qui plante le jour J | Replay + vidéo de secours |
| Dépassement du temps | MoSCoW strict |

---

## 17. Critères d'acceptation finaux (checklist de soutenance)
- [ ] `make demo` lance tout ; l'interface est **sobre et claire** (code couleur unique, légende, 3 graphiques).
- [ ] **Mode Histoire** en 8 actes fonctionnel de bout en bout.
- [ ] Problèmes **P1 à P8** chacun visible, mesuré et résolu ; P9 et P10 mesurés.
- [ ] Marché P2P (enchère double + Contract Net) sur agents SPADE en FIPA-ACL, comparé au statu quo et à l'agrégateur centralisé.
- [ ] Effet rebond démontré **puis** résolu par l'appel à flexibilité du transformateur.
- [ ] Prévision **fédérée** comparée au local et au centralisé (précision + données partagées).
- [ ] MDP de la batterie résolu par **programmation dynamique** et appris par **Q-Learning**.
- [ ] Solidarité avec indice de Gini ; réputation contre les tricheurs.
- [ ] Blackout : charges vitales maintenues en P2P ; panne de l'agrégateur démontrée.
- [ ] Foyers humains simulés comparés aux agents ; Défiez l'IA jouable.
- [ ] Résultats mesurés sur plusieurs graines, régénérables par `make experiments`.
- [ ] Tous les tests passent (dont la conservation de l'énergie) ; code commenté en français avec renvois au cours et au problème résolu.
- [ ] Rapports datés : sprints, **« Problèmes et solutions »**, final.
- [ ] `BILAN_FINAL.md` affiché avec la liste précise des actions restantes (s'il y en a).

---

## 18. Matrice de traçabilité cours ↔ projet (à compléter avec les chemins exacts)

| Notion du cours | Support | Où dans SunShare |
|---|---|---|
| Agent, autonomie, proactivité, objet vs agent | SMA | `agents/house.py` (vs panneau solaire = objet) |
| Agents réactifs / cognitifs / hybrides | SMA | foyers humains (réactifs), transformateur (cognitif), maisons (hybrides) |
| Négociation compétitive / coopérative | SMA | marché (compétitif), solidarité et îlotage (coopératif) |
| Speech acts, FIPA-ACL, engagements (COMMIT) | SMA | `communication/acl.py`, `protocols/` |
| Contract Net | SMA / TP SPADE | `protocols/bilateral_cnp.py`, `protocols/flexibility_cfp.py` |
| Interaction indirecte : tableau noir | SMA | carnet d'ordres `market/double_auction.py` |
| Confiance et rupture d'engagement | SMA | `trust/reputation.py` |
| Avantages / défis de l'IAD (vie privée, pannes, synchronisation, réseau) | SMA | P5, P8, P9, §12.2 |
| Mesa | Architectures | `NeighborhoodEngine` |
| SPADE | Architectures / TP | `communication/spade_bus.py` |
| Ray Tasks / Actors / Tune | Architectures, `test_ray.py` | `experiments/`, `federated/parameter_server.py`, `sizing_tune.py` |
| Client-serveur | Architectures | `agents/aggregator.py` (M1) |
| P2P / Gossip | Architectures | M2, M3, M4 |
| Parameter Server (sync / async) | Architectures | `learning/federated/` |
| Apprentissage fédéré et confidentialité | SMA / Architectures | F8, `metrics/privacy.py` |
| RL : agent, environnement, récompense, politique | Introduction RL | `learning/rl/` |
| MDP (S, A, P, R, γ), Markov, Bellman | MDP | `learning/rl/mdp.py` |
| Value / Policy Iteration | PD | `learning/rl/dynamic_programming.py` |
| Q-Learning, ε-greedy, apprentissage / évaluation | TP Q-Learning / SPADE | `learning/rl/q_learning.py` |

---

*Fin du cahier des charges. Claude Code : pose une seule fois les questions du §14.3, puis réalise tout le projet en autonomie, du Sprint 0 à la clôture, avec les trois types de rapports, et termine par le bilan final (§14.4).*
