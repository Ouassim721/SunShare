---
title: "Problèmes et solutions"
subtitle: "SunShare : dix problèmes en chaîne, chacun montré, mesuré et résolu"
date: 2026-12-20
outline: true
---
> **L'idée en une phrase.** Un système qui résout des problèmes en crée d'autres. SunShare suit cette chaîne, de P1 à P10 : chaque solution est mesurée, puis le problème qu'elle crée est traité à son tour.

Les mesures viennent de {{ chaine[0].seeds }} tirages par variante (météo et habitudes différentes) ; pour les batteries, chaque tirage dure 10 jours. Les valeurs sont des moyennes, suivies de l'écart-type quand il est utile. « {{ chaine[0].seeds }} tirages sur {{ chaine[0].seeds }} » signifie que la solution gagne à chaque fois. Les hypothèses et les sources sont dans `docs/sources.md`.

| | Problème | Indicateur | Sans | Avec |
|---|---|---|---|---|
{% for p in chaine %}
| {{ p.code }} | {{ p.problem }} | {{ p.indicator }}{% if p.unit %} ({{ p.unit }}){% endif %} | {{ fr(p.before, 2 if p.before < 10 else 0) }} | {{ fr(p.after, 2 if p.after < 10 and p.after > 0 else 0) }} |
{% endfor %}

# P1. Le surplus solaire est perdu à midi

