# ADR-037 — Un temps qui glisse, une 3D qui se présente

**Statut** : acceptée, décembre 2026. Complète l'ADR-028.

## Contexte

L'écran sautait d'un quart d'heure au suivant : horloge, soleil, flux et courbes changeaient d'un coup, et ce saut attirait l'œil plus que le contenu. La vue 3D était lisible mais pauvre : boîtes, toits plats, lumière grise, et une maison coupée au bord de l'image.

## Pourquoi garder le pas de 15 minutes dans le moteur

Le quart d'heure est le rythme du marché, des compteurs et des données. Un pas d'une minute multiplierait les calculs et les messages par quinze, demanderait des données que nous n'avons pas, et changerait tous les résultats publiés. **Le problème était dans l'affichage : la solution aussi.**

## Décision

- **L'écran glisse entre deux états mesurés** (`frontend/src/api/glide.ts`). Le serveur envoie chaque état au début du pas ; l'écran met la durée du pas pour l'atteindre. Il a donc toujours un état d'avance et n'invente rien au-delà.
- **Seuls les nombres glissent** : puissances, niveaux, position du soleil, compteurs. Les mots, les alertes et les messages apparaissent à l'heure exacte de leur état.
- **À l'arrêt, l'écran montre toujours un état mesuré**, jamais un mélange. Une pause termine le trajet en un tiers de seconde.
- **Réglage « moins d'animations » du système** : aucun glissement, les états se suivent comme avant.
- **La 3D est une maquette.** Architecture fusionnée en un seul maillage, objets animés dessinés par paquets, ombres recalculées seulement quand le soleil a tourné.
- **Chaque différence visible reste une information** : la taille d'une maison suit le revenu du foyer, elle est tournée comme ses panneaux, son toit a leur pente, un panneau dessiné vaut 1 kWc, les lampadaires s'éteignent quand le réseau national est coupé. Ni arbres ni passants.
- **Le cadrage est calculé** : la caméra recule juste assez pour montrer tout le quartier, quelle que soit la fenêtre.

## Conséquences

- Aucun résultat ne change : le moteur n'est pas modifié. Dans le serveur, seule l'attente entre deux pas l'est, pour un rythme régulier et un changement de vitesse immédiat.
- Sur le PC de démonstration (Intel Iris Xe), pendant la lecture : de 88 à 112 images par seconde en 1366 x 768 (57 auparavant) et environ 57 en 1920 x 1080. Mesure faite avec un script, en décembre 2026.
- `tests/test_interface.py` vérifie que l'heure avance sans reculer, que l'arrêt tombe sur un état mesuré, que « moins d'animations » est respecté, et que les 28 bâtiments sont visibles.

## Limites

- Entre deux états, la valeur affichée est une moyenne des deux, pas une mesure. Les chiffres à citer sont ceux de l'arrêt.
- La lune est une lumière de convention : elle n'est pas à sa vraie place.
