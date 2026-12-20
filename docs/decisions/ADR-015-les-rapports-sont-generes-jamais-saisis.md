# ADR-015 — Les rapports sont générés, jamais saisis

**Statut** : acceptée, décembre 2026

## Contexte

Un chiffre recopié à la main finit par être faux.

## Décision

Les textes (`rapports/src/`) contiennent des champs remplis depuis `experiments/results/`. Markdown, puis Typst, puis PDF.

## Conséquences

`make report` suffit après une nouvelle campagne. Un champ sans donnée arrête la génération.

## Alternative écartée

Word ou LaTeX : pas reproductible, ou installation lourde.
