# Guide de soutenance

Ce guide dit quoi montrer et dans quel ordre. Le sens de chaque élément de l'écran est expliqué dans le [guide de l'interface](guide_interface.md).

Durée conseillée : 15 minutes de démo, 5 à 10 minutes de questions. Le fil conducteur tient en une phrase :

> « Un système qui résout des problèmes en crée d'autres. Nous allons vous montrer lesquels, et comment nous les avons traités. »

## Avant de commencer

1. Branchez l'ordinateur et fermez les autres applications.
2. Lancez `make demo`. Le navigateur s'ouvre sur l'acte 1.
3. Passez en plein écran (F11).
4. Gardez `demo_hors_ligne.html` ouvert dans un autre onglet : c'est le plan B. Il rejoue les actes 1 à 7 et le bilan ; seul l'acte 8 a besoin du serveur.

| Touche | Effet |
|---|---|
| Espace | lecture ou pause |
| → et ← | moment clé suivant ou précédent |
| N | acte suivant |
| S | avancer d'un quart d'heure |
| T | tutoriel : visite guidée, expériences, missions |
| P | mode présentation : textes agrandis pour le vidéoprojecteur |
| Échap | fermer un panneau, quitter le mode présentation |

## Le déroulé

### Acte 1. Le quartier aujourd'hui (2 min)
**Faire** : 13 h, puis 20 h.
**Dire** : « Voici 28 bâtiments à Safi. À midi, les panneaux barrés perdent leur énergie : la loi 82-21 limite la vente à 20 %. Le soir, tout le monde achète en même temps. C'est la courbe du canard. »
**Montrer** : le compteur « Soleil perdu », puis la bosse du soir.

### Acte 2. On partage (2 min)
**Faire** : 13 h, puis 22 h.
**Dire** : « Les voisins s'achètent leur surplus. La perte est divisée par deux. Mais à 22 h, au tarif réduit, toutes les voitures se branchent : le transformateur passe au rouge. Notre solution vient de créer un problème. »
**Montrer** : les flux verts, puis la jauge rouge.

### Acte 3. On se coordonne (2 min)
**Faire** : « L'appel à flexibilité », puis 22 h. Ouvrir le panneau Messages.
**Dire** : « Le transformateur est un agent. Il voit venir la surcharge et lance un appel d'offres : c'est un Contract Net, la négociation un-à-plusieurs du cours. Les maisons proposent ou refusent. La jauge reste verte. Le reste de la nuit, il étale les recharges entre les heures de même prix : la pointe ne se déplace plus à 22 h. »
**Montrer** : les bulles CFP, PROPOSE, REFUSE.
**Ne pas dire** : « c'est l'appel d'offres qui supprime la surcharge ». Avec 63 kW, les plans coordonnés suffisent ; l'appel d'offres ajoute une marge et devient nécessaire avec un transformateur plus petit.

### Acte 4. Personne n'est laissé de côté (2 min)
**Faire** : 13 h, puis fin de journée.
**Dire** : « Le marché profite surtout à ceux qui ont des panneaux. Nous ajoutons des dons, un prix social et une batterie commune. La part du revenu dépensée par les foyers modestes est divisée par deux. »
**Préciser** : « Cet acte utilise un quartier plus inégal que les autres. Dans le quartier des autres actes, l'effort des modestes baisse aussi, mais l'indice de Gini ne baisse pas de façon établie. Le rapport l'explique. »

### Acte 5. Sans espionner personne (1 min)
**Faire** : 13 h, puis le lien « Comprendre l'apprentissage fédéré ». Revenir par « Histoire », en haut.
**Dire** : « Chaque maison apprend chez elle et n'envoie que les paramètres de son modèle. Nous prévoyons presque aussi bien qu'avec toutes les données, et aucune courbe n'est envoyée. »
**Préciser si on le demande** : les ordres du marché d'un foyer sans panneaux ni batterie révèlent sa consommation. « 0 octet » ne les compte pas.

