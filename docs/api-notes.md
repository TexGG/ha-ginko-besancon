# Notes sur l'API Ginko (exploration du 2 décembre 2026)

Tout ce qui suit a été vérifié sur des réponses réelles, obtenues avec une clé temporaire. Les réponses anonymisées sont dans [`tests/fixtures/`](../tests/fixtures/).

## Généralités

- **Spécification Swagger 2.0** : `https://api.ginko.voyage/APIDoc/APIGinko.yaml` (version 1.2). C'est le fichier chargé par la page `APIDoc/` ; il se lit très bien hors navigateur.
- **URL** : `https://api.ginko.voyage/<chemin>.do`. GET et POST (`application/x-www-form-urlencoded`) fonctionnent tous les deux et renvoient la même chose. La doc recommande POST.
- **Clé** : paramètre `apiKey`, à envoyer à chaque requête.
- **Enveloppe** : `{"ok": true, "objets": ...}`, ou `{"ok": false, "msg": "..."}` en cas d'erreur.
- **⚠ Les erreurs applicatives renvoient HTTP 200** : il faut toujours tester `ok`. Seules les pannes serveur donnent des 5xx.
- **Encodage** : UTF-8 (`Content-Type: application/json;charset=UTF-8`).
- **Tableaux en paramètre** : valeurs séparées par `~` (ex. `idLignes=9~32`).
- **Temps de réponse observés** : 85 à 185 ms par appel, y compris pour la liste complète des arrêts.

## Codes d'erreur observés

