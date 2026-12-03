# Ginko (Besançon) pour Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/)
[![GitHub Release](https://img.shields.io/github/v/release/TexGG/ha-ginko-besancon?sort=semver)](https://github.com/TexGG/ha-ginko-besancon/releases)
[![GitHub License](https://img.shields.io/github/license/TexGG/ha-ginko-besancon)](LICENSE)
[![Validation](https://github.com/TexGG/ha-ginko-besancon/actions/workflows/validate.yaml/badge.svg)](https://github.com/TexGG/ha-ginko-besancon/actions/workflows/validate.yaml)

<p align="center">
  <img width="300" src="custom_components/ginko/brand/logo@2x.png" alt="Ginko"/>
</p>

Cette intégration affiche dans Home Assistant les **prochains passages** de bus et de tram et les **infos trafic** du réseau **Ginko** (Grand Besançon Métropole), aux arrêts de votre choix. Tout se configure depuis l'interface, sans YAML.

*Next bus and tram departures and traffic alerts for the Ginko public transport network in Besançon, France. The documentation is in French.*

![Prochains passages sur un dashboard](docs/images/card-markdown.png)

***

## Source des données

Les données viennent de l'[API officielle Ginko](https://api.ginko.voyage/) (REST/JSON) : temps d'attente en temps réel quand le véhicule est localisé, horaires théoriques sinon, et messages de perturbation. Elles sont diffusées sous licence ODbL : voir [Données, licence et attribution](#données-licence-et-attribution).

> [!NOTE]
> Projet communautaire, non affilié à Ginko, Keolis Besançon Mobilités ni Grand Besançon Métropole.

## Fonctionnalités

- **Prochains passages** de chaque ligne et de chaque sens : un capteur par passage (de 1 à 5).
- **Infos trafic** par arrêt : travaux, déviations, perturbations.
- **Choix des arrêts guidé** : chaque quai est affiché avec ses lignes et ses directions.
- **Changement de clé d'API** sans perdre arrêts ni entités.
- **Exemples de cartes** prêts à copier : liste Markdown, tableau, bloc trafic qui n'apparaît qu'en cas de perturbation.

Toutes les lignes du réseau sont couvertes, urbaines et périurbaines, bus et tram.

## Prérequis

- **Home Assistant 2026.9 ou plus récent.**
- **Une clé d'API Ginko**, gratuite :
  - **clé temporaire** valable 24 h, à générer sur <https://api.ginko.voyage/> (saisie de chiffres anti-robot), idéale pour essayer ;
  - **clé permanente**, à demander par e-mail à `ginko.support-ssi@keolis.com` avec l'objet « Demande de clé API ».

## Installation

### Marketplace (recommandé, Home Assistant 2026.11 et plus)

Depuis la version 2026.11, HACS est intégré à Home Assistant sous le nom de **Marketplace**.

<!-- ha-marketplace:exclude-start -->
[![Ouvrir dans le Marketplace de Home Assistant](https://img.shields.io/badge/Home%20Assistant-Ouvrir%20dans%20le%20Marketplace-00abc4?logo=homeassistant&logoColor=white)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=TexGG&repository=ha-ginko-besancon&category=integration)
<!-- ha-marketplace:exclude-end -->

1. Cliquez sur le bouton ci-dessus, ou allez dans `Paramètres` → `Marketplace` → « Add from link » (en haut à droite) et saisissez `TexGG/ha-ginko-besancon`, type **Intégration**.
2. Tant que le dépôt n'est pas dans le catalogue, le Marketplace propose de l'ajouter comme dépôt personnalisé. Il demande alors de connecter un compte GitHub, en lecture seule.
3. Ouvrez « Ginko (Besançon) », cliquez sur **Installer**, puis redémarrez Home Assistant.

### HACS (Home Assistant 2026.9 et 2026.10)

<!-- ha-marketplace:exclude-start -->
[![Ouvrir le dépôt dans HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=TexGG&repository=ha-ginko-besancon&category=integration)
<!-- ha-marketplace:exclude-end -->

Ou : HACS → menu ⋮ → `Dépôts personnalisés` → `https://github.com/TexGG/ha-ginko-besancon`, catégorie **Intégration**. Installez « Ginko (Besançon) », puis redémarrez.

### Installation manuelle

1. Téléchargez la [dernière release](https://github.com/TexGG/ha-ginko-besancon/releases/latest).
2. Décompressez l'archive.
3. Ouvrez le dossier `config` de Home Assistant.
4. Créez le dossier `custom_components` s'il n'existe pas.
5. Copiez-y le dossier `ginko` : vous devez obtenir `config/custom_components/ginko/manifest.json`.
6. Redémarrez Home Assistant.

## Configuration

### Lancer l'assistant

[![Ajouter l'intégration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ginko)

Ou, à la main :

1. Ouvrez `Paramètres` → `Appareils et services`.
2. Cliquez sur `Ajouter une intégration`.
3. Recherchez « Ginko ».
4. Suivez les étapes ci-dessous.

### Choisir ses arrêts

#### Étape 1 – Clé d'API

Collez votre clé. Elle est vérifiée immédiatement.

![Étape clé d'API](docs/images/config-api-key.png)

#### Étape 2 – Noms d'arrêt

Choisissez un ou plusieurs arrêts dans la liste. Le champ permet de rechercher par nom.

![Étape noms d'arrêt](docs/images/config-stops.png)

#### Étape 3 – Directions et nombre de passages

Un même nom regroupe souvent plusieurs **arrêts physiques** : un par sens de circulation, un par mode (bus ou tram). Chacun est affiché avec ses lignes et ses directions. Cochez ceux qui vous intéressent :

```text
Gare Viotte — T1 → Gare Viotte (arrivée) (t_gvio1)
Gare Viotte — T1 → Hauts du Chazal (t_gvio2)
```

Choisissez aussi le **nombre de passages par ligne**, de 1 à 5 (2 par défaut).

> [!TIP]
> « (arrivée) » signale le quai d'arrivée d'un terminus : on y voit les trams qui **arrivent**, pas ceux qui repartent. Choisissez plutôt l'autre quai.

![Étape directions](docs/images/config-quays.png)

#### Résultat

Un **appareil par arrêt physique** est créé, avec ces capteurs :

![Page d'un arrêt](docs/images/device.png)

| Capteur | État | Description |
|---|---|---|
| `<ligne> → <direction>` | heure du prochain passage | un capteur par ligne et par sens ; l'interface affiche « dans 5 minutes ». `inconnu` s'il n'y a pas de passage |
| `<ligne> → <direction> (2e passage)` | heure du passage suivant | un capteur par rang, jusqu'au nombre de passages choisi |
| `Infos trafic` | nombre de perturbations | `0` = rien à signaler ; détail dans l'attribut `perturbations` |

<details>
<summary>Attributs des capteurs de passage</summary>

| Attribut | Exemple | Description |
|---|---|---|
| `ligne` | `12` | numéro public de la ligne |
| `direction` | `Prés de Vaux` | destination habituelle de ce sens |
| `sens` | `aller` | sens de circulation (`aller` / `retour`) |
| `arret`, `arret_id` | `Henri Baigue`, `HBAIGUE1` | arrêt physique |
| `couleur_fond`, `couleur_texte` | `7BC6BC`, `000000` | couleurs officielles de la ligne (hexadécimal sans `#`) |
| `rang` | `1` | 1 = prochain passage, 2 = suivant… |
| `minutes_restantes` | `22` | minutes avant ce passage (au dernier rafraîchissement) |
| `temps_reel` | `true` | `true` : véhicule localisé ; `false` : horaire théorique |
| `texte` | `22 min` | texte fourni par Ginko (`17h05`, `Non desservi`, `Déviation`…) |
| `destination` | `Prés de Vaux` | destination de **ce** véhicule (peut différer de `direction`) |
| `passages` | liste | *rang 1 uniquement* : tous les passages, chacun avec `heure_estimee`, `minutes_restantes`, `temps_reel`, `texte`, `destination` |

</details>

<details>
<summary>Attributs du capteur Infos trafic</summary>

L'attribut `perturbations` est une liste de `{lignes, titre, message, etat, url}`, où `etat` vaut 2 pour une information, 4 pour une perturbation prévue, 5 pour une perturbation en cours et 6 pour une interruption.

</details>

> [!NOTE]
> Les entités sont conservées quand une ligne n'a momentanément aucun passage (nuit, fin de service). Les nouvelles lignes d'un arrêt sont ajoutées automatiquement.

### Options

Bouton `Configurer` de l'intégration :

| Option | Valeurs | Défaut |
|---|---|---|
| Noms d'arrêt, puis arrêts physiques | ajout ou retrait d'arrêts | — |
| Nombre de passages par ligne | 1 à 5 | 2 |
| Intervalle de rafraîchissement | 30 à 3600 s | 60 s |

Les entités d'un arrêt retiré, ou d'un rang de passage au-delà du nouveau réglage, sont supprimées automatiquement.

## Changer la clé d'API

Les arrêts et les entités sont **conservés** dans les deux cas :

- **la clé a expiré** : Home Assistant affiche « L'authentification a expiré pour Ginko ». Cliquez sur la notification et collez la nouvelle clé ;
- **à tout moment**, par exemple pour passer à la clé permanente : `Paramètres` → `Appareils et services` → Ginko → ⋮ → `Reconfigurer`.

## Utilisation dans un dashboard

Les exemples se trouvent dans [`examples/`](examples/). Pour en utiliser un : dashboard → `Modifier` → `Ajouter une carte` → `Manuel`, puis collez le YAML. Ils n'utilisent que des cartes natives de Home Assistant.

### Option 1 (carte Entités, la plus simple)

![Carte Entités](docs/images/card-entities.png)

Remplacez les `entity_id` par les vôtres.

```yaml
type: entities
title: Henri Baigue
state_color: false
entities:
  - entity: sensor.henri_baigue_8_centre_ville_battant
    format: relative
  - entity: sensor.henri_baigue_8_centre_ville_battant_2e_passage
    format: relative
  - entity: sensor.henri_baigue_12_pres_de_vaux
    format: relative
  - entity: sensor.henri_baigue_12_pres_de_vaux_2e_passage
    format: relative
  - entity: sensor.henri_baigue_infos_trafic
```

### Option 2 (prochains passages par arrêt, Markdown)

![Carte Markdown](docs/images/card-markdown.png)

Rendu :

> **🚏 Henri Baigue**
>
> - **12** → Prés de Vaux : 22 min · 51 min
> - **8** → Centre-ville - Battant : 11 min · 24 min

La carte trouve seule vos arrêts. Un astérisque (`5 min*`) signale un horaire théorique. Au-delà de 59 minutes, l'heure est affichée (`17:05`).

<details>
<summary>YAML de la carte</summary>

```yaml
type: markdown
title: Prochains passages
content: |-
  {%- macro passages(s) -%}
    {%- set ns = namespace(t=[]) -%}
    {%- for p in s.attributes.passages -%}
      {%- if p.heure_estimee -%}
        {%- set m = ((as_datetime(p.heure_estimee) - now()).total_seconds() / 60) | round | int -%}
        {%- set txt = '< 1 min' if m < 1 else (m ~ ' min' if m < 60 else as_timestamp(p.heure_estimee) | timestamp_custom('%H:%M')) -%}
      {%- else -%}
        {%- set txt = p.texte -%}
      {%- endif -%}
      {%- set ns.t = ns.t + [txt ~ ('' if p.temps_reel else '*')] -%}
    {%- endfor -%}
    {{- ns.t | join(' · ') if ns.t else 'aucun passage' -}}
  {%- endmacro -%}
  {%- set departs = expand(integration_entities('ginko'))
       | selectattr('attributes.rang', 'defined')
       | selectattr('attributes.rang', 'eq', 1) | list -%}
  {%- for arret, lignes in departs | groupby('attributes.arret') %}
  **🚏 {{ arret }}**
  {% for s in lignes | sort(attribute='attributes.ligne') %}
  - **{{ s.attributes.ligne }}** → {{ s.attributes.direction }} : {{ passages(s) }}
  {%- endfor %}

  {% endfor -%}
  <sub>* horaire théorique · Données Ginko / Grand Besançon Métropole (ODbL)</sub>
```

</details>

Pour n'afficher qu'un arrêt, ajoutez `| selectattr('attributes.arret_id', 'eq', 'HBAIGUE1')` juste après `selectattr('attributes.rang', 'eq', 1)`.

### Option 3 (tableau Ligne | Direction | Prochains passages)

![Carte tableau](docs/images/card-table.png)

Rendu :

| Arrêt | Ligne | Direction | Prochains passages |
|:--|:--:|:--|:--|
| Henri Baigue | **12** | Prés de Vaux | 22 min · 51 min |
| Henri Baigue | **8** | Centre-ville - Battant | 11 min · 24 min |

<details>
<summary>YAML de la carte</summary>

```yaml
type: markdown
title: Bus et tram
content: |-
  {%- macro passages(s) -%}
    {%- set ns = namespace(t=[]) -%}
    {%- for p in s.attributes.passages -%}
      {%- if p.heure_estimee -%}
        {%- set m = ((as_datetime(p.heure_estimee) - now()).total_seconds() / 60) | round | int -%}
        {%- set txt = '< 1 min' if m < 1 else (m ~ ' min' if m < 60 else as_timestamp(p.heure_estimee) | timestamp_custom('%H:%M')) -%}
      {%- else -%}
        {%- set txt = p.texte -%}
      {%- endif -%}
      {%- set ns.t = ns.t + [txt ~ ('' if p.temps_reel else '*')] -%}
    {%- endfor -%}
    {{- ns.t | join(' · ') if ns.t else '—' -}}
  {%- endmacro -%}
  {%- set departs = expand(integration_entities('ginko'))
       | selectattr('attributes.rang', 'defined')
       | selectattr('attributes.rang', 'eq', 1)
       | sort(attribute='attributes.ligne') | sort(attribute='attributes.arret') -%}
  | Arrêt | Ligne | Direction | Prochains passages |
  |:--|:--:|:--|:--|
  {%- for s in departs %}
  | {{ s.attributes.arret }} | **{{ s.attributes.ligne }}** | {{ s.attributes.direction }} | {{ passages(s) }} |
  {%- endfor %}

  <sub>* horaire théorique · Données Ginko / Grand Besançon Métropole (ODbL)</sub>
```

</details>

> [!TIP]
> Les cartes `flex-table-card` ou `auto-entities` (à installer depuis le Marketplace) permettent aussi de faire des tableaux. Elles sont facultatives.

### Option 4 (infos trafic, visibles seulement en cas de perturbation)

![Bloc infos trafic](docs/images/card-traffic.png)

Remplacez `sensor.henri_baigue_infos_trafic` par votre capteur. Pour plusieurs arrêts, dupliquez la carte, par exemple dans une carte `vertical-stack`.

<details>
<summary>YAML de la carte</summary>

```yaml
type: conditional
conditions:
  - condition: numeric_state
    entity: sensor.henri_baigue_infos_trafic
    above: 0
card:
  type: markdown
  title: Infos trafic
  content: |-
    {%- set icones = {6: '⛔', 5: '⚠️', 4: '🕒', 2: 'ℹ️'} -%}
    {%- for p in state_attr('sensor.henri_baigue_infos_trafic', 'perturbations') or [] %}
    {{ icones.get(p.etat, 'ℹ️') }} **{{ p.titre }}** (ligne{{ 's' if p.lignes | count > 1 }} {{ p.lignes | join(', ') }})

    {{ p.message | replace('\n', ' — ') | truncate(280) }}
    {%- if p.url %} [En savoir plus]({{ p.url }}){% endif %}
    {% endfor -%}
```

</details>

## Limites connues

- **Pas d'heure théorique ni de retard** : l'API Ginko donne un temps d'attente, avec un indicateur « véhicule localisé ou non », mais pas d'horaire de référence. `temps_reel: false` signifie que le temps est calculé à partir des horaires théoriques.
- **Infos trafic sans dates structurées** : les dates de début et de fin figurent seulement dans le texte du message.
- **Au plus 5 passages par ligne et par sens**, limite de l'API. En fin de service, il peut y en avoir moins.
- Les services spéciaux, scolaires ou à la demande ne sont pas garantis par Ginko.
- `minutes_restantes` est calculé à chaque rafraîchissement (60 s par défaut). Les exemples Markdown recalculent les minutes chaque minute à partir de l'heure estimée.
- Aucun quota n'est documenté par Ginko : évitez un intervalle de rafraîchissement trop court.

<details>
<summary>Appels à l'API</summary>

L'intégration utilise l'API REST/JSON : `/DR/getArrets.do`, `/DR/getVariantesDesservantArret.do`, `/TR/getTempsLieu.do` (un appel par arrêt et par cycle) et `/TR/getMessages.do` (un seul appel par cycle). SIRI et GTFS-RT ne sont pas utilisés. Détails dans [`docs/api-notes.md`](docs/api-notes.md).

</details>

## Dépannage

- **« Clé d'API invalide ou expirée »** : générez une nouvelle clé et utilisez `Reconfigurer`. Une clé temporaire ne vaut que 24 h.
- **Une ligne affiche `inconnu`** : il n'y a pas de passage prévu pour le moment (nuit, fin de service). L'entité est conservée.
- **Je ne vois que les trams qui arrivent** : vous avez choisi le quai d'arrivée d'un terminus. Dans les options, cochez l'autre arrêt physique, celui qui n'est pas marqué « (arrivée) ».
- **Diagnostics** : ⋮ de l'intégration → `Télécharger les diagnostics`. La clé d'API y est masquée.
- **Journaux détaillés** :

  ```yaml
  logger:
    logs:
      custom_components.ginko: debug
  ```

Pour tout autre problème, [ouvrez une issue](https://github.com/TexGG/ha-ginko-besancon/issues).

> [!WARNING]
> Ne collez jamais votre clé d'API dans une issue, une capture ou un journal.

## Données, licence et attribution

- **Code** : licence [MIT](LICENSE).
- **Données** : « Données Ginko / Grand Besançon Métropole », diffusées sous licence **[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)** par l'API <https://api.ginko.voyage/>. Toute base de données dérivée doit être partagée dans les mêmes conditions. Les données sont fournies sans garantie d'exactitude. Cette attribution figure aussi sur chaque entité (attribut `attribution`). Les réponses d'API enregistrées pour les tests ([`tests/fixtures/`](tests/fixtures/)) restent sous ODbL.
- **Marques** : le nom et le logo Ginko appartiennent à leurs titulaires. Ils ne servent ici qu'à identifier le réseau desservi. Ce projet n'est ni approuvé ni soutenu par eux.

<!-- ha-marketplace:exclude-start -->
## Contribuer

Les issues et les pull requests sont les bienvenues. Le guide [CONTRIBUTING.md](CONTRIBUTING.md) explique comment préparer l'environnement de test (Linux, macOS ou WSL) et les règles du projet : aucune clé d'API dans le dépôt, fixtures réelles uniquement. L'historique des versions est dans [CHANGELOG.md](CHANGELOG.md).
<!-- ha-marketplace:exclude-end -->

---
