# ADR-021 — Aider selon l'effort réel

**Statut** : acceptée, décembre 2026. Remplace la liste fixe de foyers prioritaires.

## Contexte

Dans le quartier de la démo, la solidarité faisait monter le Gini de l'effort (D4). Foyer par foyer, la liste fixe se trompait : un foyer modeste équipé de panneaux était aidé jusqu'à une facture négative, deux autres ne recevaient rien, et des foyers moyens déjà très chargés finançaient l'aide.

## Décision

L'effort est la part du revenu dépensée en électricité.

- **Qui reçoit ?** Tout foyer dont l'effort dépasse `effort_threshold_pct`. Les autres contribuent.
- **Combien ?** Au prorata du besoin et de l'effort dépassé, divisé par la tranche de revenu : un dirham soulage plus un petit budget.
- **Sa propre batterie d'abord.** On ne demande que ce qu'elle ne peut pas couvrir.
- **La batterie commune** couvre tout le besoin d'un foyer modeste, mais une partie seulement de celui des autres foyers aidés (`battery_share_others`).
- **Un financement plus fort** : quota social de 30 % et don volontaire de 50 % du surplus, demandés aux seuls foyers à faible effort.

**Vie privée.** Le foyer calcule son effort chez lui. Il envoie un pourcentage arrondi et la tranche déclarée, jamais son revenu ni sa facture.

## Conséquences

- `comparaisons.json` (famille `equite`) compare cette règle à « sans solidarité » et à l'ancienne liste fixe, dans les deux quartiers.
- Quartier inégal : le Gini et l'effort des modestes baissent dans tous les tirages. Quartier de la démo : l'effort des modestes baisse, mais la baisse du Gini n'est pas établie.
- Face à la liste fixe, le Gini et l'effort des foyers moyens baissent dans les deux quartiers. L'effort des modestes est à égalité, un peu plus haut en moyenne dans celui de la démo : c'est l'arbitrage.
- L'aide coûte un peu au quartier, un à trois dirhams par jour.
- L'interface entoure de violet les foyers modestes, servis en premier par la batterie commune, et non plus une liste.

## Limites

- Il y a un arbitrage : plus on aide les foyers moyens, plus le Gini baisse, mais plus l'effort des modestes remonte. Les réglages choisis sont un compromis, pas un optimum.
- L'effort est déclaré par le foyer. Rien n'empêche un tricheur de le gonfler : le compteur connaît sa facture, pas son revenu.
- Une voiture électrique augmente l'effort, donc l'aide reçue.

## Alternatives écartées

- Aider selon l'effort sans tenir compte du revenu : le Gini baissait dans les deux quartiers, mais l'effort des modestes remontait trop.
- Ne pas exiger l'usage de sa propre batterie : l'aide, moins chère que l'usure, récompensait la passivité. Un test du jeu « Défiez l'IA » l'a révélé.
