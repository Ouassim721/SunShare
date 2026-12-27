<!-- Généré par « make report » depuis rapports/src/guide-interface.md : modifier ce dernier. -->
# Guide de l'interface SunShare

*Ce que l'on voit à l'écran, ce que cela veut dire, et comment jouer les huit actes*

> **En deux phrases.** SunShare simule une journée de 24 heures dans un quartier de Safi où chaque bâtiment est un *agent* : un petit programme qui décide seul quand consommer, stocker, vendre ou acheter son électricité. L'interface montre cette journée quart d'heure par quart d'heure et raconte, en huit actes, les problèmes que ces agents résolvent, et ceux que leurs solutions créent.

# Démarrer

1. Dans un terminal ouvert dans le dossier du projet, tapez `make demo` (dans PowerShell : `.\make demo`).
2. Le navigateur s'ouvre sur `http://localhost:8000`. Pendant le chargement, la page affiche « Le quartier se réveille… ».
3. L'acte 1 s'affiche tout seul, à 7 h du matin, en pause.

**Sans rien installer**, ouvrez `demo_hors_ligne.html` d'un double-clic. Cette page rejoue les actes 1 à 7 et leurs variantes, et contient les espaces Preuves et Concepts. Elle ne permet ni d'ouvrir la fiche d'une maison, ni de jouer l'acte 8, ni de lancer une autre journée.

## Six notions pour tout comprendre

| Notion | Ce que cela veut dire ici |
|---|---|
| kW (kilowatt) | une puissance, à un instant : « la maison consomme 2 kW en ce moment » |
| kWh (kilowattheure) | une quantité d'énergie, cumulée : « 10 kWh perdus depuis ce matin » |
| DH | dirham marocain : factures et prix |
| Agent | un programme qui représente un bâtiment, le transformateur ou la batterie commune, et qui décide seul |
| Transformateur | l'appareil qui relie le quartier au réseau national ; au-delà de sa capacité, il chauffe et s'use |
| Configuration | une manière d'organiser le quartier, de C0 à C6 (tableau ci-dessous) |

Une journée simulée va de 7 h du matin à 7 h le lendemain, par pas d'un quart d'heure. **Entre deux pas, l'écran glisse** : l'heure, le soleil et les flux avancent en continu. Les décisions, elles, se prennent tous les quarts d'heure, et une pause montre toujours un état calculé. Le quartier de la démonstration compte 28 bâtiments : 23 maisons (M1 à M23), deux commerces, une école, un centre de santé et une pompe à eau.

| Code | Nom affiché | Ce qui change |
|---|---|---|
| C0 | Sans solaire | aucun panneau : tout vient du réseau |
| C1 | Statu quo 82-21 | des panneaux, mais la loi limite la revente au réseau ; le surplus est perdu |
| C2 | Batteries individuelles | chaque maison stocke son propre surplus |
| C3 | Agrégateur centralisé | un serveur central décide pour tout le monde |
| C4 | P2P naïf | les voisins se vendent leur surplus, sans coordination |
| C5 | P2P coordonné | en plus, le transformateur négocie avec les maisons |
| C6 | SunShare complet | en plus : solidarité, réputation, prévision partagée sans données, batterie pilotée par apprentissage, îlotage |

Les codes P1 à P10 désignent les dix problèmes étudiés ; l'espace Concepts, page « Chaîne des problèmes », les présente tous.

**Ces codes ne s'affichent qu'au niveau Expert.** Au niveau Simple, choisi au départ, l'écran dit « Aujourd'hui » ou « SunShare », et « demande de l'aide » au lieu de CFP. Les images de ce guide sont prises au niveau Expert, qui montre tout.

# Le tutoriel

![Le tutoriel, onglet Jouer](images/guide/tutoriel.png "80%")

Le bouton **Tutoriel**, en haut à droite (touche **T**), apprend à se servir de SunShare sans ce guide. À la première visite, une petite invitation le signale ; rien ne se lance tout seul.

- **Découvrir l'écran** : une visite guidée de 12 étapes. La zone expliquée reste éclairée.
- **Lancer et exécuter** : les commandes, à copier, pour cmd, PowerShell et Linux.
- **Tester** : des expériences prêtes. On dit quoi regarder, puis on explique.
- **Jouer** : des missions, validées par la simulation et non par un clic.
- **Lexique** : tous les mots, avec une recherche.

Dans la page hors ligne, la visite, les commandes et le lexique marchent ; le reste demande le serveur, et l'écran le dit.

| Commande | Ce qu'elle fait | Ce que l'on doit voir |
|---|---|---|
| `make setup` | Installe tout dans le dossier du projet, une seule fois. Il faut Python 3.11 et Node 24. | Plusieurs minutes de téléchargement, puis « built in … » à la fin. |
| `make demo` | Lance la démonstration et ouvre le navigateur. | Une ligne « SunShare : http://localhost:8000 », puis l'acte 1 s'affiche. |
| `make test` | Vérifie le code et l'interface. | Une ligne « passed » sans « failed », en deux minutes environ. |
| `make replay` | Fabrique la page de secours, qui marche sans serveur ni Internet. | Un fichier demo_hors_ligne.html, à ouvrir d'un double-clic. |
| `make experiments` | Refait toutes les mesures et toutes les figures. | Plus d'une heure de calcul. Une coupure ne fait pas tout perdre : relancez, elle reprend. |
| `make report` | Refait les rapports à partir des mesures. | Des fichiers PDF datés dans le dossier rapports. |

