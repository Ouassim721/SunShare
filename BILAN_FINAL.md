<!-- Généré par « make report » depuis rapports/src/markdown/BILAN_FINAL.md : modifier ce dernier. -->
# Bilan final de SunShare

Ouassim Derja et Badreddine Benhila, 20 décembre 2026.

Le projet est terminé : la démo, les tests, les mesures et les rapports fonctionnent. 7 objectifs sur 9 sont atteints dans tous les cas testés. Les deux autres (D4 et D7) le sont en partie, et les rapports expliquent pourquoi.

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
| D1 | Le partage augmente l'usage local du soleil | **atteint** | Soleil utilisé sur place en été : 37 % (C1) → 94 % (C6) ; en hiver : 43 → 100 %. Mieux que C1 dans 30 tirages sur 30. |
| D2 | Batteries et usages décalés aplatissent la pointe du soir | **atteint** | Pointe du soir en été : 54,4 → 1,7 kW ; en hiver : 56,3 → 14,0 kW. Pointe sur 24 h : 54,4 → 18,0 kW en été, 56,3 → 23,4 kW en hiver. |
| D3 | La coordination supprime les surcharges du transformateur | **atteint** | Soirée d'été avec beaucoup de voitures électriques, surcharge : 1,13 h par jour avec un partage naïf (C4), 0,00 h avec la coordination (C6). |
| D4 | La solidarité réduit les inégalités sans ruiner les producteurs | **partiellement atteint** | Quartier inégal : Gini de l'effort 0,29 → 0,17 (baisse dans 30 tirages sur 30) ; effort des foyers modestes 3,0 → 1,4 % du revenu. Quartier de la démo : Gini 0,212 → 0,199 (baisse dans 17 tirages sur 30), effort des modestes 2,8 → 1,7 %. |
| D5 | Le fédéré prédit presque aussi bien que le centralisé | **atteint** | Erreur à 24 h : 42,2 % en fédéré, 41,9 % en centralisé, 43,7 % chacun pour soi. Aucun octet de courbe ne sort des maisons. |
| D6 | La réputation neutralise les tricheurs | **atteint** | Pertes des voisins honnêtes : 32,4 → 0,0 DH par jour. |
| D7 | La politique de batterie apprise bat les règles simples | **partiellement atteint** | Été : 126,5 DH par jour contre 129,9 pour la meilleure règle (B1), gagnant dans 30 tirages sur 30. Hiver : 198,9 contre 198,0, gagnant dans 7 tirages sur 30. |
| D8 | Pendant un blackout, le pair à pair garde les charges vitales | **atteint** | Serveur central en panne : 100 % des besoins vitaux servis en pair à pair (pire tirage), 5,6 % en centralisé. |
| D9 | Les agents font mieux que des foyers gérés à la main | **atteint** | Facture moyenne : 9,93 DH par jour sans conseil, 6,82 si 60 % des conseils sont suivis, 5,04 avec les agents (humains suivant tout : 4,94). |

Les figures sont dans `docs/images/figures/`.

### L'état de chaque problème

| | Problème | Indicateur | Sans | Avec | État |
|---|---|---|---|---|---|
| P1 | Surplus solaire perdu à midi | Énergie perdue (kWh/j) | 167 | 0,53 | résolu |
| P2 | Pointe du soir | Pointe du soir (kW) | 54 | 1,65 | résolu |
| P3 | Effet rebond à 22 h | Surcharge (h/j) | 1,13 | 0 | résolu |
| P4 | Inégalité énergétique | Gini de l'effort | 0,29 | 0,17 | résolu en partie |
| P5 | Vie privée | Données brutes sorties (Ko/j) | 64 | 0 | résolu |
| P6 | Triche | Pertes des voisins (DH/j) | 32 | 0 | résolu |
| P7 | Usure des batteries | Usure (DH/j) | 37 | 34 | résolu en partie |
| P8 | Panne du réseau | Besoins vitaux servis (%) | 5,60 | 100 | résolu |
| P9 | Coût de la communication | Messages par quart d'heure | 510 | 57 | mesuré et réduit |
| P10 | Comportement humain | Facture moyenne (DH/j) | 9,93 | 5,04 | mesuré et réduit |

- **P4** : l'effort des foyers modestes baisse nettement dans les deux quartiers étudiés. L'inégalité (Gini de l'effort) baisse dans le quartier inégal, sans revenir au niveau d'aujourd'hui (0,12). Dans celui de la démo, elle baisse à peine et l'écart n'est pas établi.
- **P7** : la politique apprise bat la meilleure règle simple dans 30 tirages sur 30 en été, mais dans 7 tirages sur 30 seulement en hiver.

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
