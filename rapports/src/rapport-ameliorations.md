---
title: "SunShare, version 2 : le rapport des améliorations"
subtitle: "Ce qui a changé, pourquoi, et ce que les mesures en disent, favorable ou non"
date: 2026-12-27
outline: true
figures: fixes
---
{% set preuves = etude("evidence", "evidence.json") %}
{% set prive = etude("privacy", "vie_privee.json").phrases %}
{% set doute = etude("uncertainty", "incertitude.json") %}
{% set triche = etude("cheating", "triche.json") %}
{% set ramadan = etude("ramadan", "ramadan.json") %}
{% set foyers = etude("households", "foyers.json") %}
{% set commerage = etude("learning", "commerage.json") %}
{% set taille = etude("complexity", "complexite.json") %}
{% set briques = etude("ablation", "ablation.json") %}
> **En bref.** La version 1 montrait un quartier qui s'organise seul. La version 2 répond à une question plus dure : *est-ce vraiment mieux qu'une IA centralisée ?* {{ preuves.journees[0].phrase }} {{ preuves.journees[1].phrase }} SunShare résiste mieux aux pannes et ne collecte aucune courbe. Il ne gagne pas partout, et ce rapport dit où.

# Pourquoi une version 2

Quatre faiblesses de la version 1, reconnues avant de commencer :

1. **Une comparaison trop facile.** L'IA centralisée connaissait l'avenir : ni un vrai concurrent, ni une défaite honnête. Et rien ne représentait une IA « chacun chez soi ».
2. **Des écarts sans preuve.** Une moyenne sur quelques tirages ne dit pas si un écart est réel.
3. **Un reste de chef.** Le carnet d'ordres et l'agent transformateur étaient deux points uniques de défaillance.
4. **Une interface pour ceux qui savent déjà.** Trop de codes, pas de guide, un seul thème.

Tous les résultats de la version 1 ont été figés avant la première modification (`experiments/reference/v1/`).

# Avant et après

```typst
#grid(columns: (1fr, 1fr), gutter: 10pt,
  figure(image("/docs/images/avant_v2/acte2.png"), caption: [Version 1, acte 2]),
  figure(image("/docs/images/acte2.png"), caption: [Version 2, acte 2]))
#grid(columns: (1fr, 1fr), gutter: 10pt,
  figure(image("/docs/images/avant_v2/acte7.png"), caption: [Version 1, le blackout]),
  figure(image("/docs/images/sombre/acte7.png"), caption: [Version 2, le blackout, thème sombre]))

```

SunShare complet, moyenne des journées simulées :

| Indicateur | Version 1, été | Version 2, été | Version 1, hiver | Version 2, hiver |
|---|---|---|---|---|
{% for nom, cle, d in [("Coût du quartier (DH/j)", "cout_total_dh_j", 0), ("Pointe du soir (kW)", "pointe_soir_kw", 1), ("Pointe sur 24 h (kW)", "pointe_jour_kw", 1), ("Soleil utilisé (%)", "autoconsommation_pct", 0), ("Effort des foyers modestes (% du revenu)", "effort_modeste_pct", 2)] %}
| {{ nom }} | {{ avant("configurations", ETE, "C6", cle, d) }} | {{ m("configurations", ETE, "C6", cle, d) }} | {{ avant("configurations", HIVER, "C6", cle, d) }} | {{ m("configurations", HIVER, "C6", cle, d) }} |
{% endfor %}

Le principal changement est la **pointe sur 24 h** : la version 1 l'avait déplacée du soir vers 22 h, sans le dire assez. La version 2 étale les recharges de la nuit entre des heures qui coûtent le même prix.

{% if m_brut("configurations", HIVER, "C6", "effort_modeste_pct") > avant_brut("configurations", HIVER, "C6", "effort_modeste_pct") %}
**Un recul, à dire aussi** : dans ce quartier, l'effort des foyers modestes monte un peu. L'aide va maintenant à tous ceux dont l'électricité pèse trop lourd, et plus seulement à une liste fixe de foyers modestes.
{% endif %}

# Mesurer juste

**Deux vrais concurrents (A2).** L'*IA isolée* a la même intelligence que SunShare, mais ne parle à personne. L'*IA centralisée* voit tout, décide pour tous, replanifie chaque quart d'heure, et doit prévoir comme nous. Un test vérifie qu'aucune des deux ne lit l'avenir. L'ancienne version clairvoyante reste, comme limite théorique.

**Des écarts établis ou non (A12).** Chaque mesure repose sur {{ preuves.tirages }} tirages. Un écart est « établi » si son intervalle de confiance à 95 % exclut zéro et si le test de Wilcoxon, corrigé pour le nombre de tests (Holm), passe sous 5 %. Sinon, nous écrivons « aucune différence établie ».

**Les défauts connus de la version 1 (A14).** La pointe de 22 h est lissée. L'aide aux foyers suit la part du revenu vraiment dépensée, et non une liste fixe. La batterie apprise a été réentraînée ; en hiver, une règle simple la bat encore : {{ contexte("hiver", "Version 2") }} pour la batterie apprise.

# Le résultat principal

![La page Preuves](docs/images/preuves.png "100%")

**Ce que l'on perd à se passer de chef** :

{% for p in preuves.pertes %}
- {{ p }}
{% endfor %}

**Pourquoi SunShare gagne ailleurs** :

{% for c in preuves.causes %}
- **{{ c.titre }}.** {{ c.texte }} {{ c.preuve }}
{% endfor %}

