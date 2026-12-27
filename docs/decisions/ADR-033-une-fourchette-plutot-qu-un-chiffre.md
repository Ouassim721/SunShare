# ADR-033 — Une fourchette plutôt qu'un seul chiffre

**Statut** : acceptée, décembre 2026 (A18).

## Contexte

La prévision d'un foyer se trompe beaucoup, et rien ne le disait : ni à l'écran, ni à l'agent qui vend sa batterie le soir.

## Décision

- **Prévision conforme** (`learning/forecasting/conformal.py`). On mesure les erreurs du modèle sur des journées qu'il n'a pas apprises, et on prend la largeur qui en couvre 90 %. Aucune loi n'est supposée. La fourchette est plus large aux heures difficiles.
- **Tout reste chez soi** : chaque foyer calcule sa fourchette avec ses erreurs. L'IA isolée a les siennes, tirées de son propre modèle.
- **On publie la couverture réelle**, foyer par foyer, à côté de la promesse.
- **Une réserve qui grandit avec l'incertitude** (`coordination/reserve.py`). Avant de vendre ou de se vider, la maison garde de quoi passer ses heures plus chères, jusqu'au haut de la fourchette. La marge est réglée sur l'énergie totale des prochaines heures, car les erreurs d'une soirée se compensent en partie.
- **Activée dans C6 et dans C2I**, pour rester à armes égales. Le choix a été fait sur les tirages 301 à 330, qui ne servent à aucune campagne ; les chiffres publiés viennent des tirages 1 à 30.

## Ce que la mesure dit

- La promesse n'est pas tout à fait tenue : les habitudes changent d'une semaine à l'autre. Refaire le réglage chaque jour aide un peu, surtout le foyer le moins régulier.
- La pointe du soir baisse en hiver et en mars, sans surcoût. En été, la baisse n'est pas établie.
- **Défavorable** : le soir, il y a moins d'énergie à vendre aux voisins. L'effort des foyers modestes monte de quelques centièmes de point.

## Limites

- Seulement quatre journées de réglage par foyer : les quarts d'heure d'une même journée se ressemblent, donc l'échantillon utile est petit.
- Un bâtiment sans réglage à lui prend la marge médiane des foyers.
