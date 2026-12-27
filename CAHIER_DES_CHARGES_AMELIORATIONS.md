# CAHIER DES CHARGES DES AMÉLIORATIONS — SunShare, version 2

> **Module** : Intelligence Artificielle Distribuée, Master Sciences des Données et Analytique (SDA)
> **Étudiants** : Ouassim Derja et Badreddine Benhila
> **Destinataire** : Claude Code, qui réalise les tâches ; puis les étudiants et l'enseignant
> **Date** : 26 décembre 2026. **Point de départ** : branche `dev`, commit `e56e9f9`, 175 tests réussis, style sans erreur
> **Révision 2.1** : 26 décembre 2026, sur le commit `6b97edc`, 181 tests réussis. **Validée par les deux étudiants** (liste des changements ci-dessous)

**L'objectif en une phrase** : faire de SunShare une démonstration visuelle et chiffrée qui montre *quand*, *de combien* et *pourquoi* une IA distribuée fait mieux qu'une autre IA ou que pas d'IA du tout, et qui dit aussi où elle fait moins bien.

---

## Révision 2.1 : ce qui change

Cette révision tient compte des mesures de `experiments/verifications.py`, faites après la première version, et de `docs/propositions_amelioration.md`.

| Où | Changement | Raison |
|---|---|---|
| F4, A10 | la panne du carnet d'ordres est mesurée ; A10 couvre aussi l'agent transformateur | `verifications/pannes.json` |
| A10 | SHOULD → **MUST**, réalisé au lot 1 bis, retiré de la liste des coupes | c'est l'argument central d'un système distribué |
| A3 | MUST → **SHOULD**, déplacée du lot 4 au lot 6, retirée de « ne jamais couper » | gros risque sur le temps, sans preuve supplémentaire |
| §0 | travail sur `badreddine` ou `ouassim`, plus sur `dev` | `dev` n'existe plus sur GitHub |
| F9, A14.2 | la prime de réserve et la prévision du lendemain passent avant la saison | `verifications/hiver.json` |
| A14.3 | une solution précise à essayer : aider selon l'effort réel | proposition D |
| A13 | défense précisée : ordres regroupés par rue avec des masques | proposition C |
| A19 | ajout du coût complet de la triche et du gros vendeur | proposition F |
| A21, A22 | nouvelles améliorations : relance des messages perdus ; blackouts plus durs et taille de la réserve | propositions E, G et H |
| §1.3 | la colonne « Hiver » est précisée : journée d'hiver **nuageuse** | éviter de la comparer à des mesures faites sous une autre météo |

**Choix validés par les deux étudiants :**

1. **Branche de travail.** `dev` n'existe plus sur GitHub et n'est pas recréée. Badreddine travaille sur `badreddine` ; si Ouassim code en même temps, il crée sa branche `ouassim` depuis `main`. Chacun fusionne dans `main` à la fin d'un lot, une fois les tests passés.
2. **A10 en MUST.** Commencer par la panne du carnet d'ordres (élection simple, négociation bilatérale pendant la transition), puis le remplaçant de l'agent transformateur, dont la panne coûte moins cher.
3. **La 3D (A3) en SHOULD.** Réalisée après la page Preuves et le tutoriel (lot 6) : elle aide à comprendre le quartier mais ne prouve rien sur l'IA distribuée, et la 2D le montre déjà. Si le temps est court, se limiter à une version simple : bâtiments, soleil, fenêtres éclairées, blackout.

---

## 0. Mode d'emploi pour Claude Code

1. **Lire ce document en entier**, puis `CLAUDE.md`, avant de modifier du code.
2. **Priorité des documents.** Ce cahier complète `CAHIER_DES_CHARGES_SUNSHARE.md`. En cas de contradiction, c'est ce cahier qui gagne. Tout ce qui n'est pas mentionné ici reste valable.
3. **Mode autonome.** Aucune question n'est bloquante : choisir une solution raisonnable, l'écrire dans un ADR (à partir de `ADR-017`), continuer.
4. **Ordre de travail** : celui des lots (§6), et non celui du numéro des améliorations, qui classe leur intérêt.
5. **MoSCoW** : aucun COULD avant que tous les MUST soient terminés, testés et documentés.
6. **Règles inchangées** : travail sur sa propre branche (`badreddine` ou `ouassim`), fusionnée dans `main` à la fin d'un lot, commits atomiques en français, jamais de `push`, installation limitée au dossier, code et documents en français, identifiants en anglais, aucune constante magique, graines fixées.
7. **Honnêteté.** Aucun texte ne doit affirmer un avantage que la mesure ne montre pas. Un résultat défavorable se publie.
8. **Les chiffres de ce cahier** sont une photographie du 26 décembre 2026. Ne pas les recopier dans le code, l'interface ou les rapports : seuls les fichiers de `experiments/results/` font foi.

### Règles de `CLAUDE.md` à mettre à jour au lot 0

| Règle actuelle | Nouvelle règle |
|---|---|
| Source de vérité : le cahier d'origine | ajouter ce cahier, prioritaire en cas de contradiction |
| Trois graphiques au maximum | trois au maximum **sur l'écran du quartier** ; les écrans Preuves et Concepts en ont davantage, à raison d'un seul message par graphique |
| Une couleur a un seul sens (codes hexadécimaux) | le sens ne change pas ; chaque couleur a une valeur claire et une valeur sombre (§3.3) |

---

## 1. Diagnostic de l'existant

### 1.1 Ce qui est solide et ne doit pas être cassé

Moteur Mesa déterministe, conservation de l'énergie testée, cinq mécanismes de marché, messages FIPA-ACL sur deux transports, apprentissage fédéré, MDP résolu par programmation dynamique et Q-Learning, blackout, mode Histoire en huit actes, page hors ligne, rapports générés sans chiffre recopié.

### 1.2 Ce qui affaiblit le projet aujourd'hui

Constats vérifiés dans le code et par des mesures exploratoires (méthode en annexe A).

