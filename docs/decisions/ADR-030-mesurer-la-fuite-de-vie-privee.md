# ADR-030 — Mesurer la fuite de vie privée au lieu de la déclarer

**Statut** : acceptée, décembre 2026.

## Contexte

Nous annoncions « 0 octet de donnée brute ». C'est vrai, mais un foyer sans panneaux demande au marché exactement ce qu'il consomme : ses ordres parlent à la place de sa courbe.

## Décision

- **Un attaquant fort** lit tous les messages, connaît la météo et les toits, et s'est entraîné sur d'autres maisons. Aucune maison n'est à la fois apprise et testée.
- **Un score** : 0 % s'il ne fait pas mieux que l'heure et la météo, 100 % s'il retrouve la courbe exacte.
- **Trois défenses**, coupées par défaut : ordres arrondis ; ordres regroupés par rue avec des masques qui s'annulent ; envois de l'apprentissage fédéré bornés puis bruités.
- **Epsilon n'est affiché que parce que les envois sont bornés.** Sans borne, l'écran dit « aucune garantie ».

## Ce que la mesure dit

- SunShare laisse deviner beaucoup, mais moins que l'architecture centralisée.
- Regrouper par rue protège bien les bâtiments qui ne demandent pas d'aide, pour un coût presque nul. Arrondir coûte plus cher.
- **La solidarité coûte de la vie privée** : demander de l'aide, c'est dire ce qui manque. Ces foyers sont les plus transparents, et aucune de nos défenses ne les protège.
- Avec si peu de foyers, un bruit qui donne une vraie garantie détruit la prévision. Un bruit plus faible suffit à gêner notre attaquant, sans rien prouver contre un meilleur.

## Pourquoi les défenses restent coupées par défaut

Le regroupement suppose que les compteurs scellés apparient les maisons et taisent les quantités : c'est une hypothèse de plus. Et si un seul ordre se perd, la rue entière passe son tour.
