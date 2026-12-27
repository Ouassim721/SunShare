# Sources et hypothèses

Règle du projet : un chiffre réel a une source ; sinon il est marqué **[HYP]** (hypothèse de simulation) dans `configs/`. Les liens ont été consultés en décembre 2026.

## Cadre marocain

| Fait utilisé | Valeur | Source |
|---|---|---|
| Loi 82-21 sur l'autoproduction (dahir 1-23-21 du 10 février 2023) ; décret n° 2-25-100 au Bulletin officiel n° 7489 du 9 mars 2026 ; en vigueur le 9 juin 2026 | plafond de vente de l'excédent : **20 %** de la production annuelle | [Médias24](https://medias24.com/2026/03/18/electricite-apres-trois-ans-dattente-le-maroc-debloque-enfin-lautoproduction-1645705/), [Fidal](https://www.fidal.com/actualites/autoproduction-denergie-electrique-au-maroc-ce-que-change-la-publication-simultanee-du), [Solar Perspective](https://solarperspective.com/maroc-loi-82-21-en-vigueur-9-juin-2026/) |
| Prix de rachat de l'excédent, décision ANRE n° 04/26 (mars 2026 à février 2027) | **0,21 DH/kWh** en pointe, **0,18** hors pointe, pour la moyenne, haute et très haute tension | [TelQuel](https://telquel.ma/instant-t/2026/02/20/lanre-fixe-le-tarif-de-lexcedent-de-lenergie-electrique_1976120/), [Hespress](https://fr.hespress.com/463246-lanre-fixe-le-tarif-de-lexcedent-de-lenergie-electrique.html) |
| Tarif domestique ONEE par tranche (TTC) | 0,9010 DH/kWh jusqu'à 100 kWh par mois ; **1,0732** de 101 à 200 ; 1,1676 de 201 à 300 ; 1,3817 de 301 à 500 ; 1,5958 au-delà | [ONEE](https://www.one.org.ma/FR/pages/interne.asp?esp=1&id1=3&id2=113&t2=1), [Kherba](https://kherba.com/tarifs) |
| Rapport entre heures creuses, pleines et de pointe (moyenne tension) | 0,74 / 1,01 / 1,42 DH/kWh | [Challenge](https://www.challenge.ma/le-vrai-cout-de-lelectricite-au-maroc-321054/) |
| Petits consommateurs | 80 % des clients de l'ONEE consomment 150 kWh par mois ou moins (2018) | [Médias24](https://medias24.com/2018/05/25/factures-onee-rabbah-persiste-et-signe/) |
| Pointe du soir liée à la climatisation | record de consommation un soir de canicule | [SNRT News](https://snrtnews.com/fr/article/vague-de-chaleur-pic-de-consommation-delectricite-le-30-juin-en-raison-des-climatiseurs) |
| Critiques du plafond de 20 % | demande d'assouplissement | [Greenpeace MENA](https://www.greenpeace.org/mena/fr/transition-energetique-juste-au-maroc-reformer-la-loi-82-21-pour-accelerer-le-renouvelable/), [Bladi](https://www.bladi.net/123783) |
| Intensité carbone de l'électricité marocaine | environ **565 gCO₂eq/kWh** (2025) | [LowCarbonPower](https://lowcarbonpower.org/region/Morocco) |

## Technique

| Fait utilisé | Valeur | Source |
|---|---|---|
| Batterie résidentielle : prix du pack | 283 $/kWh, système type 5 kW / 12,5 kWh | [NREL ATB 2024](https://atb.nrel.gov/electricity/2024/residential_battery_storage) |
| Rendement aller-retour | 85 % | [NREL ATB 2025](https://atb.nlr.gov/electricity/2025/residential_battery_storage) |
| Un onduleur raccordé au réseau se coupe pendant une panne | anti-îlotage, norme IEEE 1547 | [NREL](https://www.nrel.gov/grid/ieee-standard-1547/anti-islanding) |
| Moyenne fédérée (FedAvg) | algorithme | McMahan et al., *Communication-Efficient Learning of Deep Networks from Decentralized Data*, AISTATS 2017 |

## Données

| Donnée | Origine | Traitement |
|---|---|---|
| Météo et rayonnement de Safi (32,30° N, 9,24° O) | PVGIS 5.3, année type (SARAH-3 et ERA5), Centre commun de recherche de la Commission européenne | heure UTC convertie en heure légale, production calculée avec pvlib (PVWatts) |
| Consommation des foyers | UCI, *Individual Household Electric Power Consumption* (jeu n° 235), un foyer français, 2006-2010 | journées réelles au pas de 15 min, mises à l'échelle et décalées par foyer ; climatisation ajoutée selon la température de Safi |
| Vrais foyers pour l'étude du fédéré (A16) | *Low Carbon London smart meter data (refactored)*, S. Tindemans, 4TU.ResearchData, 2023, doi:10.4121/fbbe775b-48d8-469f-a39b-b64488bfd6fd, d'après *SmartMeter Energy Consumption Data in London Households*, UK Power Networks, London Datastore. Licence CC BY 4.0 | 4 443 foyers à tarif fixe, 2013, pas de 30 min. Foyers écartés : plus de 1 % de mesures manquantes, plus de 20 % de zéros, ou consommation invraisemblable. Versionnés sans identifiant : journées moyennes, et 31 jours de 115 foyers. N'alimente pas le simulateur |

**Limite importante** : aucune courbe de charge marocaine publique n'a été trouvée. La forme des journées vient d'un foyer français ; seul le niveau de consommation est adapté.

## Principales hypothèses de simulation [HYP]

- **Échange entre voisins.** La loi 82-21 ne prévoit pas la vente directe entre voisins. SunShare suppose un cadre d'autoconsommation collective. C'est une hypothèse réglementaire, pas une réalité de 2026.
- **Rachat en basse tension.** L'ANRE n'a pas publié de tarif pour la basse tension ; on applique celui de la moyenne tension.
- **Tarif horaire domestique.** Le tarif résidentiel marocain n'est pas horaire par défaut. On applique au tarif domestique les rapports de prix de la moyenne tension, identiques pour **toutes** les configurations.
- **Transformateur** de 63 kW pour une trentaine de bâtiments ; batterie commune de 60 kWh / 24 kW.
- **Batterie** : 6 000 cycles, soit 0,44 DH d'usure par kWh sorti (283 × 9,3 / 6 000).
- **Foyers** : 40 % modestes (4 000 DH par mois), 35 % moyens (10 000), 25 % aisés (25 000) ; taux d'équipement plus élevé chez les plus aisés.
- **Solidarité** : prix social de 0,30 DH/kWh, 15 % du surplus au prix social, 10 % en don volontaire.
- **Flexibilité** : dédommagement de 0,05 DH/kWh déplacé, plus 0,01 par heure que dure la plage surchargée, le tout multiplié par la patience du foyer (0,5 à 1,5). Il est payé par le gestionnaire du réseau, qui évite ainsi une surcharge.
- **Dimensionnement** : 10 000 DH par kWc installé sur 25 ans, batterie sur 15 ans.

Toutes ces valeurs se changent dans `configs/` sans toucher au code.

## Heure légale et compteurs

| Fait utilisé | Source |
|---|---|
| Ramadan 2026 : le Maroc, alors à GMT+1, est passé à GMT du 15 février au 22 mars | [Médias24](https://medias24.com/2026/02/10/le-maroc-passe-a-lheure-gmt-ce-dimanche-15-fevrier-1625665/), [Le Matin](https://lematin.ma/nation/le-maroc-repasse-a-gmt-1-le-dimanche-22-mars/334680) |
| Depuis le 20 septembre 2026, le Maroc est à GMT toute l'année (décret n° 2.26.530, Bulletin officiel n° 7521 du 29 juin 2026) | [Hespress](https://fr.hespress.com/480202-maroc-le-retour-a-lheure-gmt-officiellement-acte-a-partir-du-20-septembre.html), [Bladi](https://www.bladi.net/123861) |
| Un compteur de classe B a une précision d'environ 1 % (norme EN 50470-3) ; utilisé comme écart-type d'une lecture dans l'étude des tricheurs, ce qui est prudent | [Schneider Electric](https://www.se.com/ie/en/faqs/FA274619/) |

**Le projet simule GMT+1**, l'heure en vigueur quand il a été conçu. L'effet du passage à GMT est mesuré et publié (ADR-035 ; espace Concepts, page Ramadan).

Les habitudes du Ramadan sont des hypothèses **[HYP]** : aucune mesure publique marocaine n'a été trouvée.

## Emploi

| Fait utilisé | Source |
|---|---|
| Environ 7,2 millions d'emplois dans le solaire photovoltaïque en 2024 (IRENA et OIT, *Renewable Energy and Jobs, Annual Review 2025*) | [pv magazine](https://www.pv-magazine.com/2026/01/14/solar-accounted-for-7-24-million-jobs-in-2024/), [OIT](https://www.ilo.org/publications/renewable-energy-and-jobs-annual-review-2025) |
| Le solaire de toiture demande plus de travail que les grandes centrales | [PV Tech](https://www.pv-tech.org/solar-dominated-renewables-workforce-in-2024-irena/) |

Aucun prix public fiable n'a été trouvé pour le renforcement d'un transformateur de quartier au Maroc. Le gain n'est donc pas chiffré.