| # | Constat | Où | Conséquence | Traité par |
|---|---|---|---|---|
| F1 | **L'IA centralisée connaît l'avenir.** L'optimiseur lit la consommation et le soleil *réels* de la journée à venir ; le réglage `forecasting.method` est sans effet sur C3 | `agents/aggregator.py:45-46` | la comparaison avec SunShare n'est pas équitable | A2 |
| F2 | **Il manque un concurrent** : la même IA dans chaque maison, sans échange. Sans lui, on ne sépare pas l'effet de l'IA de l'effet de la *distribution* | `configs/configurations/` | la question « pourquoi distribuée ? » reste sans réponse | A2 |
| F3 | Le Bilan compare C1, C4 et C6, sur une seule graine ; **l'IA centralisée n'y figure pas** | `api/results.py`, `bilan()` | le jury ne voit pas la comparaison essentielle | A1 |
| F4 | **SunShare a encore un nœud très central** : le carnet d'ordres participe à 75 % des messages en C5 et 47 % en C6. Sa panne est mesurée : s'il tombe dès 7 h, une journée d'été coûte 249 DH au lieu de 137 (163 s'il tombe à 18 h). Aucun remplaçant n'est prévu | `agents/market_agent.py`, `experiments/verifications.py` | pas de coupure, mais une panne coûte cher : l'argument « pas de point unique de défaillance » n'est pas encore tenu hors blackout | A7, A10 |
| F5 | La « pointe du soir » (18 h à 22 h) passe de 53,8 à 2,2 kW, mais **la pointe sur 24 h ne passe que de 53,8 à 46,6 kW** : elle s'est déplacée vers 22 h 15. C5 fait mieux (31,5 kW) | `metrics/energy.py` | un lecteur attentif verra une présentation flatteuse | A14 |
| F6 | Les 23 foyers viennent tous **d'un seul foyer français** (jeu UCI n° 235) | `energy/loads.py`, `learning/forecasting/dataset.py` | l'apprentissage fédéré s'exerce sur des clients presque identiques | A16 |
| F7 | La vie privée est comptée en octets bruts (« 0 »), alors que les ordres de marché révèlent la quantité nette de chaque maison | `metrics/privacy.py` | l'affirmation est fragile | A13 |
| F8 | Résultats sur 10 graines, moyenne et écart-type, sans intervalle de confiance ni test ; robustesse aux hypothèses `[HYP]` inconnue | `experiments/` | insuffisant pour un master de science des données | A12 |
| F9 | La politique de batterie apprise perd en hiver contre la règle simple B1. La prime de réserve explique une partie de l'écart ; le reste est inexpliqué (A14) | `learning/rl/mdp.py` | objectif D7 partiel | A14 |
| F10 | Interface claire uniquement ; environ 40 lignes de composants et 30 lignes de styles contiennent une couleur en dur | `frontend/src/` | pas de thème sombre possible en l'état | A6 |
| F11 | Vocabulaire technique partout (C4, P3, Gini, CFP) et aucune aide dans l'interface | `frontend/src/` | difficile à prendre en main seul | A4, A8 |

### 1.3 Ce que disent les mesures : point de départ de l'argumentation

Coût total du quartier, en DH par jour (réseau + usure des batteries) :

| Approche | Été | Hiver nuageux | Origine |
|---|---|---|---|
| Sans IA, situation actuelle (C1) | 376,7 | 413,7 | campagne, 10 graines |
| Sans IA, batteries et règles simples (C2) | 323,9 | 373,5 | campagne, 10 graines |
| IA isolée : chaque maison pour soi | 262,2 | 307,0 | exploratoire, 5 graines |
| IA centralisée qui doit prévoir, un seul plan par jour | 160,8 | 259,3 | exploratoire, 10 graines |
| **IA distribuée, SunShare (C6)** | **136,6** | **262,8** | campagne, 10 graines |
| IA centralisée idéale, qui connaît l'avenir (C3) | 126,4 | 250,2 | campagne, 10 graines |

**Conditions.** Les lignes de campagne viennent des scénarios `journee_ete_ensoleillee` et `journee_hiver_nuageuse`. Ne pas les comparer aux coûts d'hiver de A14 (environ 205 DH par jour) : ceux-ci viennent du scénario `usure_batteries`, sous une météo d'hiver mixte.

**Lecture honnête, à respecter dans toute la communication du projet :**

- contre **pas d'IA**, l'avantage est net : 64 % de coût en moins l'été, 37 % l'hiver ;
- contre **une IA isolée**, l'essentiel du gain vient de la coopération : 48 % de moins l'été, 17 % l'hiver (mêmes 5 graines) ;
- contre **une IA centralisée réaliste**, SunShare gagne l'été (9 graines sur 10) mais pas l'hiver (1 sur 10). Ce concurrent ne replanifiait pas : une version plus forte (A2) peut réduire l'écart ou l'inverser ;
- contre **une IA centralisée idéale**, SunShare coûte 8 % de plus l'été et 5 % l'hiver : c'est le **prix de la décentralisation** ;
- si le serveur central tombe à midi, le coût de C3 augmente de 90 % l'été et de 44 % l'hiver (5 graines).

La thèse à défendre n'est donc pas « l'IA distribuée gagne partout », mais : **« elle s'approche du meilleur résultat possible, sans donner ses données à personne et sans dépendre d'un chef. »** C'est plus solide, et un jury ne peut pas la renverser avec le tableau des résultats.

---

## 2. Les améliorations, de la plus intéressante à la moins intéressante

### A1 — Page « Preuves » : pourquoi l'IA distribuée ? — MUST

**But.** Répondre en un écran à la question centrale du module, avec des courbes et des statistiques classées par importance.

**Les concurrents**, toujours désignés en français clair, jamais par leur seul code :

| Nom affiché | Code | Famille |
|---|---|---|
| Aujourd'hui | C1 | sans IA |
| Règles simples | C2 | sans IA |
| IA isolée | C2I (nouveau) | IA, sans coopération |
| IA centralisée | C3R (nouveau) | IA, un chef |
| **SunShare** | C6 | IA distribuée |
| Limite théorique | C3 | repère en pointillés, pas un concurrent |

**Les critères, dans l'ordre d'importance par défaut** (du plus vital au plus technique). L'ordre et sa justification sont dans `configs/evidence.yaml` :

1. besoins vitaux servis pendant un blackout ;
2. coût quand un nœud important tombe en panne ;
3. coût total du quartier et facture moyenne ;
4. part du revenu des foyers modestes dépensée en électricité ;
5. ce que l'on peut deviner sur un foyer (A13 ; en attendant, données brutes sorties) ;
6. énergie solaire perdue ;
7. pointe sur 24 h et surcharge du transformateur ;
8. CO₂ ;
9. messages échangés et temps de calcul.

