# ADR-010 — Un petit réseau numpy pour la prévision fédérée

**Statut** : acceptée, décembre 2026

## Contexte

Le même modèle doit tourner en local, en centralisé et en fédéré, et la démo ne doit pas dépendre de PyTorch.

## Décision

Perceptron à une couche écrit en numpy, qui apprend l'écart à l'habitude. FedAvg synchrone et asynchrone avec des acteurs Ray. LightGBM et LSTM servent de références.

## Conséquences

Code lisible en une page, entraînement de quelques secondes. Les journées d'apprentissage et de simulation sont séparées.

## Alternative écartée

Un grand modèle : gain faible sur 23 foyers, démo plus lourde.
