# ADR-029 — Relancer les messages perdus, garder une plus grande réserve

**Statut** : acceptée, décembre 2026.

## Contexte

Deux faiblesses connues : un message perdu l'était pour toujours, et le quartier payait bien plus cher sur un mauvais réseau ; pendant un long blackout d'hiver, les besoins vitaux finissaient par manquer.

## Décision

**Les messages (A21).** Le destinataire accuse réception. Sans accusé, l'émetteur renvoie, trois fois au plus (`network.retries`). L'accusé peut se perdre aussi : le message arrive alors deux fois, et le second est ignoré. Tout se passe dans le transport ; les agents ne changent pas. La règle vaut pour toutes les configurations, donc aussi pour nos concurrents.

**La réserve (A22).** La batterie commune garde 50 % en temps normal, au lieu de 30 %. Le niveau a été choisi sur des tirages qui ne servent à aucune campagne.

- **Essayé, sans effet** : réserver le vital sur 24, 48 ou 72 h au lieu de « jusqu'au matin ». En hiver, la batterie est déjà basse quand le courant tombe : il n'y a plus rien à économiser.
- **Taille gardée : 60 kWh.** Une batterie de 30 kWh coûte moins cher, mais ne sert pas tout le vital pendant six heures d'hiver nuageux.

## Conséquences

- Les accusés et les relances sont comptés à part (`accuses_reception`, `messages_relances`) et publiés à côté du gain.
- La campagne `pannes_reseau_messages` garde les deux cas : sans relance, puis avec.
- La durée tenue et le prix de la réserve sont dans `experiments/results/verifications/duree.json`.

## Limites

- Même sans aucune perte, chaque message demande un accusé : le trafic double presque.
- Le modèle suppose que trois relances tiennent dans le quart d'heure, et que les pertes sont indépendantes. Une coupure longue du réseau de communication ne se répare pas ainsi.
- En hiver nuageux, le vital manque toujours avant la fin d'un blackout de plusieurs jours.