Un bouton permet de trier plutôt par **écart mesuré** (taille d'effet, A12).

**Contenu de la page, de haut en bas :**

1. **Le verdict** : une phrase, puis un tableau critères × concurrents. Chaque case porte la valeur et un verdict face à SunShare : gagne, égalité, perd.
2. **La même journée, cinq quartiers** : courbes superposées de la puissance au transformateur et du coût cumulé, avec bande de confiance. Choix du scénario : été, hiver, panne du nœud central, blackout, messages perdus.
3. **D'où vient le gain ?** : graphique en cascade de « Aujourd'hui » à « SunShare », brique par brique (A9).
4. **Et si ça tourne mal ?** : courbes de dégradation, coût et besoins vitaux servis selon la part de nœuds en panne ou de messages perdus.
5. **Ce que l'IA distribuée perd** : bloc toujours visible, jamais replié : prix de la décentralisation, messages, cas où un autre concurrent gagne.
6. **Pourquoi ?** : les causes (coopération, information locale, absence de chef, vie privée, passage à l'échelle), chacune avec un bouton « Voir dans le quartier » qui lance le scénario correspondant.

**Réalisation.**
- `src/sunshare/experiments/evidence.py` calcule verdicts, intervalles et phrases, et écrit `experiments/results/evidence/evidence.json`. L'interface n'en déduit rien : elle affiche.
- API `/api/evidence` ; données embarquées dans la page hors ligne.
- SunShare est tracé en encre forte, les autres en gris avec étiquette directe et motif de trait. Aucune nouvelle couleur : le code couleur de l'énergie reste intact.
- Le Bilan de fin d'histoire devient un résumé de cette page : moyennes de campagne, et l'IA centralisée y figure.

**Critères d'acceptation.**
- [~] Un visiteur comprend le verdict en moins de dix secondes, sans défiler. *(le verdict est la première phrase de la page, visible sans défiler ; la durée n'a pas été chronométrée avec de vrais visiteurs)*
- [x] Chaque phrase de conclusion est produite à partir des données. Un test injecte des résultats défavorables et vérifie que la phrase devient « SunShare perd… ».
- [x] Aucune case n'annonce « gagne » si l'intervalle de confiance à 95 % de la différence contient 0.
- [x] Au moins un critère où SunShare n'est pas premier est visible, si les données le disent.

### A2 — Une comparaison équitable : les bons concurrents — MUST

**But.** Donner à chaque concurrent ses meilleures armes *réalistes*. C'est le fondement de A1.

1. **`C2I`, IA isolée.** Même politique de batterie apprise, planification des appareils par la maison seule, prévision apprise sur ses seules données ; ni marché, ni solidarité, ni batterie commune, ni message au transformateur. Ajouter la stratégie `flexibility.strategy: isole` et la méthode `forecasting.method: local`.
2. **`C3R`, IA centralisée réaliste.** Même programme linéaire, mais alimenté par des **prévisions** et replanifié à horizon glissant (`aggregator.replan_every_h`, 1 h par défaut). Le centre voit toutes les données : il reçoit donc le meilleur modèle *centralisé* disponible, pas le modèle fédéré.
3. **`C3`, limite théorique.** Inchangé, renommé « Centralisé idéal (connaît l'avenir) ». Il ne sert plus que de borne.
4. **Pannes symétriques.** Dans chaque architecture, on coupe le nœud le plus chargé : l'agrégateur en C3R, le carnet d'ordres en C6.

**Critères d'acceptation.**
- [x] **Test de non-clairvoyance** : modifier la météo et la consommation futures ne change aucune décision déjà prise par C3R, C2I ou C6.
- [x] Même graine, donc même météo et mêmes habitudes pour tous les concurrents.
- [x] Un ADR explique le choix des concurrents et ce que chacun a le droit de savoir.

### A3 — Le quartier en 3D — SHOULD

**But.** Faire comprendre d'un regard la vie du quartier. **Chaque élément 3D porte une information** ; la 3D n'est pas un décor.

| Élément | Information |
|---|---|
| Soleil et ombres | position réelle (azimut, élévation) à Safi, à l'heure simulée |
| Panneaux sur les toits | orientation réelle de la maison ; intensité selon la production ; barrés quand l'énergie est perdue |
| Fenêtres éclairées la nuit | consommation de la maison |
| Colonne contre le mur | niveau de la batterie |
| Voiture dans l'allée | présente, en charge ou non |
| Flux au sol, le long des rues | mêmes voies, mêmes couleurs et même épaisseur qu'en 2D |
| Transformateur | jauge verte, orange, rouge |
| **Blackout** | le quartier s'éteint ; seuls les bâtiments encore alimentés restent éclairés |

**Réalisation.**
- `three` et `@react-three/fiber` (versions 0.188 et 9.8.2 au 26 décembre 2026). Fiber exige `react < 19.4` : figer React en `~19.3.1`.
- Bouton **2D | 3D** ; la 2D reste complète et sert de repli sans WebGL 2. Choix mémorisé.
- Caméra libre (rotation, zoom), vues prêtes (ensemble, rue, transformateur, centre de santé), cadrage propre à chaque moment de l'histoire. Un clic sur une maison ouvre la même fiche qu'en 2D.
- L'API envoie en plus l'orientation des panneaux et la position du soleil à chaque pas (`energy/solar.py` la calcule déjà avec pvlib).
- Code 3D chargé à la demande. **Piège connu** : `tools/make_replay.py:48` n'embarque que le premier fichier JavaScript trouvé ; il faudra embarquer tous les morceaux, ou construire une version en un seul fichier pour la page hors ligne.
- Dire dans l'interface que les ombres sont visuelles : le modèle de production ne tient pas compte de l'ombrage entre bâtiments.

**Critères d'acceptation.**
- [x] 28 bâtiments à 50 images par seconde ou plus sur la machine du projet ; aucun rendu en continu lorsque la simulation est en pause.
- [x] Les huit actes se jouent en entier en 3D, dans les deux thèmes, y compris dans la page hors ligne.
- [x] Tout ce que montre la 3D reste accessible au clavier par la vue 2D.

### A4 — Bouton « Tutoriel » — MUST

**But.** Qu'une personne qui découvre le projet sache l'utiliser, le lancer, le tester et y jouer sans aide. Bouton toujours visible en haut à droite (touche `T`). Quatre onglets :

1. **Découvrir l'écran** : visite guidée d'une dizaine d'étapes. Chaque étape éclaire une zone réelle de l'écran et l'explique en deux phrases. Boutons Précédent, Suivant, Quitter.
2. **Lancer et exécuter** : les commandes avec bouton « Copier » (cmd, PowerShell, Linux), ce que chacune fait, ce que l'on doit voir, les pannes fréquentes.
3. **Tester** : expériences prêtes à lancer d'un clic (« Que se passe-t-il si 20 % des messages se perdent ? »), avec la question, ce qu'il faut observer, puis l'explication.
4. **Jouer** : des missions validées automatiquement par l'état de la simulation :
   - provoquer une surcharge du transformateur ;
   - la supprimer sans fermer le marché ;
   - démasquer un tricheur ;
   - couper le nœud le plus important et garder le quartier en marche ;
   - faire mieux que l'agent dans « Défiez l'IA ».

Plus un **lexique** avec recherche, tiré de `docs/glossaire.md`.

**Réalisation.** Textes et règles de validation dans `configs/tutorial.yaml` ; `docs/guide_interface.md` réutilise ces textes pour éviter deux versions. À la première visite, une invitation discrète ; jamais de lancement automatique pendant l'histoire.

**Critères d'acceptation.**
- [x] Un test de bout en bout parcourt toute la visite guidée et valide une mission.
- [x] Un test vérifie que chaque commande citée existe dans `tools/tasks.py`.
- [x] Les onglets 1, 2 et le lexique fonctionnent dans la page hors ligne ; ce qui exige le serveur est signalé, jamais cassé.

### A5 — Une interface refondue autour de quatre espaces — MUST

| Espace | Pour quoi | Contenu |
|---|---|---|
| **Histoire** | présenter | les huit actes, puis le bilan |
| **Laboratoire** | essayer | choix du quartier, du scénario et des perturbations ; écran partagé |
| **Preuves** | convaincre | A1 |
| **Concepts** | comprendre | graphe, complexité, fédéré, politique de batterie, chaîne des problèmes, exploration des données |

- **En haut à droite, partout** : Tutoriel, niveau de lecture (A8), thème (A6).
- **Simplifier l'écran du quartier** : une seule ligne pour les actes, une phrase pour le problème, une pour la solution ; le quartier occupe au moins les deux tiers de la largeur ; les six panneaux du bas se réduisent à Marché et Messages, les autres rejoignent Concepts.
- **Soigner** : échelle typographique et d'espacement unique, chiffres à chasse fixe, états vides et de chargement dessinés, transitions courtes et utiles, polices locales (aucun appel à Internet).
- **Mode présentation** (touche `P`) : textes agrandis pour le vidéoprojecteur, éléments secondaires masqués.
- **Adresses** : `#/histoire`, `#/laboratoire`, `#/preuves`, `#/concepts`, compatibles avec la page hors ligne.

**Critères d'acceptation.**
- [x] Utilisable sans défilement horizontal de 1280 à 1920 px de large, lisible à 900 px.
- [x] Navigation complète au clavier, focus visible, `prefers-reduced-motion` respecté.
- [x] Les raccourcis actuels (espace, flèches, N, S, Échap) fonctionnent toujours.
- [x] Captures avant et après dans le rapport.

### A6 — Thème clair ou sombre — MUST

- Trois choix : clair, sombre, automatique (réglage du système). Choix mémorisé, sans éclair blanc au chargement.
- Toutes les couleurs passent par des variables CSS. Plus aucune couleur en dur dans les composants ; un test le vérifie.
- Le sens des couleurs ne change pas d'un thème à l'autre (§3.3).
- La 3D, les graphiques et le graphe suivent le thème. Les figures des rapports PDF restent claires.

**Critères d'acceptation.**
- [x] Contraste d'au moins 4,5 pour le texte et 3 pour les éléments graphiques, dans les deux thèmes, vérifié par script.
- [x] Les six couleurs de l'énergie restent distinctes pour les daltoniens, dans les deux thèmes.
- [x] Tous les écrans capturés dans les deux thèmes, sans texte illisible.

### A7 — Le quartier vu comme un graphe — MUST

**Pourquoi c'est utile ici.** Une architecture distribuée *est* un graphe. La théorie des graphes transforme « point unique de défaillance » en une mesure.

**Premières mesures** (exploratoires, une journée d'été, graine 1) :

| Architecture | Part des messages passant par le nœud le plus chargé | Si on retire ce nœud |
|---|---|---|
| Centralisée (C3) | 100 % (agrégateur) | plus aucun lien entre les maisons |
| Enchère (C5) | 75 % (carnet d'ordres) | le graphe reste connexe, mais le marché s'arrête |
| SunShare (C6) | 47 % (carnet d'ordres) | idem |
| Négociation bilatérale | 9 % | rien ne s'arrête |
| Consensus | 10 % | rien ne s'arrête |

**À réaliser** (`src/sunshare/graph/`, avec `networkx`, déjà installé mais à déclarer dans `pyproject.toml`) :
1. **Trois graphes** : communication (qui parle à qui), échanges (qui vend à qui, pondéré en kWh), réseau physique (transformateur, rues, maisons).
2. **Mesures** : degré, centralité d'intermédiarité, densité, regroupement, points d'articulation, connectivité algébrique, part du nœud le plus chargé.
3. **Robustesse** : retrait de nœuds au hasard, puis ciblé ; taille de la plus grande composante et effet réel sur le coût.
4. **Topologies pour le consensus** : anneau, voisinage actuel, petit monde, complet. Relier la vitesse de convergence à la deuxième valeur propre de la matrice de voisinage. Elle vaut 0,974 aujourd'hui : l'information circule lentement, ce qui explique sans doute en partie le retard du consensus sur l'enchère.
5. **Dans l'interface** (Concepts) : graphe interactif, taille du nœud selon sa centralité, bouton « Couper ce nœud », comparaison côte à côte de l'étoile et du maillage.

**À savoir** : la matrice de `gossip_links` (`core/engine.py:395`) n'est pas doublement stochastique ; la moyenne obtenue est donc biaisée vers les maisons les plus connectées. Des poids de Metropolis corrigent ce biais, mais un essai sur 10 graines n'a pas réduit le coût (+2,4 DH, intervalle de −0,7 à +5,5). À présenter comme un résultat de théorie, pas comme un gain.

**Critères d'acceptation.**
- [x] Les mesures sont vérifiées sur des graphes dont la réponse est connue (étoile, anneau, complet).
- [x] Le tableau ci-dessus est régénéré par `make experiments`, sur plusieurs graines.

### A8 — Deux niveaux de lecture : Simple et Expert — MUST

**But.** Simplifier ce qui doit l'être, détailler ce qui le mérite, sans faire deux interfaces.

| | Simple (par défaut) | Expert |
|---|---|---|
| Configurations | « Aujourd'hui », « SunShare » | + codes C1, C6 |
| Équité | « Les foyers modestes dépensent 1,5 % de leur revenu » | + indice de Gini et sa formule |
| Résultats | valeur et verdict | + intervalle, test, taille d'effet, nombre de graines |
| Messages | « Le transformateur demande de l'aide » | + message FIPA-ACL complet |
| Concepts | schéma et une phrase | + formule, complexité, lien vers le code et le cours |

Toute notion technique affichée porte une infobulle tirée du lexique.

**Critères d'acceptation.**
- [x] En mode Simple, aucun code (C1, P3, D4) ni sigle non expliqué n'apparaît ; un test parcourt les écrans pour le vérifier.
- [x] Changer de niveau ne relance pas la simulation.

### A9 — Quelle brique apporte quoi ? Ablation et valeur de Shapley — SHOULD

**But.** Classer les composants de SunShare par importance *mesurée*.

- Cinq briques activables : échanges entre voisins, coordination avec le transformateur, batterie apprise, batterie commune et solidarité, prévision fédérée.
- Simuler les 2⁵ = 32 combinaisons, sur les mêmes graines, en parallèle avec Ray.
- Calculer la **valeur de Shapley exacte** de chaque brique : sa contribution moyenne sur tous les ordres d'ajout possibles (théorie des jeux coopératifs).
- Résultat : la cascade de A1 et un classement par critère (coût, équité, pointe).

**Critères d'acceptation.**
- [x] La somme des contributions est égale à l'écart total entre « aucune brique » et « toutes » (test).
- [x] Une brique inutile ou nuisible sur un critère est affichée comme telle.

### A10 — Survivre à la panne d'un service commun : élection d'un remplaçant — MUST

**But.** Corriger F4 : SunShare ne doit dépendre d'aucun nœud, blackout ou non.

**Déjà mesuré** (C6, 10 graines, sans relève ; `verifications/pannes.json`), coût en DH par jour :

| Panne | Été ensoleillé | Hiver nuageux |
|---|---|---|
| Aucune | 136,6 | 262,8 |
| Carnet d'ordres dès 7 h | 249,0 | 305,1 |
| Carnet d'ordres à 18 h | 163,3 | 268,1 |
| Agent transformateur dès 7 h | 161,6 | 264,1 |

Sans l'agent transformateur dès 7 h, la surcharge revient aussi dans le scénario de l'effet rebond (0,65 h par jour). Pendant un blackout, tous les besoins vitaux restent servis dans chacun de ces cas.

1. Réglage `market.fail_hour`, et bouton « Couper le nœud le plus chargé » dans le Laboratoire.
2. **Détection** : absence de réponse du carnet d'ordres pendant un délai borné.
3. **Relève** : les maisons élisent un nouvel hôte du carnet par un algorithme d'élection (Bully). Pendant la transition, négociation bilatérale directe. Prévoir aussi un remplaçant pour la prévision du matin de l'agent transformateur.
4. **Mesures** : durée de l'interruption, messages de l'élection, coût de la panne. Repère existant : sans marché du tout, C5 passe de 142,6 à 263,1 DH par jour.

**Critères d'acceptation.**
- [x] Un seul hôte élu, même si plusieurs maisons lancent l'élection ou si des messages se perdent (test).
- [x] Avec la relève, le coût d'une panne se rapproche de celui d'une journée sans panne ; l'écart restant est publié.
- [x] Même scénario joué en centralisé et en distribué, côte à côte.
- [x] Fonctionne avec `LocalBus` et `SpadeBus`.

### A11 — Complexité et passage à l'échelle — MUST

**But.** Dire ce que coûte chaque algorithme quand le quartier grandit, en théorie puis en mesure.

- **Tableau théorique** : enchère double, négociation bilatérale, consensus, programme linéaire, FedAvg, Value Iteration, Q-Learning ; coût en calcul et en messages selon le nombre de maisons, de voisins et de tours.
- **Mesure** : de 28 à 1 000 bâtiments environ, plusieurs répétitions, pente estimée en échelle logarithmique.
- **Distinguer** le temps de simulation (tout sur une machine) du **temps du nœud le plus chargé**, seul pertinent pour un système réel où chaque maison calcule chez elle.

**Premières mesures** (exploratoires, une répétition) :

| Bâtiments | Programme linéaire central (s) | Messages par bâtiment et par pas : C3 / C5 / C6 / bilatéral |
|---|---|---|
| 28 | 0,11 | 2,0 / 2,0 / 2,9 / 18,3 |
| 112 | 0,44 | 2,0 / 2,0 / 2,9 / 17,7 |
| 448 | 5,27 | 2,0 / 2,0 / 2,9 / non mesuré |

**Attention à la conclusion** : à cette taille, l'optimiseur central tient encore très bien, avec un exposant voisin de 1,4. Ne pas écrire que le centralisé « ne passe pas à l'échelle » si la mesure ne le montre pas.

**Critères d'acceptation.**
- [x] Chaque pente est publiée avec son intervalle de confiance.
- [x] La théorie et la mesure sont affichées sur le même graphique, et tout écart est commenté.

### A12 — Rigueur statistique et robustesse aux hypothèses — MUST

- **30 graines** par variante (au lieu de 10), comparaisons **appariées** : même graine, même journée.
- **Intervalle de confiance à 95 %** par bootstrap, test de Wilcoxon signé, correction de Holm pour les comparaisons multiples, taille d'effet.
- **Robustesse aux hypothèses** : tirer 200 jeux de valeurs `[HYP]` dans des plages plausibles (hypercube latin) et répondre à deux questions :
  - dans quel pourcentage de ces mondes SunShare bat-il chaque concurrent ?
  - quelles hypothèses font basculer la conclusion ? (diagramme en tornade)
- Plages dans `configs/experiments/sensibilite.yaml`, chacune justifiée.

**Critères d'acceptation.**
- [x] Les fonctions statistiques sont testées contre des cas connus.
- [~] Toute valeur affichée en mode Expert porte son intervalle et son nombre de graines. *(en partie : vrai pour toutes les comparaisons entre architectures ; quelques tableaux secondaires (erreur par méthode, pointe pendant le Ramadan) ne montrent que la moyenne)*
- [x] Durée de `make experiments` mesurée et annoncée ; une option rapide permet de vérifier la chaîne complète.

### A13 — Vie privée : mesurer la fuite au lieu de la déclarer — SHOULD

- **Un attaquant** observe tout ce qui sort des maisons (données brutes en centralisé ; ordres, réponses au transformateur et paramètres fédérés en distribué) et tente de deviner la courbe de consommation et la présence des habitants.
- **Score** : qualité de la reconstruction, comparée à un attaquant qui ne connaît que l'heure.
- **Défenses** : ordres arrondis ; ordres regroupés par rue par agrégation sécurisée (des masques aléatoires qui s'annulent dans la somme) ; bruit de confidentialité différentielle sur les paramètres envoyés.
- **Résultat** : une courbe « vie privée contre coût ».
- **Difficulté** : avec des ordres regroupés, il faut encore répartir l'énergie et les paiements dans la rue sans tout révéler, et adapter la vérification des tricheurs.

**Critères d'acceptation.**
- [x] L'indicateur « 0 octet » reste, mais il est accompagné du score de l'attaquant.
- [x] Le paramètre ε n'est annoncé que si les contributions sont bornées ; sinon, parler simplement de « bruit ajouté ».

### A14 — Corriger les points faibles connus — MUST

1. **Pointe déplacée (F5).** Publier partout la pointe sur 24 h à côté de la pointe du soir. Puis la réduire en C6 : le transformateur ne réagit qu'à 85 % de sa capacité (53,6 kW), donc un pic à 46 kW passe inaperçu. Lui donner un objectif de lissage et décaler les recharges de batterie de 22 h.
2. **Batterie apprise en hiver (F9).** Régler la prime de réserve et ajouter à l'état du MDP le soleil prévu pour le lendemain (non testé), réentraîner, comparer sur de nouvelles graines. Déjà mesuré en hiver, en DH par jour (`verifications/hiver.json`, 5 graines) :

   | Politique | Avec la prime | Sans la prime |
   |---|---|---|
   | Règle simple B1 (sans apprentissage) | 203,6 | sans objet |
   | Table actuelle, toutes saisons | 205,2 | 204,3 |
   | Table d'hiver, autant de journées | 207,5 | 204,1 |

   La saison dégrade le résultat avec la prime, et n'apporte presque rien sans elle : elle n'est pas la piste principale. Aucune table ne bat B1 en moyenne.
3. **Équité dans le quartier de la démo (D4).** Aider les foyers modestes sans charger les foyers moyens. À essayer d'abord : répartir l'aide selon la part du revenu réellement dépensée en électricité, et non selon une liste fixe (`solidarity/desk.py`, `solidarity/community_battery_policy.py`). Le revenu est sensible : chaque foyer déclare une tranche, pas un montant. Si rien ne marche, expliquer la limite dans l'interface.
4. **Bilan et guide de soutenance** : les aligner sur les nouvelles comparaisons.

**Critères d'acceptation.**
- [x] La pointe sur 24 h de C6 est au plus égale à celle de C5, sans surcoût significatif ; sinon, l'arbitrage est publié.
- [x] En hiver, la batterie apprise fait au moins aussi bien que B1 sans perdre son avance en été ; sinon, le résultat est publié.
- [x] Le Gini de l'effort baisse dans les deux quartiers, sans que l'effort des foyers modestes dépasse celui d'aujourd'hui ; sinon, l'arbitrage est publié.
- [x] Les verdicts D1 à D9 sont recalculés automatiquement.

### A15 — Apprentissage par commérage : du fédéré sans serveur — SHOULD

- Aujourd'hui, l'apprentissage fédéré passe par un Parameter Server, donc par un nœud central. Le cours cite l'alternative, le **Gossip Learning** : chaque maison moyenne son modèle avec celui de ses voisins.
- Comparer local, fédéré synchrone, fédéré asynchrone, commérage et centralisé : erreur par tour, messages, charge du nœud le plus chargé, comportement en cas de panne du serveur.
- Réutiliser les topologies de A7.

**Critère d'acceptation.**
- [x] Les écarts sont donnés avec leur intervalle de confiance : l'erreur à 24 h va aujourd'hui de 41,9 % (centralisé) à 43,7 % (local), des écarts faibles qu'il ne faut pas exagérer.

### A16 — De vraies données multi-foyers et leur exploration — SHOULD

**Jeux candidats** (vérifier la licence exacte avant tout téléchargement et toute mise dans le dépôt) :

| Jeu | Intérêt | À vérifier |
|---|---|---|
| [Low Carbon London](https://data.london.gov.uk/dataset/smartmeter-energy-consumption-data-in-london-households-vqm0d) : 5 567 foyers, 30 min, 2011 à 2014 | groupes sociaux (Acorn) ; 1 122 foyers au tarif variable en 2013, donc de **vraies réactions humaines aux prix** pour régler `humans.adhesion` | licence ; une [version remaniée](https://doi.org/10.4121/FBBE775B-48D8-469F-A39B-B64488BFD6FD) de 4 443 foyers est publiée en CC BY 4.0 |
| [UCI n° 321](https://archive.ics.uci.edu/dataset/321/electricityloaddiagrams/) : 370 clients, 15 min, 2011 à 2014 | même pas de temps que SunShare | licence ; clients pas tous résidentiels |

- **Exploration** : qualité, valeurs manquantes, saisonnalité, distributions ; typologie des foyers par regroupement de courbes (k-means, score de silhouette), projection en deux dimensions.
- **Fédéré réaliste** : clients enfin différents ; mesurer cette hétérogénéité et son effet.
- Un carnet `notebooks/exploration.ipynb` et un résumé visuel dans Concepts.
- Limite à redire : ces foyers ne sont pas marocains.

**Critère d'acceptation.**
- [x] `make data` reste facultatif : la démo fonctionne avec un extrait préparé, léger et versionné si la licence l'autorise ; sinon, avec les données actuelles.

### A17 — « Défiez l'IA », version 2 — COULD

Trois adversaires au choix (règles simples, IA isolée, SunShare) ; un rôle supplémentaire, **chef central du quartier**, pour ressentir la difficulté de tout décider seul ; après chaque tour, ce que l'agent aurait fait et pourquoi ; meilleurs scores gardés dans le navigateur.

### A18 — Prévisions avec intervalle — COULD

Prévision conforme (*conformal prediction*) : une fourchette à 90 % au lieu d'un seul chiffre, avec son taux de couverture réel. La maison garde une réserve plus grande quand l'incertitude est forte.

### A19 — Des tricheurs plus malins — COULD

Triche discrète (juste sous la tolérance), intermittente, ou à deux. Comparer la réputation à un détecteur d'anomalies (Isolation Forest) : précision, rappel, courbe ROC, honnêtes écartés à tort.

- **Coût complet de la triche** : avec la réputation, les pertes directes des voisins tombent à 0 DH, mais le quartier paie encore 130 DH par jour, contre 119 sans tricheur. Publier ce coût.
- **Gros vendeur** : la batterie commune gagnerait 5,4 DH de plus par jour en demandant 40 % de plus. Surveiller ce cas.

### A20 — Scénario Ramadan — COULD

Habitudes décalées (repas du soir et de l'aube) et heure légale : le Maroc repasse à GMT pendant ce mois ([Médias24](https://medias24.com/2026/02/10/le-maroc-passe-a-lheure-gmt-ce-dimanche-15-fevrier-1625665/)). Aucune donnée publique n'a été trouvée sur la consommation pendant cette période : profils marqués `[HYP]`.

### A21 — Relance des messages perdus — SHOULD

Avec 5 % de messages perdus, le quartier paie 12 % de plus ; avec 20 %, 42 % de plus. Ajouter un accusé de réception et une relance bornée.

**Critères d'acceptation.**
- [x] Le gain est publié à côté du nombre de messages supplémentaires.
- [x] Un message reçu deux fois n'est traité qu'une fois (test).

### A22 — Blackouts plus durs et taille de la réserve — SHOULD

- **Déjà mesuré.** Avec 60 kWh, tout le vital est servi pendant 6 heures d'hiver nuageux et 24 heures d'été ; pendant 24 heures d'hiver nuageux, 82 % en moyenne et 58 % dans le pire tirage.
- **Taille.** Une batterie de 30 kWh coûte moins cher au quartier (284 DH par jour contre 294, équipements compris), mais ne sert que 87 % du vital pendant 6 heures d'hiver nuageux. **Garder 60 kWh** et écrire cette raison dans le cahier d'origine.
- **Reste à faire.** Essayer 48 heures, trouver la durée où le vital commence à manquer, mieux économiser la réserve.

**Critère d'acceptation.**
- [x] La durée tenue sans perte de vital est publiée pour l'été et pour l'hiver nuageux.

---

## 3. Spécifications de l'interface

### 3.1 Maquette de l'écran du quartier

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ ☀ SunShare   Histoire  Laboratoire  Preuves  Concepts   [Tutoriel] [Simple▾] [◐]│
├──────────────────────────────────────────────────────────────────────────────┤
│ ●━●━●━○━○━○━○━○  Acte 3. On se coordonne          13 h ☀ 30 °C    ▶  +15  1 h/s │
│ Problème : …            Solution : …               [13 h] [CFP] [22 h]  Suivant →│
├───────────────────────────────────────────────────────┬──────────────────────┤
│                                              [2D | 3D] │  Courbe du canard     │
│                                                        ├──────────────────────┤
│                  LE QUARTIER                           │  Transformateur       │
│                                                        ├──────────────────────┤
│  4 compteurs au plus, posés sur la carte               │  Effort par revenu    │
├───────────────────────────────────────────────────────┴──────────────────────┤
│ Légende permanente                                       Marché   Messages    │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Règles

- Un écran, une question. Un graphique, un message, écrit en titre sous forme de phrase.
- Étiqueter directement les courbes plutôt que de renvoyer à une légende.
- Toujours une unité, toujours un point de comparaison.
- Un état ne se lit jamais par la couleur seule : ajouter une icône, un motif ou un mot.
- Aucune animation décorative.

### 3.3 Couleurs

Le sens est inchangé. Les valeurs sombres sont un **point de départ**, à ajuster jusqu'à réussir les contrôles de A6.

| Sens | Clair (actuel) | Sombre (départ) |
|---|---|---|
| Solaire | `#eda100` | `#f5b83d` |
| Entre voisins | `#008300` | `#3fb950` |
| Batterie | `#2a78d6` | `#5aa2f5` |
| Solidaire | `#4a3aa7` | `#a393f5` |
| Réseau | `#7a7a78` | `#9c9c98` |
| Alerte | `#dc3c3d` | `#ff6b66` |
| Fond de page | `#f9f9f8` | `#121416` |
| Surface | `#ffffff` | `#1b1e21` |
| Texte | `#191919` | `#ececea` |

### 3.4 Budget technique

- Premier affichage sans la 3D : 400 Ko de JavaScript au plus (276 Ko aujourd'hui).
- Aucune requête vers Internet : polices, icônes et modèles 3D sont dans le dépôt.
- Aucune erreur dans la console sur l'ensemble des captures.

---

## 4. Concepts introduits ou renforcés

| Concept | Discipline | Statut | Amélioration |
|---|---|---|---|
| Client-serveur contre pair à pair, à armes égales | cours Architectures | renforcé | A1, A2 |
| Gossip Learning | cours Architectures | nouveau | A15 |
| Parameter Server, synchrone et asynchrone | cours Architectures | renforcé | A15 |
| MDP, Q-Learning, programmation dynamique | cours MDP et PD | renforcé | A14 |
| Contract Net, confiance | cours SMA | renforcé | A10, A19 |
| Élection de leader | systèmes distribués | nouveau | A10 |
| Centralité, connectivité, topologies | théorie des graphes | nouveau | A7 |
| Complexité théorique et empirique | algorithmique | nouveau | A11 |
| Valeur de Shapley, prix de la décentralisation | théorie des jeux | nouveau | A1, A9 |
| Tests appariés, bootstrap, taille d'effet, sensibilité | statistique | nouveau | A12 |
| Attaque par inférence, confidentialité différentielle | vie privée | nouveau | A13 |
| Exploration, regroupement, données non identiques | science des données | nouveau | A16 |
| Prévision conforme, détection d'anomalies | apprentissage automatique | nouveau | A18, A19 |

Pour chaque concept réalisé : une fiche courte dans l'espace Concepts (l'idée en une phrase, un visuel interactif, la formule en mode Expert, le fichier à lire), et une ligne dans `docs/tracabilite_cours.md`.

---

## 5. Architecture des ajouts

```
configs/configurations/C2I.yaml, C3R.yaml      nouveaux concurrents (A2)
configs/evidence.yaml                          critères, ordre et justification (A1)
configs/tutorial.yaml                          visite, expériences, missions, commandes (A4)
configs/experiments/                           ablation, echelle, pannes, sensibilite
src/sunshare/graph/                            build, metrics, robustness, topologies (A7)
src/sunshare/coordination/election.py          relève du carnet d'ordres (A10)
src/sunshare/learning/federated/gossip.py      fédéré sans serveur (A15)
src/sunshare/privacy/                          attacker, defenses (A13)
src/sunshare/experiments/                      statistics, evidence, ablation, scaling, sensitivity
frontend/src/spaces/                           histoire, laboratoire, preuves, concepts (A5)
frontend/src/scene3d/                          vue 3D, chargée à la demande (A3)
frontend/src/tutorial/                         tutoriel (A4)
```

Principes conservés : l'interface ne calcule rien ; tout nouveau mécanisme s'active par un réglage YAML et se désactive de la même façon ; chaque module commence par son rôle, le problème résolu et la notion mobilisée.

---

## 6. Lots de réalisation

L'ordre suit les dépendances : mesurer juste d'abord, montrer ensuite.

| Lot | Contenu | Terminé quand |
|---|---|---|
| **0. Préparation** | mise à jour de `CLAUDE.md` et `PROGRESS.md`, copie de référence des résultats actuels, captures « avant » | 181 tests toujours verts |
| **1. Mesurer juste** | A2, A12, A14 | nouveaux concurrents simulés, non-clairvoyance testée, statistiques en place |
| **1 bis. Tenir sans chef** | A10 (moteur et mesures) | relève du carnet d'ordres et de l'agent transformateur testée, coût des pannes publié |
| **2. Socle de l'interface** | A5, A6, A8 | quatre espaces, deux thèmes, deux niveaux ; les huit actes passent |
| **3. Convaincre** | A1, A9 | page Preuves complète, alimentée par la campagne |
| **4. Comprendre** | A7, A11, bouton de panne de A10 | graphe interactif, courbes de complexité, relève visible dans le Laboratoire |
| **5. Guider** | A4 | tutoriel complet, écrit une fois l'interface stable |
| **6. Le quartier en 3D** | A3 | huit actes en 3D, page hors ligne comprise |
| **7. Science des données** | A13, A21, A15, A16, A22 | attaque, relance des messages, commérage, données multi-foyers, blackouts longs |
| **8. Bonus** | A17 à A20 | selon le temps restant |
| **9. Clôture** | campagne complète, rapports, captures, page hors ligne, guide de soutenance, bilan, fusion dans `main` si tout est vert | critères du §7 remplis |

**Fin de chaque lot** : `make test`, captures dans les deux thèmes, page hors ligne vérifiée, `PROGRESS.md` à jour, étiquette git `v2-lot-N`.

**Si le temps manque, couper dans cet ordre** : A20, A19, A18, A17, A3, A16, A22, A15, A21, A13, A9.
**Ne jamais couper** : A1, A2, A4, A5, A6, A10, A12.

### Rapports

Un seul nouveau rapport, `rapports/AAAA-MM-JJ_rapport-ameliorations.pdf` : ce qui a changé, pourquoi, avant et après, résultats favorables et défavorables, concepts mobilisés. Le rapport final, le README, le bilan et le guide de soutenance sont mis à jour par `make report`. Les rapports de sprint ne sont pas refaits.

---

## 7. Critères d'acceptation finaux

- [~] En moins de dix secondes sur la page Preuves, on sait ce que l'IA distribuée apporte, et ce qu'elle perd. *(même remarque : non chronométré avec de vrais visiteurs)*
- [x] L'IA centralisée et l'IA isolée sont comparées à armes égales ; aucune ne connaît l'avenir.
- [~] Chaque résultat affiché repose sur 30 graines, avec intervalle de confiance. *(en partie : vrai pour la campagne, l'ablation, l'incertitude, les tricheurs et le Ramadan ; 10 tirages pour la vie privée, le commérage, le graphe et les longs blackouts, plus lents, 3 pour les foyers de Londres. Le nombre est écrit à chaque fois)*
- [x] Une panne du carnet d'ordres ou de l'agent transformateur est relevée sans intervention.
- [x] Le quartier s'affiche en 2D, et en 3D si A3 est réalisée, en clair et en sombre, avec le même sens des couleurs.
- [x] Le bouton Tutoriel permet à un débutant de comprendre l'écran, de lancer le projet, de le tester et d'y jouer.
- [x] Le graphe des agents et les courbes de complexité sont interactifs et régénérables.
- [x] Les huit actes, le jeu et la page hors ligne fonctionnent de bout en bout.
- [x] Tous les anciens tests passent, et chaque amélioration a les siens.
- [x] Aucun chiffre de résultat n'est écrit à la main dans l'interface ou les rapports.
- [x] `docs/tracabilite_cours.md`, `docs/sources.md`, `docs/architecture.md` et les ADR sont à jour.

---

## 8. Risques et plans de secours

| Risque | Plan de secours |
|---|---|
| L'IA centralisée réaliste bat SunShare sur le coût | le publier ; l'argument repose alors sur les pannes, la vie privée et le faible écart |
| La 3D est lente ou illisible | réduire ombres et détails ; la 2D reste la vue de référence |
| La page hors ligne devient trop lourde (9,8 Mo aujourd'hui) | version en un fichier avec 3D simplifiée, ou 3D désactivée hors ligne et signalée |
| La campagne devient trop longue | option rapide ; moins de graines pour la seule étude de sensibilité |
| L'interface se surcharge | déplacer vers Concepts ou vers le mode Expert ; ne rien ajouter à l'écran du quartier |
| Licence de données incertaine | garder les données actuelles, fournir seulement le script de préparation |
| Une nouveauté casse un acte | les huit actes sont rejoués par le test de bout en bout à chaque lot |

---

## 9. Idées écartées

| Idée | Raison |
|---|---|
| Assistant conversationnel (LLM) | exige Internet et une clé, réponses non reproductibles, n'éclaire pas l'IA distribuée |
| Blockchain | la réputation et les signatures suffisent ; complexité sans gain mesurable |
| Apprentissage par renforcement profond | moins explicable que la table actuelle, contraire à l'exigence « expliquer chaque ligne » |
| Plusieurs quartiers reliés | intéressant, mais c'est un nouveau projet ; à citer en perspective |
| Calcul électrique fin (tension, pertes) | hors du module |

---

## Annexe A — D'où viennent les mesures exploratoires

Mesures faites le 26 décembre 2026 sur le commit `e56e9f9`, avec des scripts temporaires **non versionnés**. Elles servent à orienter le travail, pas à conclure ; les lots 1, 1 bis, 3 et 4 doivent les refaire proprement.

| Mesure | Méthode | Limite |
|---|---|---|
| IA isolée | C2 avec `storage: B3`, `flexibility: coordonne`, `forecasting: federe` ; 5 graines | utilise encore l'annonce du transformateur et le modèle fédéré ; C2I sera plus strict |
| IA centralisée qui prévoit | entrées de `solve_day` remplacées par les prévisions fédérées ; 10 graines | un seul plan par jour, sans replanification : concurrent affaibli |
| Panne du serveur à midi | C3 avec `aggregator.fail_hour: 12` ; 5 graines | une seule heure de panne testée |
| Graphe des messages | comptage des couples émetteur et destinataire sur le bus ; graine 1 | une seule journée |
| Passage à l'échelle | composition du petit quartier multipliée par 1 à 16 ; graine 1 | une seule répétition, temps variables |
| Poids de Metropolis | remplacement de `gossip_links` ; 10 graines | une seule saison |

*Fin du cahier des charges des améliorations. Claude Code : commencer par le lot 0, puis enchaîner les lots dans l'ordre jusqu'à la clôture.*
