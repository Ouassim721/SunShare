# ADR-023 — Élire un remplaçant quand un service commun tombe

**Statut** : acceptée, décembre 2026.

## Contexte

Sans relève, une panne du carnet d'ordres dure toute la journée et coûte cher (F4). Sans l'agent transformateur, la pointe de 22 h revient. Sans le guichet, l'effort des foyers modestes double presque.

## Décision

- **Détecter.** Une maison qui attend une réponse et n'en reçoit pas demande « es-tu là ? », jusqu'à trois fois. Un message perdu n'est donc pas pris pour une panne.
- **Tenir.** Ceux que le carnet laisse sans réponse négocient directement entre voisins (Contract Net).
- **Élire.** Après deux quarts d'heure de silence, élection de **Bully** : la maison de plus haut rang qui répond se présente.
- **Voter.** Le candidat doit réunir plus de la moitié des voix, et chacun ne vote qu'une fois par scrutin. Bully seul suppose un réseau fiable : avec des messages perdus, il peut donner deux élus.
- **Reprendre.** L'élu relance le service chez lui, sous une nouvelle adresse et un numéro de mandat. Un ancien hôte encore vivant se retire dès qu'il apprend l'existence d'un mandat plus récent.

La règle vaut pour les trois services. Ils n'ont pas de secret à transmettre : le tableau du carnet se vide à chaque pas, et les maisons redisent leurs plans au nouvel agent transformateur. Une maison écartée pour triche ne peut ni être élue, ni héberger.

## Conséquences

- Sans panne ni message perdu, rien ne change, sauf quelques questions posées au guichet : il peut n'avoir rien à donner, donc son silence ne prouve rien.
- `tests/test_takeover.py` : un seul hôte malgré les messages perdus ou des élections simultanées, deuxième panne, fausse alerte, même élu sur `LocalBus` et sur `SpadeBus`.
- `verifications/pannes.json` compare chaque panne avec et sans relève ; `verifications/election.json` donne le délai et les messages selon la part de messages perdus. La même panne de midi est jouée en centralisé et en distribué dans la campagne (`concurrents`).

## Limites

- Une élection coûte environ mille messages, l'équivalent de dix quarts d'heure de fonctionnement.
- Il faut plus de la moitié des maisons joignables. Si le réseau de communication se coupe en deux, seule la plus grande partie peut élire un hôte : c'est le prix d'un élu unique.
- Quand un message sur deux se perd, il n'y a toujours qu'un seul élu, mais il peut se faire attendre plusieurs heures.
- Avec 20 à 40 % de messages perdus, la relève est paradoxalement plus rapide : les maisons, déjà inquiètes, atteignent plus tôt les deux quarts d'heure de silence.
- L'IA centralisée (C3R) n'a pas de serveur de secours dans la comparaison. Elle pourrait en avoir un ; il faudrait alors lui confier aussi toutes les courbes privées.
- On suppose que le compteur du transformateur, un appareil, reste lisible quand le programme tombe [HYP].
- Le serveur de l'apprentissage fédéré n'est pas concerné : il sert avant la journée, pas pendant (A15).

## Alternatives écartées

- Bully sans vote : deux carnets possibles si une réponse se perd.
- Un hôte de secours désigné d'avance : plus simple, mais il peut tomber aussi.
- Rester en négociation bilatérale : aucun point commun, mais bien plus de messages et des échanges moins bons.