| Expérience | Ce qu'il faut regarder |
|---|---|
| Que se passe-t-il si 20 % des messages se perdent sans être renvoyés ? | Comparez « Échangé entre voisins » et « Soleil perdu » avec le quartier de droite, où tous les messages arrivent. |
| Et si le nœud le plus important tombe à midi ? | À midi, regardez l'étiquette « héberge » à gauche, et « Serveur en panne » à droite. Puis comparez le soleil perdu. |
| Une bonne IA dans chaque maison suffit-elle ? | Les deux quartiers ont la même intelligence. À droite, les maisons ne se parlent pas : regardez « Soleil perdu ». |
| Qui garde la lumière quand le réseau tombe ? | Avancez jusqu'à 20 h et regardez les bâtiments marqués d'une croix. |
| Que gagne un tricheur ? | À partir de 10 h, trois maisons vendent du vent. À gauche, elles sont écartées. À droite, personne ne vérifie : regardez « Pertes dues à la triche ». |

| Mission | Consigne | Indice |
|---|---|---|
| Provoquer une surcharge | Faites dépasser au transformateur sa capacité de 63 kW. | Laissez les voisins échanger sans se coordonner, et attendez 22 h : que font toutes les voitures au même moment ? |
| La supprimer sans fermer le marché | Même quartier. Terminez la journée sans une minute de surcharge, avec au moins 100 kWh échangés entre voisins. | Le problème n'est pas l'échange, c'est que personne ne se prévient. Quelle organisation ajoute la coordination ? |
| Démasquer un tricheur | Trois maisons vont promettre de l'énergie qu'elles ne livreront pas. Faites-en écarter au moins une. | Injectez les tricheurs, puis laissez travailler les compteurs après 10 h. La réputation doit être active. |
| Couper le nœud le plus important | Coupez le nœud le plus chargé, et gardez le marché ouvert. | Cherchez le bouton dans « Perturber la journée en cours », en pleine journée. Puis avancez d'un ou deux quarts d'heure. |
| Battre l'agent | Dans l'acte 8, faites mieux que l'agent qui pilote la même maison. | Placez les appareils vers 15 h quand c'est possible, chargez l'après-midi, vendez pendant la pointe du soir. |

# Quatre espaces

| Espace | Pour quoi faire | Contenu |
|---|---|---|
| **Histoire** | présenter | les huit actes, puis le bilan |
| **Laboratoire** | essayer | choisir le quartier, le scénario et les perturbations ; comparer deux quartiers côte à côte |
| **Preuves** | convaincre | SunShare face à ses concurrents, sur les moyennes de la campagne |
| **Concepts** | comprendre | la chaîne des problèmes, le quartier en graphe, le passage à l'échelle, l'apprentissage fédéré, la batterie qui apprend, le lexique |

Passer de l'un à l'autre ne relance pas la simulation. Seule exception : si le Laboratoire a lancé une autre journée, revenir à l'Histoire reprend l'acte quitté, depuis son début. Chaque espace a son adresse (`#/histoire`, `#/laboratoire`, `#/preuves`, `#/concepts`), que l'on peut garder en favori.

# L'écran du quartier en un coup d'œil

