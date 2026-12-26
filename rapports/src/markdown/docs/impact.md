# Impact : économie, emploi, climat, éthique

Les chiffres viennent de la campagne de simulation ({{ chaine[0].seeds }} tirages). Ce sont des ordres de grandeur, pas des promesses : voir les hypothèses dans [sources.md](sources.md).

## Ce que gagne chaque foyer

Facture moyenne, en DH par jour :

| Catégorie | Été, aujourd'hui (C1) | Été, SunShare (C6) | Hiver, aujourd'hui (C1) | Hiver, SunShare (C6) |
|---|---|---|---|---|
{% for nom, cle in [("Foyers modestes", "modeste"), ("Foyers moyens", "moyen"), ("Foyers aisés", "aise")] %}
| {{ nom }} | {{ m("configurations", ETE, "C1", "facture_" ~ cle ~ "_dh_j", 2) }} | {{ m("configurations", ETE, "C6", "facture_" ~ cle ~ "_dh_j", 2) }} | {{ m("configurations", HIVER, "C1", "facture_" ~ cle ~ "_dh_j", 2) }} | {{ m("configurations", HIVER, "C6", "facture_" ~ cle ~ "_dh_j", 2) }} |
{% endfor %}

Les foyers aisés gagnent plus en dirhams, car ils possèdent les panneaux. Les foyers modestes gagnent plus en proportion de leur revenu : {{ m("configurations", ETE, "C1", "effort_modeste_pct", 1) }} % dépensés en électricité en été aujourd'hui, {{ m("configurations", ETE, "C6", "effort_modeste_pct", 1) }} % avec SunShare.

Ces factures ne comptent pas l'achat des panneaux et des batteries. Le [rapport final](../rapports) présente un coût complet, équipements compris.

## L'énergie qui n'est plus perdue

Un jour d'été, {{ m("configurations", ETE, "C1", "energie_perdue_kwh") }} kWh de soleil sont perdus aujourd'hui, et {{ m("configurations", ETE, "C6", "energie_perdue_kwh", 1) }} avec SunShare. Au tarif domestique de 1,07 DH/kWh, ce soleil perdu vaut environ {{ fr(m_brut("configurations", ETE, "C1", "energie_perdue_kwh") * 1.0732) }} DH par jour pour 28 bâtiments.

## Le réseau

La surcharge du transformateur disparaît. Son remplacement peut donc attendre, alors que les voitures électriques se multiplient. Nous n'avons trouvé aucun prix public fiable pour ce renforcement au Maroc : le gain est réel, mais nous ne le chiffrons pas.

## Le climat

| | Aujourd'hui (C1) | SunShare (C6) |
|---|---|---|
| CO₂ du quartier, jour d'été (kg) | {{ m("configurations", ETE, "C1", "co2_kg_j") }} | {{ m("configurations", ETE, "C6", "co2_kg_j") }} |
| CO₂ du quartier, jour d'hiver (kg) | {{ m("configurations", HIVER, "C1", "co2_kg_j") }} | {{ m("configurations", HIVER, "C6", "co2_kg_j") }} |

Calcul avec l'intensité moyenne du réseau marocain (565 g par kWh). Le gain réel est sans doute plus fort le soir, quand les centrales les plus polluantes démarrent ; nous n'avons pas de donnée horaire pour le prouver.

## L'emploi

Le solaire est le premier employeur des énergies renouvelables : environ 7,2 millions d'emplois dans le monde en 2024 ([IRENA et OIT, 2025](https://www.pv-magazine.com/2026/01/14/solar-accounted-for-7-24-million-jobs-in-2024/)). Le solaire de toiture demande plus de travail que les grandes centrales ([PV Tech](https://www.pv-tech.org/solar-dominated-renewables-workforce-in-2024-irena/)). Nous n'avons pas de chiffre propre au Maroc.

| Métier | Ce qui change |
|---|---|
| Installateur et technicien solaire | plus de demande, dans chaque ville |
| Animateur de communauté énergétique | métier nouveau : règles du quartier, médiation, aide aux foyers modestes |
| Opérateur du réseau de distribution | se forme à la flexibilité et aux données |
| Conseiller et facturier | passe de la facture à l'accompagnement |

Un agent logiciel ne remplace personne ici : aucun humain ne règle aujourd'hui une batterie tous les quarts d'heure.

## L'éthique

- **Consentement.** L'habitant choisit ce que l'agent peut piloter. Une maison qui refuse répond simplement REFUSE.
- **Vie privée.** Les courbes de consommation ne sont jamais envoyées. Mais les ordres du marché en disent long : un foyer sans panneaux ni batterie y demande exactement ce qu'il consomme. Il faudrait regrouper ou chiffrer ces ordres. Le transformateur ne voit que des puissances totales et des créneaux d'appareils.
- **Équité.** Les règles de solidarité sont écrites dans un fichier lisible, et leur effet est affiché en direct.
- **Explication.** Chaque maison dit en une phrase ce qu'elle fait et pourquoi.
- **Sécurité.** Pendant une crise, les besoins vitaux passent toujours en premier.

## Ce qui peut mal tourner

- Un quartier sans foyers aisés a peu de panneaux, donc peu de soleil à partager.
- Une exclusion automatique peut toucher une maison honnête dont le compteur est en panne : il faut un recours humain.
- Si les règles de solidarité sont fixées sans les habitants, elles seront rejetées.
