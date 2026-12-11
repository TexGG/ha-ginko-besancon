# Journal des versions

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le projet utilise le [versionnage sémantique](https://semver.org/lang/fr/). Le numéro de version de `custom_components/ginko/manifest.json` doit être identique au tag de la release GitHub.

## [1.0.1] - 2026-12-11

### Modifié

- L'attribut `perturbations` du capteur « Infos trafic » n'est plus enregistré dans l'historique (base du recorder) : les textes des messages peuvent être longs. Il reste disponible dans l'état courant, pour les cartes et les automatisations. Suggestion faite lors de la revue d'inclusion au catalogue.

## [1.0.0] - 2026-12-03

Première version publique.

### Ajouté

- Configuration entièrement depuis l'interface. Choix des arrêts en deux étapes : d'abord le nom de l'arrêt, puis le quai, affiché avec ses lignes et directions. Le quai d'arrivée d'un terminus est signalé.
- Prochains passages de chaque ligne et de chaque sens, avec un capteur horodaté par rang. Le nombre de passages est réglable de 1 à 5 (2 par défaut).
- Un capteur « Infos trafic » par arrêt, qui donne le nombre de perturbations et leur détail.
- Changement de clé d'API sans perte de configuration, par réauthentification ou par l'action « Reconfigurer ».
- Diagnostics, avec la clé d'API masquée.
- Exemples de cartes de dashboard (Entités, Markdown, tableau, bloc trafic conditionnel).
- Traductions française et anglaise, logo local dans `brand/`.

[1.0.1]: https://github.com/TexGG/ha-ginko-besancon/releases/tag/1.0.1
[1.0.0]: https://github.com/TexGG/ha-ginko-besancon/releases/tag/1.0.0