![L'écran découpé en huit zones (acte 3, 19 h 15)](images/guide/plan.png "100%")

| | Zone | Rôle |
|---|---|---|
| 1 | Barre commune | les quatre espaces ; à droite, la façon de lire |
| 2 | Bandeau de l'acte | où l'on en est, l'heure, la lecture, le problème, la solution et les moments à montrer |
| 3 | Compteurs | quatre chiffres cumulés depuis 7 h |
| 4 | Plan du quartier | les bâtiments et l'énergie qui circule entre eux |
| 5 | Graphiques | trois graphiques sur la journée entière |
| 6 | Légende | le sens de chaque couleur, toujours visible |
| 7 | Journal | le dernier événement important, avec son heure |
| 8 | Panneaux | Marché et Messages, qui s'ouvrent en bas de l'écran |

**Une couleur n'a qu'un seul sens**, partout dans l'interface :

| Couleur | Sens |
|---|---|
| Jaune orangé | le soleil et la production solaire |
| Vert | l'énergie échangée entre voisins |
| Bleu | les batteries |
| Gris | le réseau national |
| Violet | la solidarité : dons, prix social, foyers modestes |
| Rouge | une alerte : surcharge, triche, panne, besoin vital non couvert |

Le **noir** sert à guider le regard : un compteur ou un graphique encadré de noir est celui qu'il faut regarder dans l'acte en cours.

# Les deux bandeaux du haut

![Les deux bandeaux, de près](images/guide/entete.png "100%")

| | Élément | Ce qu'il faut savoir |
|---|---|---|
| 1 | Espaces | Histoire, Laboratoire, Preuves, Concepts |
| 2 | Façon de lire | niveau **Simple** ou **Expert** ; thème **auto** (celui de l'ordinateur), **clair** ou **sombre** ; **Présenter** agrandit tout pour un vidéoprojecteur. Ces choix ne touchent pas à la simulation ; le niveau et le thème sont gardés pour la prochaine visite |
| 3 | Actes | les huit actes ; l'acte en cours est en noir, les actes déjà vus sont grisés |
| 4 | Bilan | le tableau final de la démonstration |
| 5 | Titre de l'acte | avec, au niveau Expert, les problèmes traités, ici P2 et P3 |
| 6 | Horloge | l'heure simulée |
| 7 | Arc du soleil | le point jaune suit le soleil ; la nuit, un rond reste sur l'horizon. **Un clic sur l'arc saute à cette heure** |
| 8 | Météo | soleil, nuage ou lune, et température |
| 9 | Tarif | la période (heures creuses, pleines ou de pointe) et le prix du kWh acheté au réseau ; il est le plus cher de 18 h à 22 h, le moins cher après 22 h |
| 10 | Lecture | ▶ lance ou met en pause ; « +15 min » avance d'un pas ; la liste règle la vitesse, de 1 minute à 1 heure simulée par seconde |
| 11 | Deux phrases | le problème et la solution ; à l'acte 1 elles s'appellent « À midi » et « Le soir », à l'acte 2 « Solution » et « Nouveau problème » |
| 12 | À regarder | ce que le public doit remarquer ; cette ligne apparaît avec « Que regarder ? » |
| 13 | Moments clés | chaque bouton joue la journée jusqu'à un instant précis, puis met en pause |
| 14 | Aide et acte suivant | « Que regarder ? » affiche l'aide, « Masquer l'aide » la retire ; « Acte suivant → » devient « Voir le bilan → » au dernier acte |

Les actes 6 et 7 ont en plus, à droite, deux boutons de **variante** : la même journée, avec ou sans la solution.

Un mot **souligné en pointillés** a une définition : survolez-le, ou atteignez-le avec la touche Tab.

## Le clavier

| Touche | Effet |
|---|---|
| Espace | lecture ou pause |
| → et ← | moment clé suivant ou précédent |
| N | acte suivant |
| S | avancer d'un quart d'heure |
| T | ouvrir le tutoriel |
| P | mode présentation : textes agrandis, éléments secondaires masqués |
| Tab | passer d'un bouton, d'un bâtiment ou d'un mot expliqué au suivant |
| Échap | fermer un panneau ou le bilan, quitter le mode présentation |

On peut revenir en arrière : la simulation rejoue la journée depuis 7 h jusqu'à l'heure demandée. C'est toujours exactement la même journée, car la météo et les habitudes sont tirées d'une graine fixe.

# Les compteurs

Quatre compteurs au plus. Ce sont des **totaux depuis 7 h**, pas des valeurs instantanées. Ceux de l'acte sont encadrés de noir ; une pastille rouge « ! » signale un compteur en alerte.

| Compteur | Ce qu'il mesure | Souhaitable | Alerte si |
|---|---|---|---|
| Soleil perdu (kWh) | énergie solaire produite mais ni consommée, ni stockée, ni vendue | 0 | au moins 1 kWh |
| Soleil utilisé ici (%) | part de la production solaire consommée dans le quartier | près de 100 | — |
| Échangé entre voisins (kWh) | énergie vendue d'un bâtiment à un autre | élevé | — |
| Surcharge (h) | durée pendant laquelle le transformateur dépasse sa capacité | 0 | dès qu'elle dépasse 0 |
| Recharges décalées (kWh) | énergie déplacée à la demande du transformateur | — | — |
| Énergie solidaire (kWh) | dons, prix social et batterie commune au profit des foyers dont l'effort est trop élevé | — | — |
| Effort des foyers modestes (% du revenu) | part de leur revenu dépensée en électricité ; au niveau Expert, ce compteur devient l'indice de Gini de l'effort | bas | — |
| Courbes privées envoyées (octet) | courbes de consommation envoyées par les maisons, sans compter les ordres du marché | 0 | plus de 0 |
| Pertes dues à la triche (DH) | argent perdu par les maisons honnêtes | 0 | plus de 1 DH |
| Besoins vitaux servis (%) | énergie fournie aux besoins vitaux, rapportée à leur besoin | 100 | sous 99,5 |

# Le plan du quartier

Le plan est vu de dessus : les bâtiments le long des rues, et à gauche le réseau national, le transformateur et la batterie commune.

## Lire un bâtiment

![Ce que l'on lit sur un bâtiment (acte 2, 13 h)](images/guide/maisons.png "100%")

| | Signe | Signification |
|---|---|---|
| 1 | Fond jaune pâle | le bâtiment produit plus qu'il ne consomme en ce moment |
| 2 | Fond gris | il achète : il consomme plus qu'il ne produit |
| — | Fond blanc | il est à l'équilibre |
| 3 | Contour violet | foyer modeste : servi en premier par la batterie commune |
| 4 | Panneau jaune | les panneaux solaires produisent ; ils sont gris quand ils ne produisent pas |
| 5 | Panneau barré | une partie du soleil est perdue : personne ne peut la prendre |
| 6 | Prise | une voiture électrique ; la prise devient noire et pleine quand la voiture charge |
| 7 | Croix | un besoin vital : centre de santé, pompe à eau, ou maison avec un équipement médical |
| 8 | Barre bleue | niveau de la batterie du bâtiment |
| 9 | Ligne verte | énergie vendue entre voisins ; plus le trait est épais, plus la puissance est forte ; les points qui glissent montrent le sens |
| 10 | Ligne grise | énergie achetée au réseau national, ou vendue au réseau |

Deux autres lignes apparaissent selon la configuration : **bleue** pour l'énergie de la batterie commune, **violette** pour l'énergie solidaire.

Un contour **noir épais** marque le bâtiment sélectionné. Un contour **rouge** signale une alerte, avec une étiquette rouge au-dessus : « triche », « écartée » ou « sans courant ».

## Le réseau, le transformateur et la batterie commune

![Les équipements communs et les étiquettes de messages (acte 3, pendant l'appel d'offres)](images/guide/noeuds.png "62%")

| | Élément | Signification |
|---|---|---|
| 1 | Réseau national | barré de rouge, avec « Réseau coupé », pendant un blackout |
| 2 | Charge du transformateur | puissance qui le traverse en ce moment, sur sa capacité (63 kW dans ce quartier) |
| 3 | Trait vertical | la capacité ; la jauge monte jusqu'à 130 % |
| 4 | Jauge | verte jusqu'à 80 % de la capacité, orange au-delà, rouge en surcharge |
| 5 | État | « normal », « chargé » ou « surcharge » ; « exporte » quand le quartier renvoie du soleil au réseau ; « hors tension » pendant un blackout |
| 6 | Étiquette CFP | le transformateur lance un appel d'offres (*Call For Proposals*) ; au niveau Simple : « demande de l'aide » |
| 7 | Batterie commune | son niveau, et ce qu'elle fait : « se charge », « fournit » ou « au repos » |
| 8 | PROPOSE | ce bâtiment propose de décaler un appareil |
| 9 | REFUSE | ce bâtiment ne peut pas, ou ne veut pas, décaler |
| 10 | Ligne bleue | énergie de la batterie commune |

Une troisième étiquette, **REQUEST**, apparaît sur les bâtiments dont l'offre a été retenue : ils demandent leur nouveau créneau au transformateur.

Dans la configuration C3, un cadre « Serveur central » s'ajoute sous le transformateur ; il devient rouge, « Serveur en panne », à l'acte 7.

## Survoler et cliquer

![Survol de la maison 4 à 13 h (acte 2)](images/guide/survol.png "88%")

**Survoler** un bâtiment met les autres en retrait et ne garde que ses échanges. Une bulle donne sa production, sa consommation, le niveau de sa batterie et le soleil qu'il perd.

**Cliquer** ouvre sa fiche à la place des graphiques. Un second clic, ou ✕, la referme.

## La fiche d'un bâtiment

![La fiche de la maison 4 à 13 h (acte 3)](images/guide/fiche.png "92%")

| | Partie | Ce qu'elle montre |
|---|---|---|
| 1 | En-tête et phrase | revenus du foyer, puissance des panneaux (kWc), taille de la batterie ; puis la décision en cours, **expliquée en une phrase** par l'agent |
| 2 | Chiffres du jour | facture depuis 7 h (**négative : la maison gagne de l'argent**), énergie vendue, énergie achetée aux voisins, réputation (1,00 : toujours fiable) |
| 3 | Sa journée | consommation (noir) et production solaire (jaune) ; le point marque l'heure actuelle |
| 4 | Batterie | niveau de la batterie au fil de la journée |
| 5 | Ses appareils | une ligne par appareil : gris, le créneau prévu ; noir, ce qui a déjà tourné ; le trait, maintenant ; à droite, l'heure de départ. Le survol d'une ligne donne la raison du choix |
| 6 | Derniers échanges | heure, partenaire, quantité, prix, et nature : voisin (vert) ou solidarité (violet : don, prix social, batterie solidaire) |
| 7 | Messages | les derniers messages envoyés ou reçus par l'agent (voir le panneau Messages) |

# Le quartier en 3D

![Le quartier en 3D, le soir du blackout](images/guide/trois_d.png "95%")

Le bouton **2D | 3D**, en haut à droite du quartier, change de vue sans relancer la journée. Le choix est gardé pour la prochaine visite.

| Ce que l'on voit | Ce que cela veut dire |
|---|---|
| Le sol d'une maison est jaune, ou gris | elle produit plus qu'elle ne consomme, ou elle achète |
| Le tour du sol est violet | foyer modeste |
| La taille d'une maison | le revenu du foyer : un étage de plus pour un foyer aisé |
| Les panneaux deviennent jaunes | ils produisent ; la maison est tournée comme eux, dans leur vraie direction, et un panneau dessiné vaut 1 kWc |
| Les panneaux sont barrés | une partie du soleil est perdue |
| Les fenêtres s'éclairent la nuit | la maison consomme ; plus c'est vif, plus elle consomme |
| Les lampadaires s'allument la nuit | le réseau national fonctionne ; pendant un blackout, ils restent éteints |
| Une colonne bleue près de la maison | le niveau de la batterie |
| Une boule bleue près de la voiture | la voiture se recharge |
| La jauge à côté du transformateur | sa charge ; le trait du haut est sa capacité |

Quatre vues sont prêtes : Ensemble, Rue, Transformateur, Santé. Dans l'histoire, certains moments choisissent la bonne vue tout seuls. On peut aussi tourner en glissant la souris et s'approcher avec la molette. Survoler une maison donne sa production et sa consommation ; un clic ouvre la même fiche qu'en 2D.

Le soleil est à sa vraie place dans le ciel de Safi, à l'heure de la simulation. **Les ombres, elles, sont seulement visuelles** : le calcul de la production ne compte pas l'ombre d'un bâtiment sur un autre.

La comparaison côte à côte reste en 2D. Sans WebGL 2, le bouton 3D est grisé et le plan reste complet. Au clavier, utilisez la vue 2D : elle donne les mêmes informations.

# Les trois graphiques

Ils sont à droite du plan. Tous couvrent la journée entière, de 7 h à 7 h, et un point noir marque l'heure actuelle. Le graphique utile pour l'acte est encadré de noir.

**La courbe du canard.** La puissance que le quartier achète au réseau. Le trait noir est la configuration simulée. Les pointillés gris sont une **référence** : la même journée dans une autre configuration, dont le nom est écrit sous le graphique. Sous zéro, le quartier vend au réseau. Le nom vient de la forme de la courbe : un ventre creux à midi, quand le soleil suffit, puis un cou qui se dresse le soir, quand tout le monde rentre. Une courbe qui s'aplatit est une réussite.

**Charge du transformateur.** La puissance qui traverse le transformateur, en surface grise. La ligne rouge en pointillés est sa capacité. En cas de surcharge, le sous-titre devient rouge et donne sa durée. En C5 et C6, des pointillés gris prolongent la courbe vers la droite : c'est la **prévision** de l'agent transformateur. Quand elle passe au-dessus de la capacité, il lance un appel d'offres.

**L'effort selon le revenu.** Pour chaque catégorie de foyers (modestes, moyens, aisés), la part du revenu du jour dépensée en électricité. Le petit trait vertical est la valeur de référence. Au niveau Expert, l'indice de Gini de cet effort s'ajoute en bas à droite, avec sa référence entre parenthèses.

# Les deux panneaux du bas

Un clic sur un onglet ouvre le panneau sur la partie basse de l'écran ; un second clic, ✕ ou Échap le referme. Quand un acte conseille un panneau, son onglet est entouré de noir et écrit en gras.

## Marché

![Le carnet d'ordres à 13 h (acte 3)](images/guide/marche.png "100%")

Chaque quart d'heure, les bâtiments déposent des ordres de vente et d'achat. Les ventes (escalier jaune) sont rangées de la moins chère à la plus chère, les achats (escalier noir) du plus offrant au moins offrant. Le marché sert les paires tant que l'acheteur paie au moins ce que demande le vendeur. Le **prix d'équilibre**, en pointillés, est le même pour tous. À droite, la liste des ordres : bâtiment, quantité, prix limite.

« Aucun ordre à ce pas » veut dire qu'il n'y a rien à échanger, ou que la configuration n'a pas de marché entre voisins.

## Messages

![L'inspecteur de messages pendant l'appel d'offres (acte 3)](images/guide/messages.png "100%")

Tous les messages échangés par les agents pendant le quart d'heure. Au niveau Simple, chacun est résumé en français : « Maison 3 s'engage à livrer Maison 2 ». Au niveau Expert, on voit le message complet. Ils suivent la norme FIPA-ACL : chaque message dit **ce que veut** son expéditeur. Les boutons du haut filtrent par type ; à droite, le nombre de messages du quart d'heure et depuis 7 h.

| Type | Sens |
|---|---|
| CFP | appel d'offres : « qui peut m'aider ? » |
| PROPOSE | une offre, avec une quantité et un prix |
| ACCEPT_PROPOSAL, REJECT_PROPOSAL | offre retenue ou écartée |
| COMMIT | engagement ferme de livrer ; c'est lui que le compteur électrique vérifie |
| REQUEST | une demande : un créneau, de l'énergie solidaire, de l'aide pendant un blackout |
| AGREE, REFUSE | réponse à une demande |
| INFORM | une information : prix du marché, état du réseau |
| FAILURE | un engagement non tenu |

# L'espace Concepts

Une idée par page : une question, une phrase, un schéma. Le niveau Expert ajoute la formule, le coût de calcul, l'adresse du code et le lien avec le cours.

## Le quartier en graphe

![Deux architectures côte à côte](images/guide/graphe.png "100%")

Chaque rond est un agent, chaque trait une conversation. Les services communs sont au centre, en noir ; les maisons sont autour. Plus un rond est gros, plus les autres dépendent de lui. Les deux listes choisissent les architectures à comparer.

**Cliquez sur un rond, puis sur « Couper ce nœud »** : il est barré, et les maisons isolées passent au rouge pâle. Le texte dit combien restent reliées. Essayez avec le serveur central, puis avec le carnet d'ordres de SunShare.

Dessous, trois mesures : la part des messages qui passe par le nœud le plus chargé ; le coût quand plusieurs nœuds se taisent, au hasard ou les plus importants d'abord ; et la vitesse à laquelle une information fait le tour, selon la forme du voisinage.

## Passage à l'échelle

![Temps de calcul et taille du quartier](images/guide/echelle.png "100%")

On agrandit le quartier de 28 à 896 bâtiments et on chronomètre **la machine la plus occupée**. Le trait plein est la mesure, les pointillés la théorie. Une phrase commente l'écart entre les deux. Le tableau compare tous les algorithmes.

## Apprentissage fédéré

![La page Apprentissage fédéré](images/guide/federe.png "100%")

Pour planifier, chaque maison prévoit sa consommation des prochaines heures. **« 0 octet »** : aucune courbe de consommation n'a été envoyée ; seuls les paramètres du modèle de prévision ont circulé. Cela ne veut pas dire « rien à deviner » : voir la page Vie privée.

La courbe montre l'erreur du modèle partagé, tour d'apprentissage après tour, face à un modèle centralisé (pointillés) qui aurait reçu toutes les données. À droite, l'erreur de chaque méthode : plus la barre est courte, meilleure est la prévision. Les barres noires sont les méthodes fédérées ; la dernière colonne dit si des courbes sont envoyées.

Plus bas, **« Peut-on se fier à la prévision ? »** montre une fourchette autour de la prévision d'un foyer : la bande grise promet de contenir la vraie valeur 9 fois sur 10. Le texte dit combien de fois elle y arrive vraiment, et à quoi elle sert : garder plus d'énergie quand la soirée est incertaine.

Enfin, **« Et sans serveur du tout ? »** compare le serveur au commérage : chaque maison fait la moyenne avec ses voisines.

## Vie privée

![La page Vie privée](images/guide/vie_privee.png "100%")

Un curieux lit tous les messages et tente de retrouver la consommation de chaque maison. **0 %** : il ne fait pas mieux qu'en regardant l'heure et la météo. **100 %** : il connaît la courbe exacte. À droite de chaque barre, le coût de la journée : c'est le prix de la défense.

Le tableau du bas concerne l'apprentissage fédéré : peut-on reconnaître le foyer derrière un modèle envoyé ? Plus on ajoute de bruit, moins on le reconnaît, et moins la prévision est bonne.

## Tricheurs malins

![La page Tricheurs malins](images/guide/triche.png "100%")

Six façons de tricher. Pour chacune, deux barres : ce qu'elle ajoute à la facture du quartier sans défense (gris), puis avec SunShare (noir). Le tableau dit qui les trouve : la **réputation**, qui agit tout de suite, ou un **détecteur**, qui relit la journée entière. Les deux ne se trompent pas de la même façon : le détecteur trouve plus de tricheurs, mais il accuse aussi quelques honnêtes.

## De vrais foyers

![La page De vrais foyers](images/guide/foyers.png "100%")

Nos foyers simulés se ressemblent. Cette page montre des milliers de vrais foyers de Londres : la journée moyenne de chaque groupe (trait plein : semaine ; pointillés : week-end), puis ce que l'apprentissage partagé y gagne. Le niveau Expert ajoute les saisons et un nuage, un point par foyer : plus deux points sont proches, plus les foyers vivent aux mêmes heures.

## Ramadan

![La page Ramadan](images/guide/ramadan.png "100%")

D'autres habitudes d'un coup : repas du soir et de l'aube, horaires réduits. Le trait plein est le Ramadan, les pointillés une journée ordinaire de mars. **Ces habitudes sont supposées**, faute de mesure publique. Le tableau compare les coûts, y compris le premier jour, quand les agents sont surpris.

En bas, **« Et si on change seulement l'heure ? »** : le Maroc est à GMT toute l'année depuis septembre 2026, alors que nos autres résultats sont à GMT+1. Cette partie mesure la différence.

## Batterie qui apprend

![La règle de batterie calculée par programmation dynamique](images/guide/politique.png "100%")

La règle que suit une batterie, calculée ou apprise par l'ordinateur. Chaque colonne est une heure de la journée, de 7 h à 6 h ; chaque ligne un niveau de batterie, vide en bas, pleine en haut. Chaque case donne l'action choisie dans cette situation : **C** charger (bleu foncé), **D** décharger pour la maison (bleu clair), **V** vendre aux voisins (vert) ; une case grise veut dire attendre. Les deux boutons du haut comparent deux méthodes : la programmation dynamique, qui calcule la meilleure règle, et le Q-Learning, qui l'apprend par essais. Le survol d'une case donne la situation complète.

Lecture : la batterie se remplit en fin d'après-midi, juste avant la pointe du soir, puis vend ou alimente la maison.

## Chaîne des problèmes

![La chaîne des problèmes](images/guide/chaine.png "100%")

Les dix problèmes, de P1 à P10. Chaque carte donne le problème, la solution, un indicateur mesuré **sans** et **avec** la solution, et, après la flèche ↳, le nouveau problème que cette solution crée. Les cartes encadrées de noir sont celles de l'acte en cours.

Ces chiffres sont des moyennes sur 30 tirages de météo et d'habitudes. Ils diffèrent donc un peu de la journée affichée à l'écran.

## Lexique

Toutes les définitions que montrent les mots soulignés en pointillés.

# L'espace Preuves

![Le verdict, critère par critère, un jour d'été](images/guide/preuves.png "100%")

La question du projet : **pourquoi une IA distribuée ?** La page y répond de haut en bas.

**1. Le verdict.** Une phrase donne la conclusion face au concurrent le plus fort, l'IA centralisée. Dans le tableau, chaque ligne est un critère, chaque colonne un concurrent : sa valeur, puis ce que fait SunShare face à lui, « gagne », « perd » ou « égalité ». **Égalité** veut dire qu'aucune différence n'est établie sur 30 journées. Deux boutons choisissent la saison, deux autres l'ordre : par importance, ou par écart mesuré. La dernière colonne, la limite théorique, est un repère : un chef qui connaîtrait l'avenir. Au niveau Expert s'ajoutent la raison de chaque critère, l'écart, son intervalle, le test et la taille de l'effet.

**2. La même journée, cinq quartiers.** La puissance au transformateur et le coût depuis 7 h, avec leur intervalle de confiance. SunShare est en trait fort ; les autres sont en gris, reconnaissables à leur motif et à leur nom au bout du trait. Cinq situations : été, hiver, nœud central en panne, blackout, un message sur cinq perdu. Le survol donne toutes les valeurs.

**3. D'où vient le gain ?** Une cascade descend de « Aujourd'hui » à « SunShare », brique par brique. Une brique sans effet établi est dessinée en pointillés, une brique nuisible en rouge, avec le mot.

**4. Et si ça tourne mal ?** Trois courbes : quand des messages se perdent, et quand le nœud le plus important tombe, selon l'heure.

**5. Ce que l'IA distribuée perd.** Un bloc toujours ouvert.

**6. Pourquoi ?** Une carte par cause, avec le chiffre qui la prouve. « Voir dans le quartier » lance la scène dans le Laboratoire, côte à côte avec le concurrent.

En bas de page, le verdict des neuf objectifs du projet.

# L'espace Laboratoire

![Les réglages du Laboratoire](images/guide/reglages.png "48%")

On y retrouve l'écran du quartier. À droite, deux onglets : **Réglages** et **Courbes**.

**Nouvelle journée.** L'organisation du quartier, le scénario (été, hiver, blackout, tricheurs…), la taille du quartier (petit : 28 bâtiments, moyen : 40, grand : 500), la comparaison côte à côte et le numéro de la météo. Changer ce numéro, la graine, change la météo et les habitudes.

**Perturber la journée en cours.** Couper le réseau national pendant 6 heures, couper le nœud le plus chargé (le serveur central, ou le carnet d'ordres ; la maison élue pour le remplacer porte alors l'étiquette « héberge »), injecter trois tricheurs à partir de 10 h, désactiver la réputation, et régler la part des habitants qui suivent les conseils de leur agent. La journée est alors rejouée depuis 7 h avec ce réglage, jusqu'à l'heure affichée.

![Deux quartiers côte à côte : C1 à gauche, C6 à droite, à la même heure](images/partage.png "100%")

**Comparer côte à côte.** Choisissez un second quartier dans la liste, puis « Lancer cette journée ». Les deux vivent la même journée, chacun avec ses compteurs ; les graphiques sont masqués pour laisser la place aux deux plans.

# Les huit actes, un par un

Chaque acte se joue de la même façon : choisir l'acte, cliquer sur les moments clés dans l'ordre, regarder ce qui est encadré de noir. La configuration change d'un acte à l'autre ; son nom est écrit sous la courbe du canard. Les pointillés des graphiques montrent la configuration de référence.

## Acte 1. Le quartier aujourd'hui (P1, P2)

**Configuration** : C1, la situation actuelle. Référence : C0, le même quartier sans panneaux.

![Acte 1 à 13 h : le surplus est perdu](images/acte1.png "100%")

**À 13 h.** Des panneaux barrés, et le compteur « Soleil perdu » en alerte. À midi, beaucoup de maisons produisent plus qu'elles ne consomment, mais la loi 82-21 limite ce qu'elles peuvent revendre au réseau. « Soleil utilisé ici » reste bas, et il n'y a aucune ligne verte : les voisins ne peuvent pas s'échanger leur énergie.

![Acte 1 à 20 h : la pointe du soir](images/acte1_soir.png "100%")

**À 20 h.** Le soleil est couché et tout le monde rentre : la courbe du canard se dresse. Dans cette journée, le transformateur dépasse même sa capacité.

**À retenir.** Deux problèmes : le soleil de midi est gâché (P1), et le soir tout le monde achète au même moment (P2).

## Acte 2. On partage (P1, P3)

**Configuration** : C4, un marché entre voisins, sans coordination. Référence : C1.

![Acte 2 à 13 h : les flux verts](images/acte2.png "100%")

**À 13 h.** Des lignes vertes partent des maisons jaunes vers les maisons grises : les voisins se vendent leur surplus. Le compteur « Soleil perdu » monte bien moins vite qu'à l'acte 1.

![Acte 2 à 22 h : l'effet rebond](images/acte2_rebond.png "100%")

**À 22 h.** Le tarif passe en heures creuses. Toutes les maisons lisent le même prix et prennent la même bonne décision au même moment : voitures et batteries se branchent ensemble. Le transformateur passe au rouge, le compteur « Surcharge » s'allume et la courbe franchit la ligne rouge de capacité.

**À retenir.** Notre solution a créé un problème : l'effet rebond (P3). C'est pour cela que la seconde phrase de l'acte s'appelle « Nouveau problème ».

## Acte 3. On se coordonne (P2, P3)

**Configuration** : C5, le marché et un transformateur qui négocie. Référence : C1.

**À 13 h.** Les maisons placent leurs appareils flexibles (chauffe-eau, lave-linge, voiture) au soleil.

![Acte 3 : l'appel à flexibilité](images/acte3.png "100%")

**L'appel à flexibilité.** Ce moment saute à l'instant où la prévision du transformateur (pointillés du graphique « Charge du transformateur ») dépasse la capacité. Le transformateur lance un appel d'offres : étiquette **CFP**. Les maisons répondent **PROPOSE** (je peux décaler, à tel prix) ou **REFUSE** ; celles qui sont retenues envoient **REQUEST** pour obtenir leur nouveau créneau, que le transformateur confirme par **AGREE**. Le journal, en bas à droite, résume la demande. Ouvrez le panneau **Messages**, mis en évidence, pour lire la conversation.

![Acte 3 à 22 h : plus de surcharge](images/acte3_nuit.png "100%")

**À 22 h.** La jauge reste verte et le compteur « Surcharge » reste à zéro. Le compteur « Recharges décalées » dit combien d'énergie a été déplacée.

**À retenir.** C'est un *Contract Net*, une forme de la négociation un-à-plusieurs du cours : un appel d'offres, des propositions, une attribution. Il complète les plans coordonnés du matin. La pointe s'étale sans qu'aucun chef ne l'impose.

## Acte 4. Personne n'est laissé de côté (P4)

**Configuration** : C6. Référence : C5. **Attention : cet acte utilise un autre quartier**, plus inégal, où 40 % des foyers sont modestes et sans équipement.

![Acte 4 à 13 h : les dons](images/acte4_dons.png "100%")

**À 13 h.** Des lignes violettes apparaissent : dons et énergie à prix social vers les foyers qui dépensent une trop grande part de leur revenu en électricité. Les foyers modestes sont entourés de violet. Le compteur « Énergie solidaire » monte.

**À 20 h.** La batterie commune rend le soleil de midi, d'abord aux foyers modestes.

![Acte 4 en fin de journée : l'équité](images/acte4.png "100%")

**Fin de journée.** Dans « L'effort selon le revenu », comparez chaque barre à son trait de référence : la part du revenu dépensée par les foyers modestes baisse nettement. Au niveau Expert, l'indice de Gini se compare à sa référence, entre parenthèses.

**À retenir.** Le marché profite d'abord à ceux qui ont des panneaux (P4). Dons, prix social et batterie commune corrigent une partie de l'écart. Dans le quartier des autres actes, l'effort des foyers modestes baisse aussi, mais la baisse de l'indice de Gini n'est pas établie : un résultat mitigé, publié dans le bilan final.

## Acte 5. Sans espionner personne (P5)

**Configuration** : C6. Référence : C1.

![Acte 5 : la page Apprentissage fédéré](images/acte5.png "100%")

Cliquez sur **13 h**, regardez le compteur « Courbes privées envoyées », qui reste à 0 octet, puis suivez le lien **Comprendre l'apprentissage fédéré**. Revenir à l'Histoire retrouve la journée où vous l'aviez laissée.

**À retenir.** Une courbe de consommation révèle quand on dort et quand on s'absente. Avec l'apprentissage fédéré, chaque maison apprend chez elle, et le quartier prévoit presque aussi bien qu'en rassemblant toutes les données (P5).

## Acte 6. Les tricheurs (P6)

**Configuration** : C6, avec trois tricheurs à partir de 10 h. Référence : C1.

**À 9 h 45.** Tout va bien.

![Acte 6 à 10 h 15 : la triche](images/acte6.png "100%")

**À 10 h 15.** Trois maisons trichent : elles annoncent un faux surplus, s'engagent à le livrer (COMMIT) et ne le livrent pas. Le compteur électrique de chaque maison compare promis et livré. Les tricheurs sont entourés de rouge, avec l'étiquette « triche », et le premier est déjà « écarté » ; le journal annonce cette exclusion. Le compteur « Pertes dues à la triche » reste presque à zéro : ils sont pris avant d'avoir fait des dégâts.

![Acte 6 à 11 h : les tricheurs sont écartés](images/acte6_exclus.png "100%")

**À 11 h.** La réputation des trois tricheurs est tombée sous le seuil : étiquette « écartée ». Le marché refuse désormais leurs ordres.

![Variante « Sans réputation », 11 h](images/guide/acte6_sans.png "100%")

**Variante « Sans réputation ».** La même journée, sans vérification : personne n'est repéré ni écarté, et le compteur « Pertes dues à la triche » grimpe jusqu'à passer en alerte. Comparez les deux variantes à la même heure.

**À retenir.** Un marché ouvert attire des tricheurs (P6). Le compteur électrique compare promis et livré ; la réputation fait le reste.

## Acte 7. Le blackout (P8, P9)

**Configuration** : C6. Le réseau national tombe à 19 h, pendant 6 heures. Référence : C1.

**À 18 h 45.** Avant la panne.

![Acte 7 à 23 h : le quartier tient](images/acte7.png "100%")

**À 19 h 30, puis 23 h.** Le réseau national est barré de rouge et le transformateur est « hors tension ». Le quartier fonctionne seul, en îlot : les bâtiments s'échangent ce qui reste dans les batteries, **d'abord pour les besoins vitaux** (bâtiments marqués d'une croix). Les bâtiments assombris ne reçoivent plus tout ce qu'ils demandent pour leur confort. Le compteur « Besoins vitaux servis » ne passe pas au rouge.

**À 1 h 15.** Le courant revient.

![Variante « Centralisé, serveur en panne », 23 h](images/acte7_central.png "100%")

**Variante « Centralisé, serveur en panne ».** La configuration passe en C3. Le serveur central tombe en même temps que le réseau : plus personne ne coordonne. Le centre de santé, la pompe et les maisons à besoin médical affichent « sans courant », et le compteur passe au rouge.

**À retenir.** Un système centralisé dépend d'un seul point fragile (P8). En pair à pair, chaque maison continue de négocier avec ses voisins ; cela demande en revanche beaucoup de messages (P9, visibles dans le panneau Messages).

## Acte 8. À vous (P10)

L'acte 8 est un jeu, **« Défiez l'IA »** : vous gérez une maison pendant une journée, l'agent gère la même avec la même météo, et on compare les coûts.

**Avant de commencer**, deux choix. *Vous pilotez* : une maison, ou, en **chef du quartier**, toutes les maisons à la fois avec un seul ordre. *Contre* : des règles simples, une IA isolée qui ne parle à personne, ou SunShare. Votre meilleur score dans chaque duel est gardé dans ce navigateur.

Il faut le serveur : l'acte 8 n'existe pas dans la page hors ligne.

![Étape 1 : placer ses appareils](images/guide/jeu_plan.png "48%")

**Étape 1, placer ses appareils.** Le chef du quartier a un curseur par famille d'appareils, et un second pour étaler les départs : si toutes les voitures partent ensemble, le transformateur surcharge, et cela coûte cher. (1) La prévision du jour : consommation de base et soleil attendu. (2) Le tarif du réseau. (3) Un curseur par appareil : lave-linge, recharge de la voiture, chauffe-eau du soir et du matin ; au départ, chaque curseur est à l'heure habituelle du foyer. (4) « Commencer la journée ».

![Étape 2 : piloter la batterie, trois heures par trois heures](images/guide/jeu_tour.png "88%")

**Étape 2, piloter la batterie.** La journée est coupée en huit tours de trois heures (2). À chaque tour, choisissez une action (3) : **Charger** (stocker le soleil), **Décharger** (alimenter la maison), **Vendre** (vider la batterie vers les voisins) ou **Attendre** (garder la réserve). La journée avance alors de trois heures. Suivez le niveau de la batterie et la facture (4). Après chaque tour, la phrase (5) dit ce que l'adversaire aurait fait à votre place, avec votre batterie, et pourquoi ; puis où en sont les deux coûts. Le marché entre voisins reste automatique.

![Le résultat](images/acte8.png "100%")

**Le résultat.** Pour vous et pour l'agent : la facture, l'usure de la batterie, l'écart de la batterie avec le départ (une batterie rendue plus pleine fait baisser le coût, plus vide le fait monter), l'énergie vendue et achetée, le CO₂ et le confort (les appareils ont-ils tourné à temps ?). La dernière ligne, **coût de la journée**, désigne le gagnant. Sous le tableau, les choix de l'agent ; « Rejouer » recommence.

**Pour gagner.** Garder ses habitudes fait perdre. Une stratégie gagnante, vérifiée par un test automatique : placer les appareils vers 15 h quand c'est possible, puis jouer *attendre, charger, charger, attendre, vendre, décharger, vendre, attendre*. L'agent décide sans connaître les prix à venir ; un joueur qui a déjà vu la journée a cet avantage.

**À retenir.** Un conseil n'est utile que s'il est suivi (P10). L'agent applique ses décisions sans oubli ni retard.

# Le bilan

![Le bilan de la démonstration](images/guide/bilan.png "70%")

Le bouton **Bilan** résume l'espace Preuves, un jour d'été : aujourd'hui, l'IA centralisée et SunShare (colonne grisée). Ce sont des moyennes sur 30 météos : elles diffèrent donc de la journée que l'on vient de voir.

# En cas de problème

| Ce que l'on voit | Que faire |
|---|---|
| « Le quartier se réveille… » ne disparaît pas | Attendez quelques secondes ; sinon, vérifiez que make demo tourne encore dans le terminal. |
| « Le serveur ne répond pas » ou « Serveur déconnecté » | Relancez make demo, puis rechargez la page (touche F5). |
| PowerShell répond que « make » n'est pas reconnu | Écrivez .\make demo : PowerShell veut le chemin. |
| « Cette action demande le serveur » | Vous êtes dans la page hors ligne : elle ne contient que les actes 1 à 7. |
| « Modèles non entraînés » | Lancez make train une fois. |
| « Mesure des dix problèmes en cours » | normal à la première ouverture de la chaîne : quelques secondes |
| Un chiffre diffère du rapport | normal : l'écran montre une journée, le rapport des moyennes sur 30 tirages |
