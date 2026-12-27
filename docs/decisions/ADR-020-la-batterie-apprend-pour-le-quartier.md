# ADR-020 — La batterie apprend pour le quartier, et voit plus loin

**Statut** : acceptée, décembre 2026. Complète l'ADR-011.

## Contexte

En hiver, la politique apprise coûtait plus cher que la règle simple B1 (F9). Le cahier proposait deux pistes : régler la prime de réserve, et ajouter à l'état le soleil annoncé pour le lendemain.

## Ce que les essais ont montré

Chaque cause a été testée seule. Les essais ont utilisé des graines différentes de celles de la campagne (1 à 30), qui sert de vérification.

1. **Gamma était trop petit.** Avec 0,9 par heure, un dirham gagné dans huit heures ne compte plus que 0,43 : la batterie se vidait le matin au lieu d'attendre la pointe.
2. **La récompense ne visait pas le bon but.** La table maximisait le gain de la maison (vente au prix local), alors qu'elle est jugée sur le coût du quartier. Un kWh vendu à la pointe évite un achat au tarif du réseau : c'est sa vraie valeur commune.
3. **Le Q-Learning apprenait mal.** Trois défauts : le niveau de batterie arrondi à une case (une petite décharge semblait gratuite), un pas d'apprentissage fixe, et une récompense noyée dans la facture du foyer, que la batterie ne contrôle pas.
4. **La prime de réserve compte peu, et le soleil annoncé n'aide pas** : trois fois plus d'états à explorer, sans gain.

## Décision

- Gamma passe à 0,99.
- Un kWh vendu à un voisin compte au tarif du réseau qu'il évite.
- La récompense est ce que la batterie rapporte par rapport à ne rien faire. La meilleure politique reste la même, mais elle s'apprend bien plus vite.
- Le Q-Learning partage chaque niveau entre les deux cases voisines, comme la programmation dynamique. Son pas d'apprentissage part de 0,1 (TP) et diminue à chaque visite.
- Le soleil annoncé reste une option (`rl.outlook_edges`), éteinte par défaut.

## Conséquences

- `verifications/hiver.json` republie l'étude, une cause à la fois. `comparaisons.json` (famille `batterie_apprise`) donne le verdict face à B1.
- L'IA isolée (C2I) utilise la même table : vérifié, son coût ne change pas. La comparaison reste juste.

## Résultat de la campagne

- **Été** : la table apprise bat B1 dans tous les tirages.
- **Hiver : elle perd encore**, dans presque tous les tirages, même si le coût a baissé par rapport à la version 1. Le critère d'A14 n'est donc pas atteint, et le résultat est publié.
- **Pourquoi l'essai disait le contraire ?** Il a été fait avant le lissage de la nuit ([ADR-022](ADR-022-lisser-la-nuit-au-meme-prix.md)). `hiver.json` (partie `contexte`) refait le duel sans lui : la table gagne alors. Le lissage fait baisser le coût des deux politiques, mais davantage celui de B1. La nouvelle aide ([ADR-021](ADR-021-aider-selon-l-effort-reel.md)) joue dans le même sens, plus faiblement.
- Nous n'avons pas réglé la table de nouveau après avoir vu ce résultat : elle serait alors ajustée sur les tirages qui servent de preuve.

## Limites

- La table vaut pour un prix de batterie donné (`verifications/prix_batterie.json`) : si ce prix change, son avance d'été disparaît, même en la réapprenant.

- Une maison qui suit cette table pense au quartier : elle peut gagner un peu moins qu'en étant égoïste.
- La table est apprise sur des quartiers C5 simulés, pas sur C6 : elle ne connaît ni le lissage ni la solidarité.

## Alternative écartée

Une table par saison : elle voit quatre fois moins de journées, et la saison n'était pas la cause.