| Cas | Réponse (HTTP 200) | Traitement prévu |
|---|---|---|
| Clé invalide ou expirée | `{"ok":false,"msg":"La clé donnée en paramètre est invalide"}` | `ConfigEntryAuthFailed` → reauth |
| Clé absente | `{"ok":false,"msg":"Une clé API est nécessaire pour utiliser l'API, plus d'information sur api.ginko.voyage"}` | idem |
| Arrêt inconnu (`getTempsLieu`) | `{"ok":false,"msg":"Aucun arrêt ne correspond à l'identifiant fourni."}` | erreur de validation / log |
| Arrêt inconnu (`getVariantesDesservantArret`) | `{"ok":true,"objets":[]}` (pas d'erreur) | — |

**Clé expirée** (vérifié le 3 décembre 2026 avec la clé temporaire de la veille) : même réponse que pour une clé invalide, `{"ok":false,"msg":"La clé donnée en paramètre est invalide"}` en HTTP 200 (fixture `error_expired_key.json`). Dans l'instance HA réelle de l'utilisateur, cela a bien déclenché la notification « L'authentification a expiré pour Ginko », c'est-à-dire le reauth.

Pour reconnaître une erreur d'authentification, on se basera sur le message (il contient « clé »). C'est fragile, mais l'API ne renvoie pas de code d'erreur.

## Endpoints retenus

### 1. `/DR/getArrets.do`, la liste des arrêts (config flow)

- Paramètres : `apiKey` seulement.
- Taille : **157 881 octets**, **1 288 arrêts**, **698 noms distincts**, triés par nom.
- Champs : `id` (unique, ex. `GAREVIO1`, `t_gvio1` pour le tram), `nom`, `latitude`, `longitude`, `accessibilite` (0/1/2), `intemperie`.
  - ⚠ La doc écrit `accessiblite`, mais le vrai champ s'appelle `accessibilite`.
- Plusieurs arrêts portent le même nom : un par sens ou par quai, et un par mode (bus ou tram). Exemple pour « Gare Viotte » : `GAREVIO1`, `GAREVIO2` (bus) et `t_gvio1`, `t_gvio2` (tram).
- La réponse ne donne ni les lignes desservies ni la direction. Il faut `getVariantesDesservantArret` pour obtenir ces informations.
- La liste change rarement et peut être mise en cache plusieurs jours.

**Conséquence pour le sélecteur** : 1 288 options, c'est faisable avec un `SelectSelector` multiple en mode liste déroulante (avec recherche). Il faut des libellés qui distinguent les homonymes, par exemple `Gare Viotte (GAREVIO1) — L3, L5 → Centre-ville / Bregille`. Pour ajouter les lignes, il faudrait un appel `getVariantesDesservantArret` par arrêt, ce qui est impossible pour 1 288 arrêts. On propose donc :
1. un libellé `Nom (identifiant)` dans le sélecteur ;
2. après la sélection, un appel `getVariantesDesservantArret` sur chaque arrêt choisi, pour nommer l'appareil, par exemple « Gare Viotte — L3/L5 vers Centre-ville ».

Le repli « saisie d'identifiants » ne semble pas nécessaire.

### 2. `/DR/getVariantesDesservantArret.do?idArret=…`, les lignes et sens d'un arrêt

- Renvoie une liste de `FormLigne` (`id`, `numLignePublic`, `libellePublic`, `couleurFond`, `couleurTexte`, `modeTransport`, `typologie`, `periurbain`, `scolaire`), avec ses `variantes` (`id`, `sensAller`, `destination`, `precisionDestination`) limitées à cet arrêt.
- Utilité : créer **à l'avance** les capteurs de chaque ligne et sens, même sans passage au moment de la configuration (entités stables).

### 3. `/TR/getTempsLieu.do?idArret=…&nb=N`, les prochains passages

- **Un appel par arrêt** et par cycle. `getListeTemps` accepte plusieurs lieux, mais par nom et non par identifiant : il n'est donc pas adapté.
- `nb` : de 1 à 5. ⚠ **Au-delà de 5, l'API revient silencieusement à 2** (vérifié avec `nb=9`). Le nombre sera donc limité à 5 côté client.
- Réponse : `{nomExact, latitude, longitude, listeTemps: [FormTempsAttente…]}`, triée par ligne et sens puis par temps croissant. Au plus N passages **par ligne et par sens**.
- Liste vide possible (`listeTemps: []`), par exemple pour un arrêt périurbain sans passage proche. Dans ce cas, `latitude`/`longitude` valent 0.
- Champs utiles de `FormTempsAttente` :

| Champ | Exemple | Remarque |
|---|---|---|
| `idArret`, `nomArret` | `GAREVIO1`, `Gare Viotte` | `nomArret` est absent de la doc |
| `idLigne` | `3` | identifiant interne |
| `numLignePublic` | `L3` | numéro à afficher |
| `couleurFond` / `couleurTexte` | `006AB3` / `FFFFFF` | |
| `sensAller` | `true` | **clé du regroupement** |
| `destination` | `Centre-ville - 8 Septembre` | ⚠ **peut varier d'un passage à l'autre pour la même ligne et le même sens** (vu : « Centre-ville - 8 Septembre » puis « Centre-ville - République ») |
| `precisionDestination` | `par Campus et Gare Viotte` | |
| `temps` | `6 min`, `17h05`, `Non desservi` | texte prêt à afficher |
| `tempsEnSeconde` | `333` | temps **relatif** à l'instant de la réponse |
| `tempsEnMinute` | `6` | absent de la doc |
| `typeDeTemps` | 0 | 0 = attente, 1 = horaire, 2 = texte (vu : `Non desservi`, avec tout de même `tempsEnSeconde=1490`) |
| `fiable` | `true` | `true` = position GPS du véhicule (temps réel) ; `false` = horaire théorique |
| `idInfoTrafic` | `35092` | correspond à l'`id` d'un message de `getMessages` (vérifié) ; 0 sinon |
| `modeTransport` | 0 / 1 | bus / tram |
| `terminus`, `phonetique`, `numCircuit`, `numVehicule`, `affluence`… | | non utilisés (l'affluence vaut -2 sans droit particulier) |

**⚠ Écart avec le modèle d'entités du CLAUDE.md** : l'API ne donne **ni heure théorique, ni heure estimée absolue, ni retard**. Elle fournit un temps relatif (`tempsEnSeconde`) et un booléen `fiable`. Proposition :
- `heure_estimee` = heure de réception de la réponse + `tempsEnSeconde` ;
- `temps_reel` = `fiable` ;
- `minutes_restantes` = calculé à partir de `tempsEnSeconde` ;
- `heure_theorique` et `retard_minutes` : **non disponibles** et donc supprimés (sinon il faudrait SIRI Stop Monitoring, ce qui n'est pas justifié) ;
- ajout de `texte` (champ `temps`) et `destination` **pour chaque passage**, puisque la destination varie.
- Les capteurs seront regroupés par **ligne + sens** (`idLigne` + `sensAller`), et non par destination.

### 4. `/TR/getMessages.do`, les infos trafic

- Remplace `/TR/getInfosTrafic.do`, marqué **deprecated** (il répond encore).
- Sans filtre, on obtient 18 messages (31 Ko) pour tout le réseau. Filtres :
  - `idArrets=A~B` : messages ciblant ces arrêts **et** messages « toute la ligne » (`arrets: []`) des lignes qui desservent ces arrêts (vérifié sur `MISERE07`) → **c'est le bon filtre pour un capteur trafic par arrêt** ;
  - `idLignes=9~32` : par identifiant de ligne ;
  - les deux à la fois : ET logique (souvent vide).
- Champs : `id`, `titre`, `texte` (**HTML** riche : pictos de lignes, tableaux, émojis), `url`, `etat` (1 = RAS, 2 = information, 4 = perturbation prévue, 5 = perturbation en cours, 6 = interruption), `idEvenement`, `lignes`, `arrets`, `supports`, et d'autres non documentés : `typeMessage`, `priorite`, `jingle`, `estImage`.
- ⚠ `lignes` contient des **identifiants de ligne** (`"110"` = Plan B, `"32"` = D1), et non des numéros publics comme le dit la doc. La correspondance avec le numéro public se fait via `getLignes` ou `getVariantesDesservantArret`.
- ⚠ **Pas de date de début ni de fin structurée** : les dates n'apparaissent que dans le texte HTML (« Du lundi 6 janvier au jeudi 30 septembre »).
- Le texte HTML devra être converti en texte brut pour l'attribut `message`, sans dépendance externe : suppression des balises et décodage des entités.

### 5. `/TR/getEtatLignes.do` (optionnel)

- Donne l'état de chaque ligne (155 lignes) : `idLigne`, `numLignePublic`, couleurs, `etat` (0 à 6, avec 3 = ligne hors période de fonctionnement). Pratique pour un résumé, mais pas indispensable.

## Sources écartées

| Source | Raison |
|---|---|
| SIRI Stop Monitoring | Le REST suffit pour les passages. |
| SIRI Situation Exchange | Fournit `ValidityPeriod` (`StartTime`/`EndTime`) : seul moyen d'obtenir des dates de début et de fin structurées. Mais réponse de 198 Ko pour tout le réseau, pas de filtre par arrêt, et numéros de situation **différents** des `id` REST (35104 vs 35091) : pas de jointure fiable. À réserver à une phase 2 si les dates comptent vraiment. |
| GTFS-RT | protobuf, il faudrait une dépendance supplémentaire, sans gain. |
| `getListeTemps` | Fonctionne par nom de lieu, pas par identifiant d'arrêt. |

## Couverture

- Tram (`t_*`), Lianes, lignes urbaines et **périurbaines** : temps d'attente présents (vu pour la ligne 66 à `MISERE07`). Certains arrêts périurbains n'ont aucun passage proche.
- Lignes scolaires (`D…`) et services à la demande (`Proxi…`) : présents dans les référentiels et les messages.

## Charge prévue

Par cycle (60 s par défaut) : **un `getTempsLieu` par arrêt + un seul `getMessages`** (filtré sur tous les arrêts configurés, puis réparti par arrêt côté client grâce aux champs `arrets`/`lignes`). Avec 3 arrêts, cela fait 4 requêtes par minute. La liste des arrêts et les variantes ne sont chargées qu'à la configuration et au démarrage.
