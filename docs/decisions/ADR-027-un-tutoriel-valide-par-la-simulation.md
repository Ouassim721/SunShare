# ADR-027 — Un tutoriel validé par la simulation

**Statut** : acceptée, décembre 2026.

## Contexte

Le guide de l'interface est complet, mais personne ne lit un guide avant d'essayer. Il fallait apprendre à lancer, lire, tester et jouer depuis l'écran lui-même.

## Décision

- **Un seul fichier de textes**, `configs/tutorial.yaml`, lu par l'interface et par `docs/guide_interface.md` : une seule version à tenir à jour.
- **La visite éclaire le vrai écran**, pas une image. Elle change d'espace quand il le faut.
- **Une mission est validée par des faits mesurés** (`facts`, envoyés à chaque pas) : surcharge, énergie échangée, tricheurs écartés, relèves. Cliquer ne suffit pas.
- **Rien ne se lance tout seul.** Une invitation discrète apparaît à la première visite.

## Conséquences

- `tests/test_tutorial.py` joue la solution de chaque mission et vérifie qu'elle la valide, et que ne rien faire ne la valide pas. Il vérifie aussi que chaque commande citée existe.
- `tests/test_interface.py` parcourt toute la visite dans un vrai navigateur et gagne une mission.
- Dans la page hors ligne, la visite, les commandes et le lexique marchent ; le reste annonce qu'il lui faut le serveur.

## Limite

Les missions réussies sont oubliées quand on recharge la page : elles servent à apprendre, pas à noter.
