# ADR-022 — Lisser la nuit, au même prix

**Statut** : acceptée, décembre 2026.

## Contexte

La pointe du soir (18 h à 22 h) avait presque disparu, mais la pointe sur 24 h s'était déplacée juste après 22 h (F5). Mesuré heure par heure : ce sont les appareils décalés, pas les batteries. Toutes les heures creuses coûtent le même prix, et à prix égal chacun prenait la première. Le transformateur n'intervenait qu'à 85 % de sa capacité : ce pic passait inaperçu.

## Décision

Quand plusieurs heures se valent pour un foyer, à `smoothing_dh_per_kwh` près, il les propose toutes au transformateur (REQUEST). Celui-ci répond par les moins chargées (AGREE), puis met sa prévision à jour avant la demande suivante : c'est le remplissage de vallée, déjà utilisé après un appel d'offres.

- Le foyer ne paie pas plus cher, donc il ne reçoit aucun dédommagement.
- Sans réponse (panne, message perdu), il garde son propre plan.
- Le transformateur n'apprend que les heures possibles d'un appareil, comme pour un appel d'offres.
- Le lissage est propre à C6. C5 garde le seul appel d'offres : il reste la référence, et l'acte 3 montre toujours cet appel.

## Conséquences

L'expérience `lissage` compare C6 à C5 et à C6 sans lissage : la pointe sur 24 h baisse dans tous les tirages, et le coût du quartier baisse aussi. Effet secondaire : en hiver, la règle simple de batterie en profite plus que la table apprise ([ADR-020](ADR-020-la-batterie-apprend-pour-le-quartier.md)). La pointe sur 24 h est publiée partout à côté de la pointe du soir.

## Limite

Si l'agent transformateur tombe avant 7 h et que personne ne le remplace, la pointe de 22 h revient. Depuis l'[ADR-023](ADR-023-elire-un-remplacant.md), les maisons élisent un remplaçant.

## Alternatives écartées

- Abaisser le seuil d'alerte de l'appel d'offres : il faudrait payer des foyers pour un déplacement qui ne leur coûte rien.
- Tirer l'heure au hasard parmi celles de même prix : aucun message, mais des bosses par malchance.
