# Glossaire

| Terme | Définition simple |
|---|---|
| **Apprentissage fédéré** | Chaque maison entraîne le modèle chez elle ; seuls les réglages du modèle circulent, jamais les données. |
| **Appel à flexibilité** | Le transformateur demande qui peut décaler un appareil, et à quel prix. |
| **Centralité** | À quel point les autres nœuds d'un graphe passent par celui-ci. |
| **Agent** | Programme qui perçoit, décide et agit seul pour atteindre son but. |
| **Agrégateur** | Serveur central qui décide pour tout le quartier. |
| **Autoconsommation** | Part du soleil utilisée sur place, au lieu d'être vendue au réseau ou perdue. |
| **BDI** | Modèle d'agent : croyances (beliefs), désirs (desires), intentions. |
| **CFP** | *Call for proposals* : appel d'offres, premier message du Contract Net. |
| **COMMIT** | Message par lequel un vendeur s'engage à livrer. Ne pas le tenir casse la confiance. |
| **Courbe du canard** | Forme de la demande nette : creux à midi (soleil), bosse le soir. |
| **Batterie commune** | Grande batterie partagée : elle se remplit à midi et sert le soir, d'abord les foyers modestes. |
| **Accusé de réception** | Petit message qui dit « bien reçu ». Sans lui, l'émetteur renvoie son message. |
| **Agrégation sécurisée** | Chacun cache son nombre avec des masques qui s'annulent dans la somme : on connaît le total, jamais le détail. |
| **Apprentissage par commérage** | Chaque maison fait la moyenne de son modèle avec celui de ses voisines, sans serveur. |
| **Confidentialité différentielle** | Garantie obtenue en bornant puis en bruitant ce que l'on envoie. Epsilon la mesure : plus il est petit, mieux on est protégé. |
| **Consensus** | Accord trouvé de voisin en voisin, sans aucun point commun. |
| **Courbe ROC** | Part des coupables trouvés selon la part d'innocents que l'on accepte d'accuser. Son aire vaut 1 si le tri est parfait, 0,5 s'il est fait au hasard. |
| **Détecteur d'anomalies** | Programme qui apprend à quoi ressemble une journée normale, puis signale ce qui s'en éloigne. Ici, une forêt d'isolement (*Isolation Forest*). |
| **Effet rebond** | Quand tout le monde réagit au même signal de prix, un nouveau pic apparaît. |
| **Élection (Bully)** | Quand un service commun tombe, la maison de plus haut rang qui répond prend la suite, si plus de la moitié votent pour elle. |
| **Enchère double** | Vendeurs et acheteurs déposent leurs prix ; un prix d'équilibre unique est calculé. |
| **FedAvg** | Moyenne des modèles appris dans chaque maison, pondérée par la quantité de données. |
| **FIPA-ACL** | Langage standard de messages entre agents : performatif, expéditeur, contenu... |
| **Fourchette (prévision conforme)** | Deux bornes autour d'une prévision, réglées sur les erreurs passées pour contenir la vraie valeur 9 fois sur 10. |
| **Gini** | Indice d'inégalité : 0 = égalité parfaite, 1 = inégalité maximale. |
| **Îlotage** | Le quartier se détache du réseau en panne et s'alimente seul. |
| **kW / kWh** | kW = puissance (le débit) ; kWh = énergie (la quantité). 1 kW pendant 1 h = 1 kWh. |
| **MDP** | Processus de décision markovien : états, actions, transitions, récompenses, facteur gamma. |
| **Parameter Server** | Serveur qui garde les paramètres d'un modèle ; les travailleurs les lisent et les améliorent. |
| **Pair à pair** | Les maisons échangent directement, sans serveur central. |
| **Performatif** | Intention d'un message : demander, proposer, accepter, refuser, s'engager. |
| **Précision et rappel** | Précision : part des accusés qui sont coupables. Rappel : part des coupables qui sont trouvés. |
| **Prix social** | Prix réduit, réservé aux foyers qui dépensent une trop grande part de leur revenu en électricité. |
| **Prosommateur** | Foyer qui produit et consomme de l'électricité. |
| **Q-Learning** | Apprentissage par essais et erreurs de la valeur de chaque action dans chaque état. |
| **Taux de couverture** | Part des cas où la vraie valeur est vraiment dans la fourchette. |
| **Valeur de Shapley** | Part juste de chaque membre d'une équipe : ce qu'il ajoute en moyenne, quel que soit l'ordre d'arrivée. |
| **Silhouette** | Note entre -1 et 1 : près de 1, les groupes sont nets ; près de 0, ils se mélangent. |
| **SOC** | *State of charge* : niveau de la batterie, de 0 à 100 %. |
| **Taux d'effort** | Part du revenu d'un foyer dépensée en électricité. |
| **Value / Policy Iteration** | Deux algorithmes de programmation dynamique qui calculent la politique optimale. |
