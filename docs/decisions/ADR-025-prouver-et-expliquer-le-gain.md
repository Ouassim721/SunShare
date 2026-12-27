# ADR-025 — Prouver le gain, puis dire d'où il vient

**Statut** : acceptée, décembre 2026.

## Contexte

« SunShare gagne » ne suffit pas. Il faut dire face à qui, sur quels critères, grâce à quelle brique, et où il perd. Et ces phrases ne doivent pas être écrites d'avance.

## Décision

- **Un seul fichier de preuves**, `experiments/results/evidence/evidence.json`, calculé par `experiments/evidence.py` : verdicts, courbes, intervalles et phrases. L'interface l'affiche sans rien en déduire.
- **L'ordre des critères est écrit et justifié** dans `configs/evidence.yaml`, du plus vital au plus technique.
- **Les phrases suivent les verdicts.** « Égalité » se dit « aucune différence établie », jamais « autant ».
- **Le bloc « Ce que l'IA distribuée perd » est toujours visible.** Une cause n'est affichée que si son gain est établi.
- **Valeur de Shapley pour les briques** (`experiments/ablation.py`). Les 32 équipes de cinq briques sont simulées. La part d'une brique est ce qu'elle ajoute en moyenne, sur tous les ordres d'arrivée.

## Pourquoi pas une simple ablation ?

Retirer une brique à la fois trompe quand deux briques se remplacent : chacune paraît inutile, alors que retirer les deux coûte cher. Les deux mesures sont publiées côte à côte au niveau Expert.

## Conséquences

- `tests/test_evidence.py` injecte des résultats défavorables et vérifie que la page dit « SunShare coûte plus cher ». Il vérifie aussi la valeur de Shapley sur des jeux dont la réponse est connue, et que les parts se somment à l'écart total.
- Toutes les briques éteintes, SunShare redevient exactement « Règles simples » (C2) : la cascade part d'un quartier connu.
- Le bilan de fin d'histoire résume cette page : moyennes de campagne, IA centralisée comprise.

## Limites

- Le découpage en cinq briques est un choix. La réputation, l'îlotage et l'élection d'un remplaçant n'y sont pas : un jour sans tricheur ni panne, ils ne servent à rien.
- « Appareils coordonnés » réunit le plan individuel et l'accord avec le transformateur : éteinte, cette brique rend au foyer ses habitudes.
- La dégradation est mesurée selon les messages perdus et l'heure de la panne. Le retrait progressif de maisons viendra avec l'étude du graphe (A7), le temps de calcul avec A11.