**Quelle brique apporte quoi (A9).** Les 32 combinaisons de cinq briques ont été simulées. Sans aucune, une journée d'été coûte {{ fr(briques.lignes[0].sans, 0) }} DH ; avec toutes, {{ fr(briques.lignes[0].avec, 0) }}. La part juste de chacune (valeur de Shapley) est dans l'espace Preuves.

# Tenir quand tout va mal

**Plus de service irremplaçable (A10).** Si l'hôte du carnet d'ordres ou l'agent transformateur tombe, les maisons négocient entre voisines, puis élisent un remplaçant : algorithme de Bully, plus un vote à la majorité pour ne jamais avoir deux carnets.

**Les messages perdus sont renvoyés (A21).** Chaque message demande un accusé de réception. Avec 20 % de pertes, la journée passe de {{ m("pannes_reseau_messages", ETE, "20 % perdus", "cout_total_dh_j") }} DH sans relance à {{ m("pannes_reseau_messages", ETE, "20 % perdus, relance", "cout_total_dh_j") }} avec ; sans perte, elle coûte {{ m("pannes_reseau_messages", ETE, "0 % perdus", "cout_total_dh_j") }} DH. Le prix : bien plus de messages.

{% for d in preuves.degradation %}
- {{ d.titre }} : {{ d.phrase[0] | lower }}{{ d.phrase[1:] }}
{% endfor %}

**Les longs blackouts (A22).** La réserve de la batterie commune est passée de 30 à 50 %. En hiver nuageux, les besoins vitaux tiennent {{ verif("duree", "vital_premier_manque_h", 0, saison="hiver nuageux", reserve_pct=50) }} heures en moyenne au lieu de {{ verif("duree", "vital_premier_manque_h", 0, saison="hiver nuageux", reserve_pct=30) }}.

# Science des données

## Que devine-t-on sur vous ? (A13)

{{ prive.fuite }} {{ prive.defense }} {{ prive.reste }}

{{ prive.parametres }}

## Apprendre sans serveur (A15)

{{ commerage.phrase }}

## De vrais foyers (A16)

Nos foyers simulés viennent d'un seul foyer français. Nous avons donc refait l'apprentissage sur des foyers de Londres. {{ foyers.phrases.groupes }} {{ foyers.phrases.difference }} {{ foyers.phrases.apprentissage }}

## Une fourchette au lieu d'un chiffre (A18)

{{ doute.phrases.promesse }} {{ doute.phrases.pire }}

{{ doute.phrases.usage }}

## Des tricheurs plus malins (A19)

{{ triche.phrases.cout }} {{ triche.phrases.gain }}

{{ triche.phrases.vus }} {{ triche.phrases.limite }}

{{ triche.phrases.poids }} Notre premier cahier des charges parlait d'un « gros vendeur » : la mesure a montré que c'est un gros acheteur.

## Ramadan et heure légale (A20)

{{ ramadan.phrases.adaptation }} {{ ramadan.phrases.centralisee }}

{{ ramadan.phrases.surprise }} {{ ramadan.phrases.reserve }}

{{ ramadan.phrases.horloge }}

# Une interface pour comprendre

- **Quatre espaces (A5)** : Histoire, Laboratoire, Preuves, Concepts. Trois graphiques au plus sur l'écran du quartier.
- **Deux thèmes et deux niveaux (A6, A8)** : clair ou sombre, avec le même sens des couleurs ; Simple cache les codes, Expert les montre.
- **Le quartier en graphe (A7)** : on coupe un nœud, et on voit qui reste relié.
- **Le passage à l'échelle (A11)** : {{ taille.phrase }}
- **Un tutoriel qui vérifie (A4)** : une visite, des expériences et des missions validées par la simulation elle-même.
- **Le quartier en 3D, à la demande (A3)** : la 2D reste la vue de référence.
- **Défiez l'IA, version 2 (A17)** : trois adversaires, un rôle de chef du quartier, et l'avis de l'agent après chaque tour.

![Le quartier en 3D](docs/images/guide/trois_d.png "80%")

# Les concepts mobilisés

| Domaine | Version 1 | Ajouté en version 2 |
|---|---|---|
| Systèmes multi-agents | agents hybrides, Contract Net, tableau noir, confiance | élection de Bully, vote à la majorité, tricheurs stratégiques |
| Systèmes distribués | pair à pair, Ray, Parameter Server | accusés et relances, commérage, détection de pannes, graphes, complexité |
| Apprentissage | prévision fédérée, Q-Learning | prévision conforme, détection d'anomalies, adaptation à d'autres habitudes |
| Science des données | figures, moyennes | bootstrap, Wilcoxon, Holm, valeur de Shapley, k-means, silhouette, ACP, attaque de vie privée |

# Ce qui reste faible

- **En hiver, l'IA centralisée coûte moins cher**, et une règle simple bat la batterie apprise.
- **SunShare parle beaucoup**, et la relance des messages n'arrange rien.
- **La vie privée est meilleure, pas parfaite** : les foyers qui demandent de l'aide restent transparents.
- **Des données étrangères.** Le soleil et le tarif sont marocains ; les habitudes viennent de France et de Londres.
- **L'heure du simulateur** est GMT+1, alors que le Maroc est à GMT depuis septembre 2026.
- **La vente entre voisins n'est pas encore permise** au Maroc : le projet suppose un cadre d'autoconsommation collective.

# Refaire ce travail

`make experiments` refait toutes les mesures (environ {{ durees.total_min }} minutes sur un portable), `make report` tous les rapports. Aucun chiffre de résultat n'est écrit à la main dans ce document. Les choix et leurs raisons sont dans `docs/decisions/`, ADR-017 à ADR-036.
