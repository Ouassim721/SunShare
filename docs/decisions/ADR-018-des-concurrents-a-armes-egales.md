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
- **C3R** : même programme linéaire que C3, mais sur des prévisions. À chaque quart d'heure (`aggregator.replan_every_h`), il refait un plan complet, remplace la prévision du pas en cours par la mesure et recalcule les batteries. Le plan va jusqu'à la fin de la journée (7 h), comme celui de C3 : toutes les échéances des appareils tombent avant.
- **Réglage du centre** : le meilleur de six (trois prévisions, plan par heure ou par quart d'heure), choisi sur des graines que les comparaisons n'utilisent jamais (expérience `reglages_centralise`). Le cahier proposait un plan par heure et le meilleur modèle appris ; la prévision naïve et un plan par quart d'heure donnent un adversaire plus fort. LightGBM prévoit mieux chaque foyer, mais pas le total du quartier, le seul qui compte pour le centre.
- **Messages perdus** : la télémesure, les créneaux et les consignes de C3R passent par le même réseau imparfait que les ordres de C6. Sans télémesure, le centre garde sa prévision ; sans consigne, la maison applique une règle simple et ne participe pas au partage de ce pas. Suivre le dernier plan reçu a été essayé : c'était plus cher.
- **Bulletin météo** : le même pour tous, publié le matin. C'est la seule information sur l'avenir.
- **Pannes symétriques** : on coupe le nœud le plus chargé, l'agrégateur (`aggregator.fail_hour`) ou le carnet d'ordres (`market.fail_hour`).

## Conséquences

`tests/test_competitors.py` change la météo et la consommation futures : aucune décision déjà prise par C2I, C3R ou C6 ne bouge, alors que celles de C3 changent. Avec une prévision parfaite, C3R retrouve le coût de C3 à 2 % près.

Les mesures sont dans `experiments/results/campaign/summary.csv` et les verdicts, sur 30 tirages et selon la règle de l'[ADR-019](ADR-019-quand-un-ecart-est-il-etabli.md), dans `comparaisons.json`, y compris celles qui sont défavorables à SunShare :

- **Coût, tout va bien** (`concurrents`) : l'IA centralisée gagne en hiver. En été, l'écart n'est pas établi : égalité.
- **Nœud le plus chargé en panne** (`concurrents`) : SunShare coûte moins cher. Depuis l'[ADR-023](ADR-023-elire-un-remplacant.md), ses maisons élisent un nouvel hôte ; la même panne sans relève est publiée à côté.
- **Messages perdus** (`concurrents_messages`) : en été, SunShare gagne. En hiver, il perd avec 5 % de pertes et fait jeu égal avec 20 %.
- **D'où vient le gain sur l'IA isolée ?** `C6 sans batterie commune` a le même équipement que C2I : l'essentiel de l'écart vient des échanges, le reste de la batterie commune.
- **Bulletin météo dont l'erreur change au fil des heures** (`concurrents_bulletin`, `forecasting.pv_error_hours`) : SunShare garde son avance sur l'IA isolée. Face à l'IA centralisée : égalité en été, défaite en hiver.
- **Pointe sur 24 h** : depuis le lissage de la nuit ([ADR-022](ADR-022-lisser-la-nuit-au-meme-prix.md)), SunShare fait nettement mieux dans les deux saisons.

Contre une IA centralisée bien réglée, SunShare ne se défend donc pas sur le coût d'une journée normale, mais sur la vie privée, les pannes, la pointe sur 24 h et l'effort des foyers modestes.

## Limites

- C3, la limite théorique, ignore toujours les messages perdus : c'est une borne, pas un concurrent.
- Pendant un blackout, la répartition décidée par le serveur central ne subit pas les pertes de messages, alors que l'entraide en pair à pair les subit. Aucune expérience ne combine les deux.
- Le serveur central connaît le niveau des batteries et les appareils en marche même quand une télémesure se perd : son état réel serait en retard d'un quart d'heure. C'est un léger avantage pour l'adversaire.

## Alternative écartée

Garder C3 comme seul adversaire : aucun système réel ne connaît l'avenir. Donner à l'IA centralisée un seul plan par jour, sans correction : l'adversaire serait artificiellement faible.
