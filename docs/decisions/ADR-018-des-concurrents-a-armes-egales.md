# ADR-018 — Des concurrents à armes égales

**Statut** : acceptée, décembre 2026

## Contexte

SunShare (C6) était comparé à un optimiseur central (C3) qui lit la consommation et le soleil réels de la journée à venir. Il manquait aussi la même IA sans aucun échange : impossible alors de dire si le gain vient de l'IA ou de la distribution.

## Décision

| Nom | Code | Ce qu'il a le droit de savoir |
|---|---|---|
| IA isolée | C2I | les capteurs de la maison, son propre passé, le bulletin météo |
| IA centralisée | C3R | toutes les courbes passées et la télémesure de chaque maison, le bulletin météo |
| SunShare | C6 | comme C2I, plus les messages des voisins et le modèle fédéré |
| Limite théorique | C3 | tout, avenir compris : ce n'est pas un concurrent |

- **C2I** : même table de batterie que C6, prévision apprise sur ses seules journées, appareils planifiés sans annonce. Ni marché, ni batterie commune, ni message.
- **C3R** : même programme linéaire que C3, mais sur des prévisions. Il refait un plan complet chaque heure (`aggregator.replan_every_h`). À chaque quart d'heure, il remplace la prévision du pas en cours par la mesure et recalcule les batteries. Le plan va jusqu'à la fin de la journée (7 h), comme celui de C3 : toutes les échéances des appareils tombent avant.
- **Modèle du centre** : LightGBM, choisi sur la période de validation et non sur celle de test.
- **Bulletin météo** : le même pour tous, publié le matin. C'est la seule information sur l'avenir.
- **Pannes symétriques** : on coupe le nœud le plus chargé, l'agrégateur (`aggregator.fail_hour`) ou le carnet d'ordres (`market.fail_hour`).

## Conséquences

`tests/test_competitors.py` change la météo et la consommation futures : aucune décision déjà prise par C2I, C3R ou C6 ne bouge, alors que celles de C3 changent. Avec une prévision parfaite, C3R retrouve le coût de C3 à 2 % près.

**Face à l'IA centralisée réaliste, SunShare fait jeu égal en été et perd en hiver** sur le coût (`experiments/results/campaign/summary.csv`, expérience `concurrents`). Ce résultat défavorable est publié. SunShare reprend l'avantage quand le nœud le plus chargé tombe en panne, mais sa propre panne reste coûteuse tant que A10 n'est pas faite. Son intérêt se défend donc sur la vie privée, les pannes et l'équité.

## Limites

- C2I n'a pas la batterie commune : une partie de son retard vient de l'équipement, pas du manque d'échanges. La mesure brique par brique (A9) les séparera.
- L'erreur du bulletin météo est constante sur la journée. Un système réel, central ou non, pourrait l'apprendre dès le matin ; aucun ne le fait ici.
- Les consignes du serveur central ne passent pas par le réseau imparfait : C3 et C3R ne souffrent pas des messages perdus. À corriger avant de comparer les architectures sur ce point.
- Le meilleur modèle foyer par foyer n'est pas forcément le meilleur pour le total du quartier : l'expérience `reglages_centralise` compare plusieurs prévisions et un plan refait chaque quart d'heure.

## Alternative écartée

Garder C3 comme seul adversaire : aucun système réel ne connaît l'avenir. Donner à l'IA centralisée un seul plan par jour, sans correction : l'adversaire serait artificiellement faible.
