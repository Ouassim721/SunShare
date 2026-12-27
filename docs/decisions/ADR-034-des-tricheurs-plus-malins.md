# ADR-034 — Des tricheurs plus malins

**Statut** : acceptée, décembre 2026 (A19).

## Contexte

Nos deux triches étaient grossières : la réputation les voyait en trois quarts d'heure. Un vrai tricheur connaît les règles.

## Décision

- **Trois triches de plus** (`agents/cheater.py`) : garder une petite part de chaque vente, tricher de temps en temps, ou se relayer à deux en surveillant sa réputation publique.
- **Des compteurs imparfaits et des honnêtes maladroits**, dans cette étude seulement (`trust.meter_error`, `trust.incident_probability`). Sans eux, tout défaut trahirait un tricheur et la comparaison serait truquée.
- **Un détecteur d'anomalies** (`trust/anomaly.py`, Isolation Forest). Il apprend sur des journées sans tricheur, son alarme est réglée sur d'autres, et il est jugé sur d'autres encore. Il est comparé à la réputation et à deux règles d'une ligne (moyenne, médiane).
- **Le coût complet** : l'écart avec la même journée sans tricheur, et ce que gagne le tricheur.
- **Le détecteur n'exclut personne.** Il accuse des honnêtes, et il conclut le soir. Dans C6, la réputation reste seule à décider ; le détecteur sert à alerter.

## Ce que la mesure dit

- Payer seulement ce qui est livré, avec une pénalité, suffit à rendre chaque triche perdante. Mais le quartier paie encore un surcoût.
- Deux complices, ou une petite retenue constante, échappent à la réputation. Le détecteur les voit. Avec de mauvais compteurs, il rate une partie des petites retenues.
- **Une erreur de notre cahier corrigée.** Il parlait d'un « gros vendeur » : la batterie commune gagnerait en demandant plus cher. C'est faux : elle ne vend presque rien au marché. Tout le gain vient de ses **achats** de midi. Le problème à surveiller est donc un gros acheteur (`market/watch.py`).

## Limites

- Le détecteur suppose des journées sans tricheur pour apprendre la normalité.
- La médiane, l'une de ses cinq mesures, a été choisie en pensant aux petites retenues : une triche que nous n'avons pas imaginée pourrait lui échapper.
- L'étude porte sur l'été, avec deux tricheurs par jour.
