# Bilan final de SunShare

Ouassim Derja et Badreddine Benhila, 20 décembre 2026.

Le projet est terminé : la démo, les tests, les mesures et les rapports fonctionnent. {{ objectifs | selectattr("verdict", "equalto", "atteint") | list | length }} objectifs sur 9 sont atteints dans tous les cas testés. Les deux autres (D4 et D7) le sont en partie, et les rapports expliquent pourquoi.

## 1. Ce qui est réalisé

| Module | Statut | Remarque |
|---|---|---|
| F1 Quartier et transformateur | ✅ | 28, 40 ou 500 bâtiments |
| F2 Production solaire | ✅ | pvlib et PVGIS, pour Safi |
| F3 Consommation | ✅ | données UCI (foyer français) adaptées ; ramadan non modélisé |
| F4 Agents maison | ✅ | hybrides, avec explication en français |
| F5 Marché local | ✅ | cinq mécanismes, dont le consensus facultatif |
| F6 Batteries | ✅ | B0 à B3, batterie commune, usure |
| F7 Transformateur et flexibilité | ✅ | appel d'offres, créneaux, prix de congestion |
| F8 Prévision | ✅ | fédéré synchrone et asynchrone ; ❌ confidentialité différentielle (facultative) |
| F9 Solidarité | ✅ | quatre mécanismes et indice de Gini |
| F10 Confiance | ✅ | ❌ collusion de tricheurs (facultative) |
| F11 Blackout | ✅ | déclenchement en direct |
| F12 Humains et « Défiez l'IA » | ✅ | |
| F13 Messages FIPA-ACL | ✅ | bus local et SPADE (XMPP), mêmes résultats |
| F14 Interface et mode Histoire | ✅ | huit actes, écran partagé, page hors ligne |
| F15 Impact | ✅ | coût évité du transformateur non chiffré : aucune source trouvée |
| F16 Ray et dimensionnement | ✅ | campagnes et Ray Tune |

## 2. Lancer la démo

```
make demo
```

Dans PowerShell : `.\make demo`. Le navigateur s'ouvre sur `http://localhost:8000`. Touche **N** pour l'acte suivant, **→** pour le moment suivant, **espace** pour la pause.

1. **Le quartier aujourd'hui** : 13 h (soleil perdu), puis 20 h (pointe).
2. **On partage** : 13 h (flux verts), puis 22 h (surcharge).
3. **On se coordonne** : l'appel d'offres du transformateur.
4. **Personne n'est laissé de côté** : la solidarité, en violet.
5. **Sans espionner personne** : l'apprentissage fédéré.
6. **Les tricheurs** : repérés, puis écartés.
7. **Le blackout** : avec SunShare, puis en centralisé avec le serveur en panne.
8. **À vous** : défiez l'IA. Puis le bouton **Bilan**.

Plan B sans serveur : double-cliquez sur `demo_hors_ligne.html` (actes 1 à 7 ; l'acte 8 a besoin du serveur).

## 3. Les résultats

| | Objectif | Verdict | Preuve |
|---|---|---|---|
{% for o in objectifs %}
| {{ o.code }} | {{ o.goal }} | **{{ o.verdict }}** | {{ o.proof }} |
{% endfor %}

Les figures sont dans `docs/images/figures/`.

### L'état de chaque problème

{% set etats = {"P1": "résolu", "P2": "résolu", "P3": "résolu", "P4": "résolu en partie", "P5": "résolu", "P6": "résolu", "P7": "résolu en partie", "P8": "résolu", "P9": "mesuré et réduit", "P10": "mesuré et réduit"} %}
| | Problème | Indicateur | Sans | Avec | État |
|---|---|---|---|---|---|
{% for p in chaine %}
| {{ p.code }} | {{ p.problem }} | {{ p.indicator }}{% if p.unit %} ({{ p.unit }}){% endif %} | {{ fr(p.before, 2 if p.before < 10 else 0) }} | {{ fr(p.after, 2 if p.after < 10 and p.after > 0 else 0) }} | {{ etats[p.code] }} |
{% endfor %}

- **P4** : l'effort des foyers modestes baisse nettement dans les deux quartiers étudiés. L'inégalité (Gini de l'effort) baisse dans le quartier inégal, sans revenir au niveau d'aujourd'hui ({{ m("solidarite", "quartier_inegal", "Statu quo (C1)", "gini_effort", 2) }}). Dans celui de la démo, elle baisse à peine et l'écart n'est pas établi.
- **P7** : la politique apprise bat la meilleure règle simple dans {{ duel("batteries", "usure_batteries (ete)", "B3 Q-Learning", "B1 tarif", "cout_total_dh_j") }} en été, mais dans {{ duel("batteries", "usure_batteries (hiver)", "B3 Q-Learning", "B1 tarif", "cout_total_dh_j") }} seulement en hiver.

## 4. Où trouver quoi

| Besoin | Fichier |
|---|---|
| Comprendre l'interface, élément par élément | `docs/guide_interface.md`, en PDF `rapports/2026-12-21_guide-interface.pdf` |
| Préparer la soutenance | `docs/guide_soutenance.md` |
| Rapport « Problèmes et solutions » (20 décembre 2026) | `rapports/2026-12-20_rapport-problemes-et-solutions.pdf` |
| Rapport final (20 décembre 2026) | `rapports/2026-12-20_rapport-final.pdf` |
| Onze rapports de sprint (20 décembre 2026) | `rapports/2026-12-20_sprint-00...` à `sprint-10...` |
| Du cours au code | `docs/tracabilite_cours.md` |
| Sources et hypothèses | `docs/sources.md` |
| Décisions de conception | `docs/decisions/` |
| Avancement et reprise | `PROGRESS.md` |

## 5. Ce que vous devez faire

1. **Lire `docs/guide_interface.md` puis `docs/guide_soutenance.md`**, puis jouer les huit actes une fois en entier avec `make demo`.
2. **Enregistrer une vidéo de secours** de la démo (touches Windows + Alt + R), environ 10 minutes.
3. **Copier `demo_hors_ligne.html` sur une clé USB** : ce fichier n'est pas dans git.
4. **Relire les hypothèses** de `docs/sources.md` : l'enseignant peut vous interroger dessus.
5. **Publier le dépôt si l'enseignant le demande.** Rien n'a été envoyé en ligne. Commande : `git push origin main dev --tags`.

## 6. Limites

- La vente entre voisins n'est pas encore prévue par la loi marocaine.
- Les courbes de consommation ne sont pas marocaines.
- Le réseau électrique est simplifié : ni tension, ni pertes en ligne.
- Les équipements d'îlotage sont supposés installés, et leur coût n'est pas compté.
- Les rapports de sprint ont été rédigés à la clôture, et non au fil des sprints.

**Améliorations possibles** : des données réelles d'un quartier marocain, une batterie qui réapprend dans le quartier où elle vit, la confidentialité différentielle, plusieurs quartiers reliés.

## 7. Conseils

- Répétez surtout les actes 2, 3 et 7 : ce sont les plus parlants.
- Dites vous-même ce qui marche moins bien (D4 et D7) avant qu'on vous le demande.
- Ouvrez la page hors ligne dans un second onglet avant de commencer.
