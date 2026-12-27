# ADR-035 — Ramadan, et la question de l'heure légale

**Statut** : acceptée, décembre 2026 (A20).

## Contexte

Pendant le Ramadan, les repas et les horaires changent d'un coup. Les agents, eux, ont appris sur des journées ordinaires. Aucune mesure publique de la consommation marocaine pendant ce mois n'a été trouvée.

En préparant ce scénario, nous avons découvert un fait nouveau : **depuis le 20 septembre 2026, le Maroc est à GMT toute l'année** (décret n° 2.26.530, voir `docs/sources.md`). Le projet simule GMT+1.

## Décision

- **Un scénario `ramadan`**, entièrement marqué `[HYP]` : une part du petit déjeuner passe à l'aube, le déjeuner à la rupture du jeûne, la soirée s'allonge. L'énergie de la journée ne change pas, et ce qui tourne en permanence ne bouge pas.
- **Rien n'est réentraîné** : c'est un test d'adaptation.
- **Une chose change à la fois** : mars ordinaire, puis mars à GMT (l'horloge seule), puis le Ramadan à GMT (les habitudes seules). Le premier jour est étudié à part : les prévisions n'ont encore vu que des journées ordinaires.
- **Le projet reste à GMT+1** (choix confirmé le 27 décembre 2026, une fois l'effet mesuré). Passer à GMT change peu les coûts et aucun verdict, mais obligerait à réentraîner la batterie et à revoir les heures de la démo. L'écart est publié, et non caché.

## Ce que la mesure dit

- SunShare s'adapte sans réapprendre : le modèle partagé lit les habitudes des derniers jours. Le premier jour, l'erreur de prévision monte, puis elle redescend.
- L'IA centralisée reste moins chère que SunShare ces jours-là.
- Passer à GMT change peu le coût d'une journée, et aucun verdict face à l'IA centralisée. Mais le soleil se couche plus tôt à la montre : en mars, la pointe du soir double presque.

## Limites

- Des habitudes supposées ne prouvent rien sur les vraies. Le scénario teste la souplesse des agents, pas la consommation des Marocains.
- Les heures de pointe du tarif restent les mêmes à la montre.
