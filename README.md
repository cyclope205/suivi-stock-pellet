# Suivi Stock Pellet

[![HACS: Default](https://img.shields.io/badge/HACS-Default-orange.svg)](https://github.com/hacs/integration)
[![Release](https://img.shields.io/github/v/release/cyclope205/suivi-stock-pellet)](https://github.com/cyclope205/suivi-stock-pellet/releases)
[![Build](https://github.com/cyclope205/suivi-stock-pellet/actions/workflows/validate.yml/badge.svg)](https://github.com/cyclope205/suivi-stock-pellet/actions/workflows/validate.yml)
[![Tests](https://github.com/cyclope205/suivi-stock-pellet/actions/workflows/tests.yml/badge.svg)](https://github.com/cyclope205/suivi-stock-pellet/actions/workflows/tests.yml)
[![Issues](https://img.shields.io/github/issues/cyclope205/suivi-stock-pellet)](https://github.com/cyclope205/suivi-stock-pellet/issues)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/cyclope205/suivi-stock-pellet/blob/main/LICENSE)
[![Downloads](https://img.shields.io/github/downloads/cyclope205/suivi-stock-pellet/total)](https://github.com/cyclope205/suivi-stock-pellet/releases)
[![Downloads latest](https://img.shields.io/github/downloads/cyclope205/suivi-stock-pellet/latest/total)](https://github.com/cyclope205/suivi-stock-pellet/releases/latest)
[![Stars](https://img.shields.io/github/stars/cyclope205/suivi-stock-pellet)](https://github.com/cyclope205/suivi-stock-pellet/stargazers)
[![Forks](https://img.shields.io/github/forks/cyclope205/suivi-stock-pellet)](https://github.com/cyclope205/suivi-stock-pellet/network/members)

---

### ❤️ Sponsors GitHub

<!--START_SECTION:github-sponsors-->
<!-- Aucun sponsor GitHub public actif pour le moment -->
<!--END_SECTION:github-sponsors-->

---
### ☕ Merci aux donateurs

<!--START_SECTION:paypal-->

<!--END_SECTION:paypal-->

<!--START_SECTION:buy-me-a-coffee-->
<!-- Les nouveaux dons seront ajoutés ici automatiquement -->
<!--END_SECTION:buy-me-a-coffee-->

---

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-cyclope205-ffdd00?style=for-the-badge&logo=buy-me-a-coffee&logoColor=black)](https://bmc-eight-red.vercel.app/api/donate?repo=suivi-stock-pellet) [![PayPal](https://img.shields.io/badge/PayPal-Donate-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://bmc-eight-red.vercel.app/api/paypal?repo=suivi-stock-pellet&amount=5)
<img src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/custom_components/suivi_stock_pellet/brand/logo.png" alt="Suivi Stock Pellet" width="32">

### ☕ Offrez-moi un café pour m'aider à rester éveillé et coder vos intégrations préférées !

En remerciement, votre nom apparaîtra (de façon anonymisée) dans la section « ☕ Merci aux donateurs » ci-dessus.

---

Intégration Home Assistant pour suivre le stock, la consommation et les achats de granulés de bois (pellets), avec une carte Lovelace clé en main.

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Installation](#installation)
- [Utilisation](#utilisation)
- [Unités et prix (sacs / kg)](#unités-et-prix-sacs--kg)
- [Saisons de chauffe](#saisons-de-chauffe)
- [Import et export CSV](#import-et-export-csv)
- [Maintenance, entretien et nettoyage](#maintenance-entretien-et-nettoyage)
- [Obligation annuelle](#obligation-annuelle)
- [Carte Lovelace](#carte-lovelace)
- [Suivi de plusieurs poêles](#suivi-de-plusieurs-poêles)
- [Entités créées](#entités-créées)
- [Service `set_stock_initial`](#service-set_stock_initial)
- [Licence](#licence)

## Fonctionnalités

- Suivi du stock en temps réel (kg et sacs), calculé à partir d'un journal d'achats/consommations — jamais de compteur qui dérive.
- Unité d'affichage au choix (**Sacs** ou **Kilogrammes**), propre à chaque intégration ; le poids de référence de 15 kg par sac reste fixe en interne.
- Capteur d'énergie consommée en kWh (`device_class: energy`), compatible avec le tableau de bord Énergie de Home Assistant.
- Capteur « Prix du kWh » (€/kWh), calculé avec le même prix moyen et le même pouvoir calorifique que la tuile « Coût consommé », à brancher dans le tableau de bord Énergie pour obtenir le coût du chauffage aux granulés.
- Suivi des dépenses (€) et du nombre de jours d'utilisation par saison de chauffe, avec tuiles de coût dérivées.
- Saisons de chauffe calculées automatiquement, historique conservé indéfiniment, consultable via le sélecteur de saison.
- Import d'anciennes saisons par CSV, et export CSV par saison/catégorie.
- Suivi des frais de maintenance et d'entretien du poêle, indépendamment du stock de granulés.
- Suivi des nettoyages du poêle (dépoussiérage, vidage du cendrier, ramonage du conduit...) : un évènement daté purement informatif, sans coût, qui n'a **aucun** impact sur le stock, la consommation ou les calculs de coût — voir [Maintenance, entretien et nettoyage](#maintenance-entretien-et-nettoyage).
- Suivi optionnel de plusieurs poêles alimentés par le même stock — voir [Suivi de plusieurs poêles](#suivi-de-plusieurs-poêles).
- Carte Lovelace intégrée, clé en main : tuiles, boutons d'ajout rapide, historique modifiable, calendrier, graphiques, comparaison à la saison précédente.
- Configurateur visuel (éditeur de carte intégré) pour activer/désactiver chaque section de la carte sans toucher au YAML.

## Installation

### Via HACS

1. Ouvrir le dépôt dans HACS et l'installer :

   [![Ouvrir dans HACS](https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/badges/badge-hacs-fr.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=cyclope205&repository=suivi-stock-pellet&category=integration)
   [![Ouvrir dans Marketplace](https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/badges/badge-marketplace-fr.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=cyclope205&repository=suivi-stock-pellet&category=integration)

   ou rechercher "Suivi Stock Pellet" dans HACS.
2. Redémarrer Home Assistant.
3. Ajouter l'intégration :
   [![Ajouter l'intégration](https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/badges/badge-add-integration-fr.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=suivi_stock_pellet)
   ou Paramètres → Appareils et services → Ajouter une intégration → rechercher "Suivi Stock Pellet".

**⚠️ La carte affiche « Erreur de configuration : Custom element doesn't exist: suivi-stock-pellet-card » juste après l'installation ?** C'est normal, le temps que le navigateur recharge le cache : faites **Ctrl+F5** sur navigateur (rechargement forcé), ou **fermez complètement puis relancez l'application Home Assistant Companion** sur mobile. La carte s'affiche ensuite normalement.

### Ajouter la carte au tableau de bord

Une fois l'intégration installée (étapes ci-dessus), la carte doit être ajoutée manuellement à votre tableau de bord :

1. Ouvrez le tableau de bord concerné et cliquez sur le crayon en haut à droite pour passer en mode édition.
2. Cliquez sur "+ Ajouter une carte" en bas de l'écran.
3. Dans la barre de recherche, tapez "Suivi Stock Pellet" : la carte apparaît dans la liste, cliquez dessus puis sur "Enregistrer".

Alternative en YAML (onglet "Modifier en YAML" de la fenêtre d'ajout de carte) :

```yaml
type: custom:suivi-stock-pellet-card
```

### Configuration

À l'ajout de l'intégration :

| Paramètre | Description | Défaut |
|---|---|---|
| Unité d'affichage | Affichage des quantités et des prix en sacs ou en kilogrammes | Sacs |
| Prix moyen d'un sac (€) | Affiché et utilisé lorsque l'unité **Sacs** est sélectionnée | 6,50 € |
| Prix moyen au kg (€) | Affiché et utilisé lorsque l'unité **Kilogrammes (kg)** est sélectionnée | 0,43 € |
| Pouvoir calorifique | kWh par kg de granulés, pour le calcul énergie | 4,8 |
| Mois de début de saison | Mois à partir duquel une nouvelle saison de chauffe commence. La fin de saison est automatiquement le mois précédent | 9 (septembre) |
| Quantité de sacs par défaut (bouton rapide) | Nombre de sacs ajoutés en un clic par le bouton rapide de la carte | 1 |
| Poêles | Liste de noms de poêles séparés par des virgules (ex. `Poêle salon, Poêle chambre`), facultatif | vide |

> Le poids de référence de **15 kg par sac est fixe en interne** et n'est pas demandé dans la configuration.

Ces valeurs sont modifiables ensuite via **Configurer** sur l'intégration. Le champ **Poêles** n'a aucun effet tant qu'il contient moins de 2 noms : aucun sélecteur supplémentaire n'apparaît ailleurs dans l'intégration pour un usage à un seul poêle (voir [Suivi de plusieurs poêles](#suivi-de-plusieurs-poêles)). Le champ de prix proposé dépend de l'unité d'affichage choisie.

## Utilisation

Ajoute la carte à un tableau de bord :

```yaml
type: custom:suivi-stock-pellet-card
```

Options de configuration de la carte (toutes optionnelles, tout est affiché par défaut — modifiables aussi via le configurateur visuel) :

| Option | Description |
|---|---|
| `show_stats` | Tuiles consommé / énergie / dépensé / jours |
| `show_cost_stats` | Tuiles coût / jour CONSO, coût / mois CONSO, coût du sac, coût total saison, coût/mois total saison |
| `show_actions` | Boutons et formulaires de saisie (Consommation, Nettoyage, Achat, Maintenance, Entretien, bouton rapide) |
| `show_secondary_actions` | Masque entièrement la 2e rangée de boutons (Maintenance, Achat, Entretien) et leurs formulaires ; la 1re rangée (Consommation, Nettoyage, bouton rapide) reste toujours visible. Pratique si vous ne vous servez de Maintenance/Achat/Entretien que rarement — rien n'est désactivé ni perdu, ces fonctions restent accessibles via les services Home Assistant |
| `show_csv_import` | Bouton "Importer CSV" (réservé aux administrateurs Home Assistant) |
| `show_csv_export` | Bouton "Exporter CSV" |
| `show_monthly_chart` | Graphique "Évolution de la consommation" (quantité / coût) |
| `show_price_chart` | Onglet "Prix moyen" du graphique de coût par saison |
| `show_maintenance_chart` | Onglet "Maintenance" du graphique de coût par saison |
| `show_entretien_chart` | Onglet "Entretien" du graphique de coût par saison |
| `show_achat_chart` | Onglet "Achat" du graphique de coût par saison |
| `show_cost_total_chart` | Onglet "Total" du graphique de coût par saison (achat + maintenance + entretien) |
| `show_history` | Liste des dernières saisies |
| `show_calendar` | Calendrier des ajouts, navigable mois par mois |
| `show_comparison` | Comparaison avec la saison précédente à date égale |

Les tuiles de coût existent en deux versions, à ne pas confondre : "Coût / jour CONSO" et "Coût / mois CONSO" reflètent uniquement la valeur des granulés réellement consommés (prix moyen × quantité consommée), tandis que "Coût total saison" et "Coût/mois total saison" couvrent toute la dépense de la saison (achats + maintenance + entretien), y compris du stock pas encore brûlé. Le second peut donc paraître élevé par rapport au premier, notamment en début de saison ou après un gros achat ou un entretien ponctuel.

<img width="600" alt="Coût total saison et coût/mois total saison" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/screenshot-1791387722124-522e05d1.png" />

Les options `show_price_chart`, `show_maintenance_chart`, `show_entretien_chart`, `show_achat_chart` et `show_cost_total_chart` contrôlent chacune un onglet d'un même graphique de coût par saison (un seul graphique affiché à la fois, avec des onglets pour basculer entre Prix moyen / Maintenance / Entretien / Achat / Total). Décocher une option retire simplement son onglet ; si un seul onglet reste, il s'affiche seul et sans navigation.

### Services

- `suivi_stock_pellet.log_consumption` (`unit` : `bag` ou `kg`, `qty_bags` ou `qty_kg` selon l'unité, `season` facultative, `date` facultative, `poele` facultatif si plusieurs poêles sont configurés)
- `suivi_stock_pellet.log_purchase` (`unit` : `bag` ou `kg`, `qty_bags` ou `qty_kg` selon l'unité, `season` facultative, `price_eur` facultatif — utilise le prix moyen actuel si absent, `date` facultative)
- `suivi_stock_pellet.undo_last_entry`
- `suivi_stock_pellet.edit_entry` (`season`, `index`, champs à modifier, dont `poele` — envoyer une chaîne vide pour retirer l'assignation existante)
- `suivi_stock_pellet.delete_entry` (`season`, `index`)
- `suivi_stock_pellet.set_stock_initial` (`season`, `stock_initial_bags`) — définit ou corrige le stock de départ d'une saison, voir [chapitre dédié](#service-set_stock_initial)
- `suivi_stock_pellet.delete_season` (`season`) — supprime entièrement une saison (toutes ses saisies)
- `suivi_stock_pellet.log_maintenance` (`price_eur`, `season` facultative, `date` facultative, `note` facultative, `poele` facultatif) — enregistre un coût de maintenance
- `suivi_stock_pellet.log_entretien` (`price_eur`, `season` facultative, `date` facultative, `note` facultative, `poele` facultatif) — enregistre un coût d'entretien
- `suivi_stock_pellet.log_nettoyage` (`season` facultative, `date` facultative, `note` facultative, `poele` facultatif) — enregistre un nettoyage ; pas de `price_eur`, ce type n'a jamais de coût
- `suivi_stock_pellet.export_csv` (`season` facultative — toutes les saisons si absente, `date_from`/`date_to` facultatives, `types` facultatif) — génère un CSV au format "journal" (utilisé en interne par le bouton "Exporter CSV")
- `suivi_stock_pellet.set_obligation` (`kind` : `entretien` ou `ramonage`, `date` — dernière intervention — ou `clear: true` pour l'effacer, `poele` facultatif, `company`, `note`, `cost` et `cost_included` facultatifs, indicatifs ; `cost_included: true` = prix inclus dans l'autre intervention, sans coût propre) — voir [Obligation annuelle](#obligation-annuelle)

## Unités et prix (sacs / kg)

L'unité d'affichage est choisie dans la **configuration de l'intégration** : **Sacs** (quantités et prix en sacs et €/sac) ou **Kilogrammes (kg)** (quantités et prix en kg et €/kg). Le choix est propre à chaque intégration et n'impacte pas une autre intégration existante. Le poids de référence de **15 kg par sac reste fixe en interne** et n'est pas demandé à l'utilisateur.

Le prix demandé dans la configuration dépend de l'unité choisie : **Prix moyen d'un sac (€)** en mode Sacs ou **Prix moyen au kg (€)** en mode kg. Le graphique de prix moyen par saison utilise la même unité, avec titre, valeurs et symbole €/sac ou €/kg synchronisés.

La tuile "Dépensé" s'appelle "Dépense pellet", pour la distinguer des coûts de maintenance et d'entretien, qui ne sont pas comptés dans le prix moyen du sac.

Configuration de l'intégration — **Sacs** :

<img width="600" alt="Capture d&#39;écran 2026-09-27 093755" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/Capture%20d%27%C3%A9cran%202026-09-27%20093755.png" />

<img width="600" alt="Capture d&#39;écran 2026-09-27 105407" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/Capture%20d%27%C3%A9cran%202026-09-27%20105407.png" />

Configuration de l'intégration — **Kilogrammes (kg)** :

<img width="600" alt="Capture d&#39;écran 2026-09-27 105449" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/Capture%20d%27%C3%A9cran%202026-09-27%20105449.png" />

<img width="600" alt="Capture d&#39;écran 2026-09-27 105513" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/Capture%20d%27%C3%A9cran%202026-09-27%20105513.png" />

## Saisons de chauffe

- Les saisons sont calculées automatiquement à partir d'un **mois de début de saison** configurable (pas d'années codées en dur à ajouter chaque année). La fin de saison est automatiquement le mois précédent. Par exemple, avec septembre comme début, **septembre 2025 → août 2026 = saison 2025-2026**, et un achat de juillet 2026 appartient à cette saison. Ce mois ne peut plus être changé une fois que le journal contient des saisies, pour ne pas désynchroniser les saisons déjà enregistrées.
- Historique conservé indéfiniment : aucune saison n'est jamais supprimée ou écrasée au changement de saison. Un **sélecteur de saison** dans l'en-tête de la carte permet de consulter les tuiles, l'historique et les graphiques de n'importe quelle saison passée (les saisies restent verrouillées sur la saison en cours, sauf champ "Saison" explicite dans les formulaires).
- Les saisons sans aucune saisie sont automatiquement supprimées de la liste (au démarrage et dès qu'une saison redevient vide).
- Une saison entière peut être supprimée via le bouton poubelle à côté du sélecteur de saison, avec confirmation. Un avertissement s'affiche si une saison suivante existe déjà, car son stock initial (reporté de la saison supprimée) n'est pas recalculé automatiquement.
- Stock initial d'une saison repris automatiquement du stock restant de la saison précédente (dès la première saisie dans la nouvelle saison) ; corrigeable manuellement via le service [`set_stock_initial`](#service-set_stock_initial). **Ce report automatique ne s'applique qu'à la saisie manuelle au fil de l'eau — voir ci-dessous pour l'import CSV, qui ne reporte jamais de stock entre saisons.**
- Comparaison à date égale avec la saison précédente : consommation, coût en € et différence en € des deux saisons, avec badge en pourcentage (masquable via `show_comparison`).
- Modifier ou supprimer une saisie ne peut jamais faire passer le stock réel d'une saison sous 0 : ce cas est refusé avec un message d'erreur explicite.

Sélecteur de saison :

<img width="600" alt="IMG_7475" src="https://github.com/user-attachments/assets/6e3cfb0b-d14b-4302-a621-45e338cb8055" />

Suppression d'une saison et coûts maintenance/entretien dans l'en-tête :

<img width="600" alt="Vue d'ensemble v1.10.0" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/ee2b4b6c-e5cc-407e-aeae-3732a5350b6e-FullSizeRender.jpeg" />

## Import et export CSV

Le bouton **« Importer CSV »** (réservé aux administrateurs Home Assistant) permet de reconstituer une ancienne saison à partir d'un fichier CSV : le fichier est d'abord analysé et un aperçu s'affiche avant confirmation. Deux formats sont reconnus automatiquement :

- **Format "journal"** (recommandé, et celui généré par le bouton **« Exporter CSV »** de cette même intégration) : une ligne par saisie, avec un en-tête contenant au minimum une colonne `date`, une colonne contenant `type` et une colonne contenant `quantite` (une colonne prix et une colonne note sont optionnelles). Ce format est universel : il fonctionne quel que soit l'historique d'origine, dès lors que le fichier respecte cet en-tête.

  ```csv
  date,type,quantite,prix total
  2025-10-03,achat,3,19.5
  2025-10-15,consommation,1.8,
  ```

  La date accepte le format AAAA-MM-JJ ou un texte en français. La colonne `type` doit contenir « achat », « consommation », « maintenance », « entretien » ou « nettoyage » pour être prise en compte. Une ligne « nettoyage » n'a besoin d'aucune colonne prix (contrairement à maintenance/entretien) : seules la date et, en option, une note sont lues.

- **Format "grille Excel historique"** : reconnaît un ancien tableau de suivi au format jour/mois en colonnes, avec un panneau latéral "Achats granules" / "Maintenance" / "Entretien" / "Nettoyage" (cette dernière section est optionnelle : un fichier existant qui ne la contient pas s'importe exactement comme avant). Ce format a été construit par rétro-ingénierie sur un tableur Excel personnel précis ; il repose sur des heuristiques (libellés exacts des marqueurs, disposition en grille) qui ne reconnaîtront pas forcément un historique Excel structuré différemment.

Dans les deux cas : la saison `AAAA-AAAA` est détectée automatiquement (ou déduite des dates pour le format journal), les nombres français et les montants en euros sont pris en charge, et les données restent stockées en sacs (affichables ensuite en sacs ou en kg). Les CSV vides ou invalides sont refusés avec une erreur explicite.

> **⚠️ Un fichier CSV ne peut contenir qu'une seule saison.** Contrairement à la saisie manuelle au fil de l'eau (qui reporte automatiquement le stock restant d'une saison sur la suivante, voir [Saisons de chauffe](#saisons-de-chauffe)), une saison créée par un **import** démarre toujours avec un stock de départ à **0**, sans aucun report depuis une saison précédente — même si cette saison précédente fait partie du même import. C'est volontaire et définitif : cela garantit qu'importer une saison donne toujours exactement le même résultat, qu'elle soit importée seule ou combinée avec d'autres saisons dans un seul fichier. Un fichier au format "journal" qui mélange plusieurs saisons (un export cumulé sur plusieurs années, par exemple) est donc **refusé dès l'analyse**, avec un message listant les saisons détectées : importez chaque saison séparément, un fichier CSV par saison. Si votre stock réel ne repart jamais à 0 d'une saison à l'autre, cette limite ne peut pas être levée côté import ; utilisez le service [`set_stock_initial`](#service-set_stock_initial) après l'import pour corriger manuellement le stock de départ de chaque saison concernée.

Le bouton **« Exporter CSV »** ouvre une fenêtre de sélection : cocher une ou plusieurs saisons et une ou plusieurs catégories (Achat / Consommation / Maintenance / Entretien / Nettoyage), puis télécharger un CSV fusionné au format "journal" ci-dessus (`Saison;Date;Type;Quantite;Prix par sac;Prix total;Note;Poele;Unite`). La colonne `Unite` (`kg` ou `sac`) indique l'unité de chaque quantité : une saisie en kg est exportée et réimportée en kg (colonne absente ou vide à l'import : sacs). La colonne `Poele` (si plusieurs poêles sont configurés, voir [Suivi de plusieurs poêles](#suivi-de-plusieurs-poêles)) est reprise telle quelle à l'import. Pour pouvoir le réimporter, veillez à ne cocher qu'une seule saison à la fois lors de l'export. Les lignes "Nettoyage" exportées ont toujours leurs colonnes de prix vides, puisque ce type n'a jamais de coût. Si 2 poêles ou plus sont configurés (voir [Suivi de plusieurs poêles](#suivi-de-plusieurs-poêles)), une case à cocher par poêle apparaît aussi dans la fenêtre d'export pour filtrer les lignes Consommation/Maintenance/Entretien/Nettoyage sur un ou plusieurs poêles précis (les achats restent toujours inclus, étant partagés) ; le nom du fichier téléchargé reprend alors le(s) poêle(s) choisi(s) pour qu'il reste identifiable.

Si une partie du fichier importé correspond à des saisies déjà présentes dans le journal (par exemple en réimportant plusieurs exports par poêle issus du même historique : un achat n'est jamais rattaché à un poêle, le stock restant une quantité unique et partagée, donc il apparaît systématiquement à l'identique dans chaque export par poêle), l'import n'est pas bloqué en bloc comme auparavant. Un message détaille le ou les types concernés avec leurs dates (par exemple *« 2 achat(s) (stock global pellet) : 17/09/2026, 23/11/2026 identique(s) déjà présent(s). »*) et propose d'importer quand même le reste en ignorant ces doublons. Les saisies réellement nouvelles du fichier sont alors importées normalement, et seules celles déjà présentes sont écartées.

> **En cas d'échec de l'import** (fichier refusé, erreur inattendue...), merci d'ouvrir une issue sur le dépôt avec le détail de l'erreur et, si possible, un extrait du fichier CSV concerné : [ouvrir une issue](https://github.com/cyclope205/suivi-stock-pellet/issues/new).

Import d'une ancienne saison par **CSV** :

<img width="600" alt="Capture d'écran 2026-09-27 à 12 40 34" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/5d4c02fe-0e2f-434a-b866-9e7e07b0ca7a-Capture_d__cran_2026-09-28___22.15.11.png" />

## Maintenance, entretien et nettoyage

Trois types de saisies suivent la vie du poêle indépendamment du stock de granulés, sans jamais influencer son calcul (stock, consommation, coûts liés aux granulés) :

| Type | Pour quoi | Coût | Impact stock/consommation/coût granulés |
|---|---|---|---|
| **Maintenance** | Réparation, intervention technique, remplacement d'une pièce | Obligatoire | Aucun |
| **Entretien** | Entretien périodique ou approfondi (révision, ramonage programmé...) | Obligatoire | Aucun |
| **Nettoyage** | Geste de nettoyage courant (dépoussiérage, vidage du cendrier, nettoyage de la vitre...) | **Aucun** — champ non proposé | **Aucun**, et ce **de façon absolue** : un nettoyage n'est jamais compté dans aucun total, aucune tuile et aucun graphique de coût |

Trois boutons dédiés ("Maintenance" / "Nettoyage" / "Entretien") ouvrent chacun un formulaire utilisable même sur une saison passée via le champ saison. Maintenance et Entretien demandent un coût, une date et une note libre ; Nettoyage ne demande qu'une date et une note libre, puisqu'il ne porte jamais de coût.

Ces saisies apparaissent dans l'historique avec leur note, dans le calendrier avec une couleur dédiée par type (voir [Carte Lovelace](#carte-lovelace) pour le détail des couleurs), et pour Maintenance/Entretien alimentent en plus deux tuiles ("Coût maintenance", "Coût entretien") ainsi que deux courbes "par saison" masquables — Nettoyage n'a pas d'équivalent, n'ayant aucun coût à représenter.

### Rappel de nettoyage courant (facultatif)

Un rappel optionnel, **désactivé par défaut**, prévient quand il est temps de nettoyer le brasero et la vitre. Il se règle dans **Configurer** sur l'intégration, avec deux seuils (`0` = seuil inactif) :

- **sacs brûlés** depuis le dernier nettoyage ;
- **jours** écoulés depuis le dernier nettoyage.

Le premier seuil atteint déclenche le rappel. Le compteur repart de zéro dès que vous enregistrez un nettoyage avec le bouton « Nettoyage » existant : rien de plus à faire.

- Un badge « Nettoyage du poêle à prévoir » s'affiche **juste au-dessus des boutons** (Consommation / Nettoyage / +1 sac) tant que le seuil est atteint, et disparaît dès qu'un nettoyage est enregistré. Sans réglage (ou seuil non atteint), la carte reste inchangée. Si les boutons de saisie sont masqués (`show_actions: false`), le badge reste en haut de la carte.
- La notification (notification persistante, et appareils à notifier si configurés dans l'**Obligation annuelle**) n'est envoyée **qu'une fois par cycle de nettoyage**. Contrôle chaque jour à 8 h, au démarrage de Home Assistant et après chaque consommation ou nettoyage saisi.
- Les notifications persistantes disparaissent au redémarrage de Home Assistant : tant que le nettoyage n'est pas fait, elle est **recréée une fois au démarrage**, sans renvoyer de notification sur les appareils.
- **Plusieurs poêles** : chaque poêle a son propre compteur. Seules les consommations étiquetées de ce poêle comptent, et nettoyer un poêle ne remet pas l'autre à zéro. Un nettoyage saisi **sans poêle** compte pour tous les poêles. Avec un seul poêle, toute la consommation compte.
- Tant qu'aucun nettoyage n'est enregistré, il n'y a pas de point de départ : aucun rappel n'est envoyé.
- Le rappel lit seulement le journal : il ne modifie ni le stock, ni les coûts, ni les totaux, ni l'export CSV.

## Obligation annuelle

Section **masquable** de la carte (option `show_obligation`, **désactivée par défaut**) pour suivre deux obligations annuelles : **Entretien du poêle** et **Ramonage**.

<img width="400" alt="Section Obligation annuelle avec le formulaire de saisie (entreprise, note, coût)" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/obligation-annuelle.png" />

- Chaque ligne a deux cellules : à gauche la **date de dernière intervention**, saisie à la main (clic sur la cellule), à droite la **prochaine échéance**, calculée automatiquement à **+12 mois**.
- La cellule d'échéance est **verte** les 11 premiers mois, **orange** le dernier mois (jour de l'échéance inclus), **rouge** une fois l'échéance dépassée. Une icône accompagne la couleur : coche (vert), alerte (orange), point d'exclamation (rouge). Un clic sur le titre « Obligation annuelle » masque la section, un nouveau clic l'affiche (choix mémorisé par navigateur).
- **Aucun coût et aucune saisie d'historique** ne sont créés : les dates sont stockées à part du journal et n'ont aucun effet sur le stock, les coûts, les totaux ni l'export CSV. Les boutons Maintenance / Entretien existants restent là pour enregistrer un coût.
- **Entreprise, note et coût (facultatifs)** : le formulaire de chaque ligne permet de noter l'entreprise intervenue, une note et un coût. Ce sont de simples informations : elles n'entrent dans aucun calcul (échéance, couleurs, dépenses et totaux de la carte) ni dans le journal.
- **Même entreprise et prix global pour l'entretien et le ramonage** : quand une seule entreprise fait les deux interventions pour un prix unique, saisis l'entreprise et le prix sur **une** des deux lignes, puis coche **« Même entreprise et même prix pour l'autre intervention »**. À l'enregistrement, l'autre ligne reprend l'entreprise et affiche **« prix inclus »** à la place d'un montant, donc le prix n'apparaît qu'une fois. Si l'autre intervention n'a pas encore de date, un champ te demande sa date (elle n'est jamais supposée identique). Sur la ligne « prix inclus », la case **« Prix inclus dans l'autre intervention »** permet de la libérer pour y saisir un prix. Comme le reste de ces informations, c'est purement indicatif : aucun calcul n'est modifié.

  <img width="400" alt="Formulaire de l'entretien avec la case « Même entreprise et même prix pour l'autre intervention »" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/obligation-prix-partage.png" />
  <img width="400" alt="Ligne Ramonage affichant « prix inclus » et sa case « Prix inclus dans l'autre intervention »" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/obligation-prix-inclus.png" />

- **Plusieurs poêles** : chaque poêle a ses propres dates. Une carte dédiée à un poêle n'affiche que ses deux lignes ; sans poêle dédié et avec au moins 2 poêles configurés, une paire de lignes est affichée par poêle.

### Notifications

**Notifications à configurer dans l'intégration** : les réglages se trouvent en bas de la page du formulaire **Configurer** (voir le tableau ci-dessous).

Chaque échéance déclenche **une seule notification** (notification persistante Home Assistant, et en plus une notification sur un appareil mobile si un service est configuré). Le contrôle a lieu chaque jour à 8 h et au démarrage de Home Assistant : si Home Assistant était éteint le jour prévu, la notification est rattrapée au démarrage. Modifier ou effacer une date réinitialise la notification de cette ligne.

Dans **Configurer** sur l'intégration :

| Paramètre | Description | Défaut |
|---|---|---|
| Notifier X jours avant l'échéance | Nombre de jours avant l'échéance | 30 |
| Appareils à notifier | Liste à choix multiples : les téléphones de votre installation (`notify.mobile_app_<appareil>`) et les entités notify comme Telegram (facultatif ; les enceintes ne sont pas proposées) | vide |

> Les dates sont rattachées au **nom** du poêle. En passant de 1 à 2 poêles, les dates déjà saisies sont reportées sur le **premier** poêle de la liste ; en renommant un poêle (même nombre de poêles, même position), elles suivent le nouveau nom.

## Carte Lovelace

Carte Lovelace intégrée (`custom:suivi-stock-pellet-card`), servie automatiquement par l'intégration (aucune ressource à ajouter manuellement) :

Vue d'ensemble :

<img width="600" alt="IMG_7474" src="https://github.com/user-attachments/assets/8a8ec906-672f-45bb-928c-c30dadb77a9a" />

- Stock en un coup d'œil, boutons d'action organisés sur **2 rangées** :
  - **Rangée 1 (toujours visible)** : Consommation, Nettoyage, bouton rapide d'ajout (quantité configurable, "+1 sac aujourd'hui" par défaut, visible uniquement sur la saison en cours).
  - **Rangée 2 (masquable via `show_secondary_actions`)** : Maintenance, Achat, Entretien — pratique si vous ne vous en servez que rarement ; masquer cette rangée ne désactive rien et ne perd aucune donnée, elle est simplement cachée.
  - Annulation de la dernière saisie.
- Palette de couleurs dédiée à chaque type d'action, utilisée de façon cohérente partout (boutons, historique, calendrier, légendes) :

  | Type | Couleur |
  |---|---|
  | Achat | 🟢 Vert `#2EAD55` |
  | Consommation | 🔴 Rouge `#E53935` |
  | Maintenance | 🔵 Bleu `#1565C0` |
  | Entretien | 🟠 Orange doré `#FF8F00` |
  | Nettoyage | 🟣 Violet `#6A1B9A` |
  | Bouton rapide "+1 sac" | 🔴 Rouge `#E53935` (identique à Consommation) |

  Boutons avec Nettoyage :

  <img width="600" alt="Boutons avec Nettoyage" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/screenshot-1793613129575-a3b5c3aa.png" />

- Historique des dernières entrées, **trié par date** (la plus récente en haut, même pour une saisie ajoutée après coup avec une date passée), modifiable (crayon) et supprimable (corbeille, avec confirmation). Le tri ne concerne que l'affichage : le journal garde l'ordre de saisie et aucun calcul n'est modifié.
- Les formulaires Achat/Consommation acceptent une date libre (passée ou future), ce qui permet de reconstruire une saison passée entièrement après coup ; ils incluent un champ "Saison" optionnel pour rattacher la saisie à une saison différente de celle déduite de la date, et le formulaire Achat propose un champ "prix total du bon de livraison" en alternative au prix par sac.
- Graphique "Évolution de la consommation" avec deux courbes superposables (sacs consommés / coût en €) et boutons pour n'afficher que l'une des deux ; sa valeur mensuelle s'affiche directement sur le graphique quand une seule courbe est visible.

  Graphique quantité :

  <img width="600" alt="IMG_7476" src="https://github.com/user-attachments/assets/f9ff6659-e51f-4b5d-abd6-f609cbe31a0e" />

- Graphique de coût par saison à onglets (Prix moyen / Maintenance / Entretien / Achat / Total). Nettoyage n'ayant jamais de coût, il n'a pas d'onglet.

  Graphique de coût par saison (maintenance, entretien, achat, total) — un seul graphique à onglets :

  | Prix moyen | Maintenance | Entretien |
  |---|---|---|
  | <img width="220" alt="Prix moyen" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/70a9d5d9-c62b-462f-a81f-8b9e0b595f6c-IMG_7577.jpeg" /> | <img width="220" alt="Maintenance" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/cbaf2ef5-1362-4873-98f2-db1619c0790c-IMG_7578.jpeg" /> | <img width="220" alt="Entretien" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/14cb9b1e-5d83-4699-bca6-31c668aad8eb-IMG_7579.jpeg" /> |

  | Achat | Total |
  |---|---|
  | <img width="220" alt="Achat" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/bde6d8c3-596c-4b7d-a33c-11012ea267e2-IMG_7580.jpeg" /> | <img width="220" alt="Total" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/64104c8b-4b78-4407-b5d1-917b1425faa9-IMG_7581.jpeg" /> |

- Section calendrier (navigable mois par mois) : chaque jour affiche jusqu'à **5 types d'évènements simultanés** — Achat, Consommation, Maintenance, Entretien et Nettoyage se partagent la cellule à **parts égales selon le nombre de types réellement présents ce jour-là** (1 type = case entièrement colorée, 2 types = moitié/moitié, 3 types = trois tiers, 4 types = quatre quarts), chacun dans la couleur du tableau ci-dessus. Cas particulier lorsque les 5 types sont présents le même jour : la cellule est divisée en **4 quarts** (Achat/Consommation/Maintenance/Entretien) et Nettoyage est représenté par un **rond central violet** superposé par-dessus, plutôt que par une 5ᵉ part trop petite pour rester lisible. Cliquer/toucher un jour affiche le détail (type, quantité ou note) dans une bulle flottante ; mise à jour immédiate après ajout, suppression ou modification. Sous la grille du calendrier, une légende affiche le nombre total du mois affiché pour chaque type (Achat, Consommation, Maintenance, Entretien, Nettoyage), à côté du point de couleur correspondant — le nombre n'est affiché que si ce type a au moins une saisie ce mois-ci.

  Calendrier des ajouts :

  <img width="600" alt="IMG_7477" src="https://github.com/user-attachments/assets/747321f7-a65f-464c-9ecb-fd71fb6361a9" />

  Découpage proportionnel avec le type **Nettoyage** (1 à 4 quarts, rond central violet si les 5 types sont présents le même jour) :

  <img width="600" alt="Calendrier avec Nettoyage" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/screenshot-1793613123409-0131a099.png" />

- Titre "Évolution de la consommation" cliquable : replie ou déplie tout le bas de la carte (graphique mensuel, coût par saison, historique, calendrier) ; pratique sur un tableau de bord en vue portrait. L'état plié/déplié est mémorisé dans le navigateur.

  Bloc repliable (graphique mensuel, coût par saison, historique, calendrier) :

  | Déplié | Replié |
  |---|---|
  | <img width="300" alt="Bloc déplié" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/screenshot-1791384983624-52154cbe.png" /> | <img width="300" alt="Bloc replié" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/screenshot-1791384969974-6a7533d1.png" /> |

- Configurateur visuel (éditeur de carte intégré) pour activer/désactiver chaque section sans toucher au YAML.

  Configurateur de carte :

  <img width="800" alt="Capture d&#39;écran 2026-09-23 222802" src="https://github.com/user-attachments/assets/7dde8eea-3161-415d-9203-2a8cf587d568" />

- Tuiles, historique, calendrier et graphiques visibles pour tous les utilisateurs du tableau de bord ; seules les actions d'écriture (saisie, modification, suppression) sont réservées à un accès normal.

Le bouton **« +1 sac aujourd'hui »** peut aussi être déclenché sans passer par la carte, via le service `suivi_stock_pellet.log_consumption` (ex. `qty_bags: 1`) depuis n'importe quelle automatisation.

## Suivi de plusieurs poêles

Si tu chauffes avec plusieurs poêles à granulés alimentés par le même stock, tu peux les suivre séparément sans dupliquer le stock :

1. Dans **Configurer** sur l'intégration, renseigne le champ **Poêles** avec les noms séparés par des virgules (ex. `Poêle salon, Poêle chambre`). Il en faut au moins 2 pour que quoi que ce soit change dans l'interface.
2. Un sélecteur **Poêle** apparaît alors dans les formulaires de consommation, maintenance, entretien et nettoyage (facultatif — une saisie sans poêle précisé reste comptée dans le stock global, mais n'apparaît dans aucun filtrage par poêle).
3. Ajoute la carte une seconde fois sur le tableau de bord, et choisis un poêle différent dans l'éditeur de carte pour chaque instance. Dès qu'une carte est dédiée à un poêle, ses formulaires n'affichent plus le sélecteur : chaque saisie faite depuis cette carte est automatiquement rattachée à ce poêle, sans action supplémentaire. Les tuiles **Stock**, **Acheté** et **Dépensé** restent identiques sur les deux cartes (le stock de granulés est toujours unique et partagé) ; seules les tuiles **Consommé**, **Énergie**, **Maintenance**, **Entretien**, **Coût/jour**, **Coût/mois**, **Coût consommé** et **Coût total saison**, ainsi que l'historique, le calendrier et le graphique, sont filtrées sur le poêle choisi.
4. Une saisie déjà enregistrée sans poêle peut être assignée a posteriori via le crayon (modification) dans l'historique.
5. L'export CSV ajoute une colonne **Poêle**, placée avant la colonne `Unite` (vide pour les saisies non assignées).

Tant qu'aucun second poêle n'est configuré, rien ne change dans l'interface.

### Tutoriel pas à pas

**1. Configurer les poêles dans l'intégration**

Paramètres de l'intégration → champ **Poêles** → renseigne les noms séparés par des virgules (ici `Palazetti, Dielle`) :

<img width="600" alt="Configuration du champ Poêles dans l'intégration" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/mcp-claude-in-chrome-blob-1795404527335-h009ja.jpg" />

**2. Vérifier l'apparition du sélecteur dans les formulaires**

Dès que 2 poêles ou plus sont configurés, un sélecteur **Poêle (facultatif)** apparaît automatiquement dans les formulaires Consommation, Nettoyage, Maintenance et Entretien — tant que la carte elle-même n'est pas encore dédiée à un poêle (voir étape 3) :

<img width="600" alt="Sélecteur Poêle - formulaire Consommation" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/mcp-claude-in-chrome-blob-1795404884904-hdodvo.jpg" />

<img width="600" alt="Sélecteur Poêle - formulaire Nettoyage" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/mcp-claude-in-chrome-blob-1795404900938-vvllp2.jpg" />

<img width="600" alt="Sélecteur Poêle - formulaire Maintenance" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/mcp-claude-in-chrome-blob-1795404910436-1qvzbk.jpg" />

**3. Créer une carte par poêle**

Ajoute la carte une première fois sur le tableau de bord, ouvre son éditeur visuel et choisis un poêle dans le champ **Poêle**. Répète l'opération pour le second poêle avec une seconde instance de la carte. Une fois qu'une carte est dédiée à un poêle, ses formulaires n'affichent plus le sélecteur vu à l'étape 2 : chaque saisie y est automatiquement rattachée à ce poêle.

**4. Résultat : deux cartes, un seul stock**

<img width="600" alt="Deux cartes Suivi Stock Pellet, une par poêle" src="https://raw.githubusercontent.com/cyclope205/suivi-stock-pellet/main/docs/screenshots/mcp-claude-in-chrome-blob-1795404680123-v77x4v.jpg" />

Les tuiles Stock / Acheté / Dépensé restent identiques des deux côtés ; Consommé, Énergie, Maintenance, Entretien, les tuiles de coût (Coût/jour, Coût/mois, Coût consommé, Coût total saison), historique, calendrier et graphique sont propres à chaque poêle.

## Entités créées

- `sensor.*_stock` — stock actuel (kg), avec le nombre de sacs et la saison en attributs
- `sensor.*_consomme_kg` — consommé cette saison (kg)
- `sensor.*_consomme_kwh` — énergie consommée cette saison (kWh, tableau de bord Énergie)
- `sensor.*_achete_kg` — acheté cette saison (kg)
- `sensor.*_depense` — dépensé cette saison (€)
- `sensor.*_jours_utilisation` — nombre de jours de consommation enregistrées
- Capteur « Prix du kWh » — prix du kWh de granulés (€/kWh), même base que la tuile « Coût consommé » ; à choisir comme « entité avec le prix actuel » à côté du capteur d'énergie consommée dans le tableau de bord Énergie (section Gaz). Son identifiant dépend du nom de l'appareil (exemple : `sensor.maison_granules_prix_du_kwh`). Home Assistant applique le prix au moment de chaque consommation : le coût n'est pas recalculé sur l'historique passé.

## Service `set_stock_initial`

Pour corriger manuellement le stock de départ d'une saison (comptage physique, saison déjà entamée avant l'ajout du report automatique, ou saison importée par CSV dont le stock réel ne repartait pas de 0...), en plus du report automatique décrit plus haut :

| Paramètre | Description |
|---|---|
| `season` | Saison à corriger, au format AAAA-AAAA (ex. 2024-2025). |
| `unit` | `bag` (sacs, par défaut) ou `kg` (vrac). |
| `stock_initial_bags` | Nombre de sacs présents au début de la saison (si `unit: bag`). |
| `stock_initial_kg` | Quantité en kg présente au début de la saison (si `unit: kg`). |

```yaml
action: suivi_stock_pellet.set_stock_initial
data:
  season: "2024-2025"
  stock_initial_bags: 12
```

```yaml
action: suivi_stock_pellet.set_stock_initial
data:
  season: "2024-2025"
  unit: kg
  stock_initial_kg: 180
```

## Licence

MIT — voir [LICENSE](https://github.com/cyclope205/suivi-stock-pellet/blob/main/LICENSE).
