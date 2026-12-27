---
title: "Sprint 9 : évaluation et impact"
subtitle: "Des simulations par centaines pour vérifier neuf objectifs"
date: 2026-12-20
---
> **Résumé.** Chaque solution est comparée à la situation sans elle, sur les mêmes journées. {{ objectifs | selectattr("verdict", "equalto", "atteint") | list | length }} objectifs sur 9 sont atteints dans tous les cas testés ; les autres le sont en partie, et nous disons pourquoi.

# Objectifs et statut

| Objectif | Statut |
|---|---|
| Campagnes Ray, C0 à C6 et tous les scénarios | fait : `make experiments` |
| Figures D1 à D9 | fait |
| Dimensionnement avec Ray Tune (F16) | fait |
| Impact économique, social, climat (F15) | fait : `docs/impact.md` |

# Ce qui a été construit

- **Un plan d'expériences en YAML** (`configs/experiments/campagne.yaml`) : 9 expériences au départ, {{ chaine[0].seeds }} tirages chacune (de 10 jours pour les batteries).
- **Des comparaisons deux à deux** : chaque variante vit les mêmes journées. Un avantage est annoncé seulement s'il est établi : intervalle de confiance à 95 % et test de Wilcoxon corrigé.
- **Des rapports sans chiffre recopié** : les textes contiennent des champs, remplis depuis les fichiers de résultats.

# Décisions

ADR-015 (rapports générés), ADR-008 (référence centralisée juste).

# Lien avec le cours

**Ray Tasks** pour les campagnes, **Ray Tune** pour le dimensionnement (cours Architectures).

# Résultats

| | Verdict | Preuve |
|---|---|---|
{% for o in objectifs %}
| {{ o.code }} | **{{ o.verdict }}** | {{ o.proof }} |
{% endfor %}

![Part du soleil utilisée, par configuration](docs/images/figures/d1_autoconsommation.png "95%")

**Le bon dimensionnement.** Ray Tune a essayé {{ taille.essais | length }} combinaisons, sur deux saisons et {{ taille.graines }} tirages.

![Coût complet, autonomie et équité](docs/images/figures/dimensionnement.png "100%")

# Problèmes rencontrés

| Problème | Solution |
|---|---|
| Une simulation de 30 jours affichait des totaux trompeurs | tous les flux sont donnés par jour |
| Un quartier de 500 bâtiments était trop lent (69 s) | dons regroupés, distances en cache : 19 s |
| Moyennes proches et écarts-types larges | comparaison tirage par tirage |
| Sur une machine chargée, Ray dépasse parfois les 30 s de démarrage permises, et un test échoue | second essai automatique (`core/cluster.py`) ; la panne a été provoquée pour le vérifier |

# Fonctions clés

{{ code("src/sunshare/experiments/runner_ray.py", "run_job") }}

{{ code("src/sunshare/experiments/sizing_tune.py", "evaluate") }}

# Questions probables

**Combien de tirages faut-il ?** Dix suffisaient pour les grands effets. Pour les petits écarts, nous sommes passés à {{ chaine[0].seeds }} tirages, avec un intervalle de confiance et un test statistique pour chaque comparaison (ADR-019).

**Vos résultats valent-ils pour un vrai quartier ?** Les ordres de grandeur, sans doute. Les valeurs exactes dépendent d'hypothèses, toutes listées dans `docs/sources.md` et modifiables.

# Points en suspens

Une étude de sensibilité au prix de la batterie serait utile.