### Acte 6. Les tricheurs (1 min)
**Faire** : 10 h 15, puis 11 h. Essayer « Sans réputation ».
**Dire** : « Trois maisons promettent sans livrer. Le compteur compare promis et livré, la réputation chute, elles sont écartées. »

### Acte 7. Le blackout (2 min)
**Faire** : 19 h 30, 23 h, puis la variante « Centralisé, serveur en panne » à 23 h.
**Dire** : « Le réseau tombe à 19 h. Le centre de santé et la pompe restent alimentés, sans aucun serveur. Voici la même panne avec un système centralisé dont le serveur est tombé : les charges vitales s'éteignent. »

### Acte 8. À vous (2 min)
**Faire** : proposer à l'enseignant de jouer.
**Dire** : « Huit décisions pour une journée. L'agent joue la même maison, avec la même météo. »
**Astuce** : garder les heures habituelles fait perdre. Pour battre l'agent (recette vérifiée par un test, l'écart est faible) : placer les appareils vers 15 h quand c'est permis, puis choisir dans l'ordre *attendre, charger, charger, attendre, vendre, décharger, vendre, attendre*.
**Expliquer** : l'agent décide sans connaître les prix à venir ; un joueur qui a déjà vu la journée a un avantage. Après chaque tour, l'écran dit ce que l'agent aurait fait, et pourquoi.
**Pour aller plus loin** : choisir « Chef du quartier ». Un seul ordre pour toutes les maisons : on comprend vite pourquoi décider seul est difficile.

### Bilan (1 min)
**Faire** : bouton « Bilan », puis l'espace « Preuves », puis « Concepts », page « Chaîne des problèmes ».
**Dire** : « Dix problèmes, dix mesures. Huit fois la solution fonctionne dans tous nos tests, deux fois seulement en partie. Nous vous disons lesquelles. »

## Les questions probables

**Pourquoi un système multi-agents ? Un serveur central ferait mieux.**
En hiver, oui : une IA centralisée réaliste (C3R) coûte moins cher. En été, l'écart n'est pas établi. Mais elle exige toutes les données privées, et le quartier paie bien plus cher quand son serveur tombe. SunShare garde aussi une pointe sur 24 h plus basse et un effort plus faible pour les foyers modestes.

**Où est l'intelligence ?**
Dans quatre endroits : la planification des maisons, l'anticipation du transformateur, la prévision fédérée et la politique de batterie apprise.

**Quelle différence entre votre programmation dynamique et votre Q-Learning ?**
La première connaît les probabilités et calcule la meilleure politique. Le second ne les connaît pas et apprend en essayant. Ils obtiennent presque le même gain.

**Le Contract Net et le modèle BDI sont-ils dans le cours ?**
Pas sous ces noms dans les supports. Le cours donne les idées : négociation un-à-plusieurs, agent cognitif avec représentations et buts. Nous avons choisi leurs formes classiques.

**La politique de batterie est-elle apprise sans partager de données ?**
Pas celle de C6 : sa table est apprise avant la simulation, sur les journées de toutes les maisons à batterie réunies. Une version fédérée existe, un peu moins bonne.

**Le Q-Learning bat-il toujours les règles simples ?**
Non. Il gagne en été à chaque tirage. En hiver, une règle simple fait un peu mieux. Nous savons pourquoi : le lissage de la nuit, ajouté ensuite, profite davantage à la règle simple.

**Vos agents utilisent-ils vraiment SPADE ?**
Oui : `make spade` envoie les messages par un serveur XMPP. Les échanges sont exactement les mêmes qu'avec le bus local. Les grandes campagnes utilisent le bus local, beaucoup plus rapide.

**D'où viennent vos données ?**
Le soleil et le tarif de base sont marocains ; la variation du tarif selon l'heure est une hypothèse. Les courbes de consommation viennent d'un foyer français, car aucun jeu public marocain n'a été trouvé. Pour ne pas flatter l'apprentissage fédéré, nous l'avons aussi testé sur de vrais foyers de Londres, bien plus différents : il aide encore, un peu moins. Tout est listé dans `docs/sources.md`.