**Le problème réel.** À midi, une maison équipée de panneaux produit plus qu'elle ne consomme. La loi marocaine 82-21, en vigueur depuis juin 2026, limite la vente de l'excédent à 20 % de la production annuelle ([Médias24](https://medias24.com/2026/03/18/electricite-apres-trois-ans-dattente-le-maroc-debloque-enfin-lautoproduction-1645705/)). Le reste est perdu, pendant que le voisin achète son électricité au réseau.

**Dans la simulation.** Dans la situation actuelle (C1), {{ v("configurations", ETE, "C1", "energie_perdue_kwh") }} kWh sont perdus par jour d'été. Seuls {{ m("configurations", ETE, "C1", "autoconsommation_pct") }} % du soleil servent au quartier.

![Acte 1, 13 h : le compteur « Soleil perdu » monte](docs/images/acte1.png "88%")

**Notre solution.** Un marché entre voisins, à chaque quart d'heure. Les maisons déposent leurs offres sur un carnet commun, et un prix d'équilibre unique est calculé (`market/double_auction.py`, `clear_double_auction`). C'est la notion de **tableau noir** du cours SMA : les agents communiquent par un espace partagé. Les batteries gardent ce que personne n'achète.

**Le résultat.** Avec SunShare complet (C6), {{ m("configurations", ETE, "C6", "autoconsommation_pct") }} % du soleil est utilisé sur place, et l'énergie perdue tombe à {{ m("configurations", ETE, "C6", "energie_perdue_kwh", 1) }} kWh par jour.

![Part du soleil utilisée dans le quartier, par configuration](docs/images/figures/d1_autoconsommation.png "92%")

**Ce que cela crée.** Le marché ne vend que du soleil présent. Le soir, il n'y a plus rien à échanger : c'est P2.

**Limites.** La loi ne prévoit pas encore la vente entre voisins : c'est une hypothèse du projet. En hiver, le surplus est faible et le gain vient surtout des batteries.

# P2. La pointe du soir

**Le problème réel.** Quand le soleil se couche, tout le monde rentre, cuisine et allume la climatisation. La demande forme une bosse, le « cou » de la courbe du canard. C'est l'heure où l'électricité coûte le plus cher à produire.

**Dans la simulation.** Entre 18 h et 22 h, le quartier C1 atteint {{ v("configurations", ETE, "C1", "pointe_soir_kw", 1) }} kW en été et {{ v("configurations", HIVER, "C1", "pointe_soir_kw", 1) }} kW en hiver.

**Notre solution.** Deux leviers. Les batteries rendent le soir l'énergie de midi (`coordination/storage_policies.py`). Les appareils flexibles (chauffe-eau, lave-linge, voiture) se placent aux heures les moins chères, dans une fenêtre de confort choisie par l'habitant (`coordination/demand_response.py`, `plan_tasks`). C'est la partie **cognitive** de l'agent hybride du cours : des croyances (prévisions), un but (la facture), un plan.

**Le résultat.** La pointe du soir passe à {{ v("configurations", ETE, "C6", "pointe_soir_kw", 1) }} kW en été et à {{ v("configurations", HIVER, "C6", "pointe_soir_kw", 1) }} kW en hiver. C6 fait mieux que C1 dans {{ duel("configurations", ETE, "C6", "C1", "pointe_soir_kw") }} en été, et dans {{ duel("configurations", HIVER, "C6", "C1", "pointe_soir_kw") }} en hiver.

**Et sur 24 heures ?** Regarder seulement le soir serait flatteur : dans la version 1, la pointe s'était déplacée juste après 22 h. Sans lissage, elle atteint {{ m("lissage", ETE, "C6 sans lissage", "pointe_jour_kw", 1) }} kW en été et {{ m("lissage", HIVER, "C6 sans lissage", "pointe_jour_kw", 1) }} kW en hiver. Avec le lissage de la nuit (voir P3), elle descend à {{ m("lissage", ETE, "C6", "pointe_jour_kw", 1) }} et {{ m("lissage", HIVER, "C6", "pointe_jour_kw", 1) }} kW, contre {{ m("configurations", ETE, "C1", "pointe_jour_kw", 1) }} et {{ m("configurations", HIVER, "C1", "pointe_jour_kw", 1) }} aujourd'hui.

![La courbe du canard, moyenne des journées d'été](docs/images/figures/d2_canard.png "80%")

**Ce que cela crée.** Toutes les maisons lisent le même tarif. Elles attendent donc toutes 22 h, l'heure creuse : c'est P3.

**Limites.** En hiver, les batteries ne sont pas pleines le soir. La pointe baisse, mais ne disparaît pas.

# P3. L'effet rebond de 22 h

**Le problème réel.** Un signal de prix identique pour tous synchronise les comportements. Chacun fait le bon choix pour soi, et l'ensemble crée une nouvelle pointe. Le transformateur du quartier n'est pas fait pour cela.

**Dans la simulation.** Un jour d'été moyen, la surcharge passe de {{ m("configurations", ETE, "C1", "surcharge_h", 2) }} h aujourd'hui (C1) à {{ m("configurations", ETE, "C4", "surcharge_h", 2) }} h avec un partage sans coordination (C4) : c'est bien notre solution qui la crée. Pour un test plus dur, nous ajoutons des voitures électriques : la capacité de 63 kW est alors dépassée {{ m("effet_rebond", "effet_rebond_22h", "C1", "surcharge_h", 2) }} h en C1 et {{ v("effet_rebond", "effet_rebond_22h", "C4", "surcharge_h", 2) }} h en C4.

![Acte 2, 22 h : voitures et batteries se branchent ensemble](docs/images/acte2_rebond.png "88%")

**Notre solution.** Elle a deux étages. D'abord, les maisons **se coordonnent** : chaque matin, l'agent transformateur publie le bilan prévu du quartier, et chacune place ses appareils aux heures où la rue a du soleil en trop (`coordination/demand_response.py`, `expected_cost`). Ensuite, le transformateur prévoit sa charge trois heures à l'avance et lance un **appel d'offres** si elle approche de la limite : c'est un **Contract Net**, une forme classique de la négociation un-à-plusieurs du cours (`communication/protocols/flexibility_cfp.py`, `run_flexibility_round`). Les maisons proposent de décaler une recharge contre un petit dédommagement ; les moins chères sont retenues, puis chacune reçoit un créneau où il reste de la place (`coordination/charging_slots.py`, `allocate_slot`).

**Le résultat.** La surcharge tombe à {{ m("effet_rebond", "effet_rebond_22h", "C6", "surcharge_h", 2) }} h sur tous les tirages. Sans coordination ni appel d'offres, le même quartier reste en surcharge {{ m("effet_rebond", "effet_rebond_22h", "C5 sans CFP", "surcharge_h", 2) }} h par jour. **Attention à la lecture** : cette variante, « C5 sans CFP », retire l'appel d'offres *et* la planification coordonnée. En ne coupant que l'appel d'offres, la surcharge reste nulle avec notre transformateur de 63 kW : la planification suffit, et l'appel d'offres apporte une marge de sécurité. Il devient nécessaire avec un transformateur plus petit (mesure dans le « rapport expliqué », chapitre 6). Coût de l'opération : {{ m("effet_rebond", "effet_rebond_22h", "C6", "flexibilite_dh", 2) }} DH de dédommagement par jour pour {{ m("effet_rebond", "effet_rebond_22h", "C6", "flexibilite_kwh", 1) }} kWh déplacés, payés par le gestionnaire du réseau (hypothèse).

**Le lissage de la nuit.** Après 22 h, toutes les heures coûtent le même prix, et chacun prenait la première. Dans C6, une maison qui hésite entre plusieurs heures de même prix les propose toutes au transformateur, qui répond par les moins chargées (`coordination/charging_slots.py`, `smooth_slot`). Elle ne paie pas plus cher, donc personne n'est dédommagé. C6 bat C5 sur la pointe de 24 h dans {{ duel("lissage", ETE, "C6", "C5", "pointe_jour_kw") }} en été et dans {{ duel("lissage", HIVER, "C6", "C5", "pointe_jour_kw") }} en hiver.

![Acte 3 : l'appel d'offres du transformateur et les réponses des maisons](docs/images/acte3.png "88%")

![L'effet rebond, avec et sans coordination](docs/images/figures/d3_rebond.png "100%")

**Ce que cela crée.** Le quartier va mieux, mais le marché profite surtout à ceux qui ont des panneaux et des batteries : c'est P4.

**Limites.** Le lissage dépend de l'agent transformateur : s'il tombe avant 7 h, il faut le remplacer, sinon la pointe de 22 h revient (voir P8). Et le réseau est simplifié : on suit une puissance totale, sans tension ni pertes en ligne.

# P4. L'inégalité énergétique

**Le problème réel.** Les foyers modestes ont rarement des panneaux, car l'investissement est trop lourd. Un marché du soleil peut donc creuser l'écart.

**Dans la simulation.** Nous mesurons le **taux d'effort** : la part du revenu dépensée en électricité. L'indice de Gini de cet effort vaut 0 si toutes les catégories font le même. Dans le quartier inégal, il vaut {{ m("solidarite", "quartier_inegal", "Statu quo (C1)", "gini_effort", 2) }} aujourd'hui et monte à {{ m("solidarite", "quartier_inegal", "Sans solidarité", "gini_effort", 2) }} avec le marché seul. Tout le monde paie moins, mais les plus aisés gagnent beaucoup plus. **C'est la preuve qu'une bonne solution peut créer une injustice.**

**Notre solution.** Trois mécanismes, qui passent avant le marché (`solidarity/desk.py`, `SolidarityDesk.run_round`) :

- un **prix social** : 30 % du surplus est réservé, à 0,30 DH/kWh, aux foyers aidés ;
- un **don** volontaire : 50 % du surplus des maisons qui l'acceptent ;
- une **batterie commune**, qui sert d'abord les foyers modestes le soir.

**Qui est aidé ?** Plus de liste fixe : tout foyer qui dépense plus de 1,5 % de son revenu en électricité, au prorata de son effort et de sa tranche de revenu (`solidarity/targeting.py`). Il utilise d'abord sa propre batterie. Il calcule son effort chez lui et n'envoie qu'un pourcentage arrondi et sa tranche, jamais son revenu.

C'est la **négociation coopérative** du cours, à côté de la négociation compétitive du marché.

![Acte 4, 13 h : les flux violets de la solidarité](docs/images/acte4_dons.png "88%")

**Le résultat.** L'effort des foyers modestes passe de {{ m("solidarite", "quartier_inegal", "Sans solidarité", "effort_modeste_pct", 1) }} % à {{ m("solidarite", "quartier_inegal", "Les trois (C6)", "effort_modeste_pct", 1) }} % de leur revenu. Il était de {{ m("solidarite", "quartier_inegal", "Statu quo (C1)", "effort_modeste_pct", 1) }} % au départ. Le Gini redescend à {{ m("solidarite", "quartier_inegal", "Les trois (C6)", "gini_effort", 2) }}. Les producteurs ne sont pas ruinés : ils paient en moyenne {{ m("solidarite", "quartier_inegal", "Les trois (C6)", "facture_producteurs_dh_j", 1) }} DH par jour, contre {{ m("solidarite", "quartier_inegal", "Statu quo (C1)", "facture_producteurs_dh_j", 1) }} aujourd'hui.

![Effort par catégorie de revenu et indice de Gini](docs/images/figures/d4_equite.png "100%")

**Ce que cela crée.** Pour partager justement, il faut prévoir les besoins de chacun. Or une courbe de consommation est une donnée intime : c'est P5.

**Limites, à dire franchement.**

- Le Gini ne revient pas à son niveau de départ. Après solidarité, ce sont les foyers **moyens** qui font le plus gros effort, à cause de leurs voitures électriques et de leur climatisation.
- La solidarité n'est pas gratuite : le quartier paie {{ fr(m_brut("solidarite", "quartier_inegal", "Les trois (C6)", "cout_total_dh_j") - m_brut("solidarite", "quartier_inegal", "Sans solidarité", "cout_total_dh_j"), 1) }} DH de plus par jour, et {{ fr(m_brut("solidarite", "histoire_soutenance", "Les trois (C6)", "cout_total_dh_j") - m_brut("solidarite", "histoire_soutenance", "Sans solidarité", "cout_total_dh_j"), 1) }} dans celui de la démo.
- Dans le quartier de la démo, où ces foyers sont nombreux, le Gini passe seulement de {{ m("solidarite", "histoire_soutenance", "Sans solidarité", "gini_effort", 2) }} à {{ m("solidarite", "histoire_soutenance", "Les trois (C6)", "gini_effort", 2) }}, alors que l'effort des modestes baisse de {{ m("solidarite", "histoire_soutenance", "Sans solidarité", "effort_modeste_pct", 1) }} à {{ m("solidarite", "histoire_soutenance", "Les trois (C6)", "effort_modeste_pct", 1) }} %. Il baisse dans {{ duel("solidarite", "histoire_soutenance", "Les trois (C6)", "Sans solidarité", "gini_effort") }} : l'écart n'est pas établi. L'ancienne liste fixe, elle, le faisait monter ({{ m("solidarite", "histoire_soutenance", "Liste fixe (version 1)", "gini_effort", 2) }}). L'acte 4 de la démo utilise donc un autre quartier, et nous le disons.
- Il y a un arbitrage : aider aussi les foyers moyens laisse un peu moins aux modestes de ce quartier ({{ m("solidarite", "histoire_soutenance", "Liste fixe (version 1)", "effort_modeste_pct", 1) }} % d'effort avec l'ancienne liste). Un indice unique ne suffit pas à juger l'équité.

# P5. La vie privée

**Le problème réel.** Une courbe de consommation au quart d'heure montre quand on dort, quand on part, quand on reçoit. Un système central a besoin de toutes ces courbes.

**Dans la simulation.** L'agrégateur central (C3) collecte {{ m("previsions", "donnees_privees", "Centralisé (C3)", "donnees_brutes_ko") }} Ko de données brutes par jour pour 28 bâtiments.

**Notre solution.** L'**apprentissage fédéré**, avec l'architecture **Parameter Server** du cours. Chaque maison apprend chez elle et n'envoie que les paramètres de son modèle ; le serveur en fait la moyenne pondérée (`learning/federated/parameter_server.py`, `federated_average`). Nous avons réalisé les deux modes du cours : synchrone et asynchrone.

**Le résultat.** Sur {{ confidentialite.maisons }} maisons, l'erreur de prévision à 24 h est de {{ fr(previsions.loc["Réseau fédéré (synchrone)", "mae_24h_pct"], 1) }} % en fédéré, contre {{ fr(previsions.loc["Réseau centralisé", "mae_24h_pct"], 1) }} % en centralisé et {{ fr(previsions.loc["Réseau local", "mae_24h_pct"], 1) }} % si chaque maison apprend seule. Aucun octet de courbe ne sort, contre {{ fr(confidentialite.octets_bruts_centralise / 1024) }} Ko en centralisé.

![Erreur de prévision et convergence](docs/images/figures/d5_federe.png "100%")

**Ce que cela crée.** Si personne ne montre ses données, comment vérifier ce que chacun promet ? C'est P6.

**Limites.**

- L'erreur reste élevée (plus de 40 %) : la consommation d'**un seul** foyer est très irrégulière. C'est vrai pour toutes les méthodes.
- Une meilleure prévision change peu la facture du quartier : {{ m("previsions", "donnees_privees", "Naïve", "facture_moyenne_dh_j", 2) }} DH par jour avec la méthode naïve, {{ m("previsions", "donnees_privees", "Fédérée", "facture_moyenne_dh_j", 2) }} en fédéré, {{ m("previsions", "donnees_privees", "Parfaite", "facture_moyenne_dh_j", 2) }} avec une prévision parfaite. Le marché corrige les erreurs chaque quart d'heure. L'intérêt du fédéré est donc la vie privée, pas l'économie.
- Les ordres du marché parlent aussi. Un foyer sans panneaux ni batterie demande à chaque pas exactement ce qu'il consomme : le carnet d'ordres et le guichet solidaire pourraient reconstituer sa courbe. L'indicateur « données brutes » ne compte pas ces ordres.
- Des paramètres peuvent laisser filtrer un peu d'information. La confidentialité différentielle serait l'étape suivante.

# P6. Les tricheurs

**Le problème réel.** Un agent peut promettre de l'énergie qu'il ne livre pas, ou annoncer un faux surplus pour faire baisser les prix. Dans un système ouvert, quelqu'un essaiera.

**Dans la simulation.** Trois maisons trichent dès 9 h. Sans défense, leurs voisins perdent {{ v("triche", "tricheurs", "Sans réputation", "pertes_triche_dh_j", 1) }} DH par jour.

![Acte 6 : les maisons rouges promettent sans livrer](docs/images/acte6.png "88%")

**Notre solution.** Un vendeur s'**engage** par un message COMMIT, notion du cours SMA. Le compteur intelligent compare ensuite promis et livré (`trust/verification.py`, `verify_deliveries`). La réputation d'un agent qui rompt son engagement chute ; sous un seuil, il est écarté pour 12 h, puis deux fois plus longtemps à chaque récidive (`trust/reputation.py`, `ReputationRegistry.update`). Les messages sont signés, pour empêcher de parler au nom d'un autre.

**Le résultat.** Les pertes tombent à {{ m("triche", "tricheurs", "Avec réputation", "pertes_triche_dh_j", 1) }} DH par jour. Les trois tricheurs sont écartés après {{ m("triche", "tricheurs", "Avec réputation", "detection_pas", 1) }} quart d'heure en moyenne, et aucune maison honnête ne l'a été.

![Pertes des voisins et usage du soleil, avec et sans réputation](docs/images/figures/d6_triche.png "96%")

**Ce que cela crée.** Le marché est sûr, donc très utilisé : les batteries achètent et vendent sans cesse. C'est P7.

**Limites.** Le quartier ne retrouve pas tout à fait son coût sans tricheur ({{ m("triche", "tricheurs", "Avec réputation", "cout_total_dh_j") }} DH par jour contre {{ m("triche", "tricheurs", "Sans tricheur", "cout_total_dh_j") }}), car les maisons écartées ne vendent plus. Et nos tricheurs sont simples. Des tricheurs qui s'entendent entre eux, ou qui trichent rarement, seraient plus difficiles à repérer.

# P7. L'usure des batteries

**Le problème réel.** Chaque cycle use la batterie. Avec un prix de 283 $/kWh ([NREL](https://atb.nrel.gov/electricity/2024/residential_battery_storage)) et 6 000 cycles (hypothèse), un kWh sorti coûte environ 0,44 DH d'usure. C'est plus de la moitié du tarif de nuit : une batterie qui travaille trop fait perdre de l'argent.

**Dans la simulation.** Avec la règle simple « charger au soleil, décharger sinon » (B0), l'usure coûte {{ v("batteries", "usure_batteries (ete)", "B0 immédiate", "usure_dh_j", 1) }} DH par jour au quartier en été.

**Notre solution.** On écrit le problème comme un **MDP** : état (niveau, heure, soleil, prix), actions (charger, décharger, vendre, attendre), récompense qui compte l'usure (`learning/rl/mdp.py`). On le résout de deux façons :

- par **programmation dynamique**, quand le modèle est connu : Value Iteration ({{ rl.iterations_valeur }} itérations) et Policy Iteration ({{ rl.iterations_politique }} itérations) trouvent la même politique ;
- par **Q-Learning**, quand il ne l'est pas : l'agent apprend en essayant, pendant {{ fr(rl.episodes) }} épisodes.

![La politique optimale et la politique apprise, pour un soleil et un prix moyens](docs/images/figures/d7_politiques.png "100%")

La politique calculée est instructive : la maison vend le matin ce qui reste dans la batterie, la remplit surtout entre 15 h et 19 h, juste avant la pointe, puis revend entre 19 h et 22 h. La nuit, elle attend.

**Le résultat.** En été, la politique apprise ramène l'usure à {{ m("batteries", "usure_batteries (ete)", "B3 Q-Learning", "usure_dh_j", 1) }} DH par jour et le coût total à {{ m("batteries", "usure_batteries (ete)", "B3 Q-Learning", "cout_total_dh_j", 1) }} DH, contre {{ m("batteries", "usure_batteries (ete)", "B0 immédiate", "cout_total_dh_j", 1) }} avec B0. Elle gagne contre B0 dans {{ duel("batteries", "usure_batteries (ete)", "B3 Q-Learning", "B0 immédiate", "cout_total_dh_j") }}, et contre la meilleure règle simple (B1) dans {{ duel("batteries", "usure_batteries (ete)", "B3 Q-Learning", "B1 tarif", "cout_total_dh_j") }}.

![Coût du quartier selon la politique de batterie](docs/images/figures/d7_batteries.png "100%")

**Ce que cela crée.** Une batterie ménagée est aussi une réserve. Mais que vaut-elle si le réseau tombe ? C'est P8.

**Limites.**

- En hiver, la règle B1 fait un peu mieux : {{ m("batteries", "usure_batteries (hiver)", "B1 tarif", "cout_total_dh_j", 1) }} DH par jour contre {{ m("batteries", "usure_batteries (hiver)", "B3 Q-Learning", "cout_total_dh_j", 1) }}. La politique apprise n'y gagne que dans {{ duel("batteries", "usure_batteries (hiver)", "B3 Q-Learning", "B1 tarif", "cout_total_dh_j") }}. La cause surprend : sans le lissage de la nuit, elle gagnerait ({{ contexte("hiver", "Sans lissage") }}). Le lissage fait baisser le coût des deux politiques, mais il profite davantage à la règle simple ; la nouvelle aide aux foyers joue dans le même sens, plus faiblement (ADR-020).
- La table est apprise pour le prix de batterie de 2024. Avec des batteries deux fois moins chères, la règle B1 gagne aussi en été.
- La table utilisée en C6 est apprise avant la simulation, sur les journées de toutes les maisons à batterie réunies. La version fédérée existe, elle est un peu moins bonne, et ce n'est pas elle qui pilote C6.
- Les écarts sont de quelques pour cent. L'apprentissage améliore le résultat, il ne le transforme pas.

# P8. La panne du réseau

**Le problème réel.** Pendant un blackout, les onduleurs solaires classiques se coupent aussi, par sécurité : c'est l'anti-îlotage ([IEEE 1547](https://www.nrel.gov/grid/ieee-standard-1547/anti-islanding)). Des maisons couvertes de panneaux restent donc dans le noir. Et un système centralisé tombe avec son serveur.

**Dans la simulation.** Le réseau tombe à 19 h pour six heures. Sans îlotage, {{ m("blackout", "blackout_soir", "C1", "vital_servi_pct") }} % des besoins vitaux (centre de santé, pompe à eau, réfrigérateurs de médicaments) sont servis en C1. Avec un agrégateur central en panne, {{ m("blackout", "blackout_soir", "C3, serveur en panne", "vital_servi_pct", 1) }} %.

![Acte 7 : le quartier en îlot garde ses charges vitales](docs/images/acte7.png "88%")

**Notre solution.** Le quartier devient un micro-réseau (`communication/protocols/islanding.py`, `run_islanding`). Les maisons demandent de l'énergie par priorité : d'abord le vital, puis l'essentiel, puis le confort. Elles s'entraident **directement**, sans serveur : c'est l'architecture **P2P** du cours.

**Le résultat.** Les besoins vitaux sont servis à {{ m("blackout", "blackout_soir", "C6, serveur en panne", "vital_servi_pct") }} %, que le serveur central fonctionne ou non. Le centralisé atteint aussi {{ m("blackout", "blackout_soir", "C3", "vital_servi_pct") }} % tant que son serveur vit : son défaut n'est pas l'efficacité, c'est le **point unique de défaillance**.

![Besoins vitaux servis pendant six heures de blackout](docs/images/figures/d8_blackout.png "80%")

**Et nos propres services communs ?** Le carnet d'ordres, l'agent transformateur et le guichet solidaire peuvent tomber aussi. Les maisons le remarquent, négocient entre voisines, puis élisent un remplaçant : algorithme de **Bully**, puis vote à la majorité (`coordination/election.py`, `run_election`). Le vote garantit un seul élu, même quand des messages se perdent. Carnet coupé à midi un jour d'été : {{ m("concurrents", ETE, "C6, carnet en panne", "cout_total_dh_j", 1) }} DH avec la relève, {{ m("concurrents", ETE, "C6, carnet en panne sans relève", "cout_total_dh_j", 1) }} sans, {{ m("concurrents", ETE, "C6", "cout_total_dh_j", 1) }} sans panne. La même panne coûte {{ m("concurrents", ETE, "C3R, serveur en panne", "cout_total_dh_j", 1) }} DH à une IA centralisée sans serveur de secours.

![La même panne à midi, en centralisé et en distribué](docs/images/figures/releve.png "100%")

**Ce que cela crée.** Sans chef, les agents doivent beaucoup se parler : {{ m("blackout", "blackout_soir", "C6", "messages_par_pas") }} messages par quart d'heure en moyenne ce jour-là, contre {{ m("configurations", ETE, "C6", "messages_par_pas") }} un jour normal. C'est P9.

**Limites.** Passer en îlot demande un matériel adapté (onduleurs formeurs de réseau, interrupteur de couplage). La simulation suppose qu'il est installé. Pour élire un remplaçant, il faut joindre plus de la moitié des maisons.

# P9. Le coût de la communication

**Le problème réel.** Plus un système est décentralisé, plus il échange de messages. Cela coûte du réseau et du temps.

**Dans la simulation.** Nous avons réalisé cinq marchés sur le même quartier, et compté.

{{ table("marches", ETE, [("Messages par quart d'heure", "messages_par_pas", 0), ("Soleil utilisé (%)", "autoconsommation_pct", 0), ("Données privées (Ko/j)", "donnees_brutes_ko", 0)]) }}

**Notre solution.** Le carnet d'ordres commun : chaque maison écrit une fois et lit une fois. Il demande environ {{ fr(chaine[8].before / chaine[8].after) }} fois moins de messages que la négociation bilatérale entre voisins.

![Performance et communication des cinq architectures](docs/images/figures/p9_marches.png "78%")

**Et si des messages se perdent ?** Le quartier continue. Avec 5 % de pertes, le coût passe de {{ m("pannes_reseau_messages", ETE, "0 % perdus", "cout_total_dh_j") }} à {{ m("pannes_reseau_messages", ETE, "5 % perdus", "cout_total_dh_j") }} DH par jour ; avec 20 %, à {{ m("pannes_reseau_messages", ETE, "20 % perdus", "cout_total_dh_j") }} DH. Le confort reste à {{ m("pannes_reseau_messages", ETE, "20 % perdus", "confort_respecte_pct") }} % : un message perdu annule un échange, jamais un service. Avec un accusé de réception et trois relances au plus, le coût revient à {{ m("pannes_reseau_messages", ETE, "20 % perdus, relance", "cout_total_dh_j") }} DH avec 20 % de pertes, pour {{ m("pannes_reseau_messages", ETE, "20 % perdus, relance", "messages_relances") }} relances et {{ m("pannes_reseau_messages", ETE, "20 % perdus, relance", "accuses_reception") }} accusés par jour, en plus des {{ m("pannes_reseau_messages", ETE, "20 % perdus, relance", "messages") }} messages.

**Limites.** Le carnet commun doit rester accessible : s'il tombe, les maisons doivent élire un nouvel hôte (voir P8). Le consensus par bavardage (gossip) s'en passe, mais il est le plus bavard de tous.

# P10. Le comportement humain

**Le problème réel.** Un conseil n'est utile que s'il est suivi. Les habitants oublient, sont fatigués ou n'ont pas envie.

**Dans la simulation.** Les mêmes foyers, gérés à la main, reçoivent les mêmes conseils que les agents et en suivent une partie, avec une heure de retard.

![Facture et pointe du soir selon la part de conseils suivis](docs/images/figures/d9_humains.png "96%")

**Notre solution.** L'agent agit à la place de l'habitant, dans les limites que celui-ci fixe : eau chaude à 19 h, voiture chargée à 7 h, appareils jamais pilotés s'il refuse. Chaque maison explique sa décision en une phrase (`agents/house.py`, `HouseAgent.explain`).

**Le résultat.** La facture moyenne passe de {{ m("humains", "adhesion_humaine", "Humains 0 %", "facture_moyenne_dh_j", 2) }} DH par jour sans conseil suivi à {{ m("humains", "adhesion_humaine", "Agents", "facture_moyenne_dh_j", 2) }} avec les agents, et le confort demandé est respecté à {{ m("humains", "adhesion_humaine", "Agents", "confort_respecte_pct") }} %. Un humain qui suivrait **tous** les conseils ferait aussi bien ({{ m("humains", "adhesion_humaine", "Humains 100 %", "facture_moyenne_dh_j", 2) }} DH). L'agent ne décide pas mieux qu'un humain parfait ; il est simplement régulier, et il n'oublie rien.

**Limites.** Nos humains sont un modèle (retard, oubli, habitudes). Le mode « Défiez l'IA » permet de comparer avec une vraie personne.

# La chaîne complète

```typst
#let fleche = align(center, text(13pt, fill: rgb("#666666"))[→])
#block(breakable: false)[
#grid(columns: (1fr, 14pt, 1fr, 14pt, 1fr), row-gutter: 9pt, align: horizon,
  etape("P1", "Surplus perdu", "Marché entre voisins"), fleche,
  etape("P2", "Pointe du soir", "Batteries, usages décalés"), fleche,
  etape("P3", "Effet rebond", "Appel d’offres, créneaux"),
  etape("P4", "Inégalité", "Dons, prix social, batterie commune"), fleche,
  etape("P5", "Vie privée", "Apprentissage fédéré"), fleche,
  etape("P6", "Triche", "Engagements et réputation"),
  etape("P7", "Usure", "MDP, Q-Learning"), fleche,
  etape("P8", "Blackout", "Îlotage en pair à pair"), fleche,
  etape("P9", "Messages", "Carnet d’ordres commun"),
)
#v(3pt)
#etape("P10", "Comportement humain", "traverse toute la chaîne : confort garanti, explications, l’habitant garde la main")
]
```

# Ce que nous en retenons

**Un système qui résout des problèmes en crée d'autres.** Nous en tirons trois habitudes de travail.

1. **Mesurer après chaque solution, et pas seulement ce qu'elle améliore.** Le marché seul semblait parfait tant qu'on ne regardait que l'énergie perdue. C'est l'indice d'équité qui a montré son défaut.
2. **Garder une référence simple.** Sans la règle B1, nous aurions cru que le Q-Learning gagne partout. Sans le centralisé, nous aurions cru que le pair à pair est le plus efficace : il ne l'est pas, il est plus robuste et plus discret.
3. **Publier aussi ce qui ne marche pas.** Le Gini qui ne baisse presque pas dans le quartier de la démo, la prévision qui change peu la facture et l'hiver où la règle simple suffit font partie du résultat.