**Est-ce légal au Maroc ?**
Pas encore pour la vente entre voisins. Nous supposons un cadre d'autoconsommation collective et nous le signalons.

**Votre carnet d'ordres n'est-il pas un point unique de défaillance ?**
Plus maintenant. Si son hôte tombe, les maisons négocient entre voisines, puis élisent un remplaçant : algorithme de Bully, puis vote à la majorité pour ne jamais avoir deux carnets. Le marché reprend au quart d'heure suivant, et la journée coûte presque le même prix. Il faut pouvoir joindre plus de la moitié des maisons.

**Qu'est-ce qui fait vraiment gagner SunShare ?**
Nous avons simulé les 32 combinaisons de cinq briques et calculé la part de chacune (valeur de Shapley). La première est la coordination des appareils avec le transformateur, la deuxième les échanges entre voisins. La batterie qui apprend compte peu, et la prévision fédérée ne change pas le coût : elle sert à la vie privée. Tout est dans l'espace Preuves.

**Peut-on tricher sans se faire prendre ?**
Pas avec profit : on paie seulement ce qui est livré, et chaque manque coûte une pénalité. Mais deux complices qui se relaient échappent à notre réputation. Un détecteur d'anomalies, qui relit la journée entière, les retrouve ; il accuse aussi quelques honnêtes, donc il alerte et n'exclut pas. Tout est dans Concepts, page « Tricheurs malins ».

**Vos prévisions sont-elles fiables ?**
Pour un seul foyer, non, et nous le disons : chaque prévision a une fourchette. Elle promet de contenir la vraie valeur 9 fois sur 10 et y arrive presque. La maison s'en sert : plus la soirée est incertaine, plus elle garde d'énergie.

**Et pendant le Ramadan ?**
Nous avons supposé d'autres habitudes, faute de mesures publiques. Les agents s'adaptent sans réapprendre, car ils lisent les derniers jours.

**Le Maroc est à GMT depuis septembre 2026. Et votre simulateur ?**
Il est resté à GMT+1, l'heure en vigueur quand nous l'avons conçu. Nous avons mesuré l'effet : le coût change peu, et aucun verdict ne change. C'est dans Concepts, page « Ramadan ».

**Que se passe-t-il si des messages se perdent ?**
Presque rien. Chaque message demande un accusé de réception ; sans réponse, il est renvoyé, trois fois au plus. Si tout échoue, chaque phase a un délai maximal et un repli sûr : acheter au réseau.

**« 0 octet envoyé » : votre vie privée est donc parfaite ?**
Non, et nous l'avons mesuré. Un curieux qui lit nos ordres devine une bonne partie de la consommation, mais moins qu'avec un serveur central. Regrouper les ordres par rue protège bien, sauf les foyers qui demandent de l'aide. Tout est dans Concepts, page « Vie privée ».

**Le Parameter Server n'est-il pas un nœud central ?**
Si. Nous avons donc essayé sans lui : chaque maison fait la moyenne avec ses voisines. La précision est la même, et aucune panne ne l'arrête.

**Est-ce que cela passe à l'échelle ?**
Une journée avec 500 bâtiments se simule en 20 secondes environ. Au-delà, il faudrait un marché par quartier.

**Qu'est-ce qui marche le moins bien ?**
Trois choses : une IA centralisée est moins chère que nous en hiver, la batterie apprise perd en hiver contre une règle simple, et l'indice d'équité baisse à peine dans le quartier de la démo. Le rapport « Problèmes et solutions » les détaille.

## Si quelque chose ne marche pas

| Problème | Que faire |
|---|---|
| Le navigateur ne s'ouvre pas | aller à l'adresse affichée dans le terminal (`http://localhost:8000`) |
| La page reste vide | relancer `make demo` ; sinon ouvrir `demo_hors_ligne.html` |
| Le port est occupé | rien : le suivant est choisi automatiquement |
| Plus de connexion Internet | aucun effet, la démo est locale |
