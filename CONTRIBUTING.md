# Contribuer

Merci de votre intérêt ! Les issues et les pull requests sont les bienvenues, en français ou en anglais.

## Principes

- **Aucune clé d'API dans le dépôt** : ni dans le code, ni dans les tests, ni dans les fixtures, ni dans les captures d'écran. Pour les essais manuels, placez-la dans un fichier `.env` (`GINKO_API_KEY=...`), que Git ignore.
- **Ne rien supposer sur l'API** : tout comportement de l'API Ginko doit s'appuyer sur une réponse réelle. Les notes d'exploration sont dans [`docs/api-notes.md`](docs/api-notes.md).
- **Fixtures réelles uniquement** : les fichiers de [`tests/fixtures/`](tests/fixtures/) sont des réponses réelles de l'API, anonymisées (numéros de véhicule et de circuit masqués). On n'invente pas de réponses.
- Code, identifiants et messages de commit en anglais ; documentation en français.
- Rester simple : pas de fonctionnalités hors du périmètre (itinéraires, positions de véhicules, vélos, affluence) sans discussion préalable dans une issue.

## Environnement de développement

Home Assistant ne fonctionne pas sous Windows. Utilisez Linux, macOS ou WSL, avec Python 3.14 :

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/ruff check custom_components tests
.venv/bin/mypy custom_components/ginko
.venv/bin/pytest
```

La configuration de ruff, mypy et pytest se trouve dans `pyproject.toml`. Les tests rendent aussi les exemples de dashboard et vérifient que le README reproduit fidèlement les fichiers de [`examples/`](examples/).

### Tester dans Home Assistant

Copiez `custom_components/ginko/` dans le dossier `config/custom_components/` d'une instance de test, redémarrez, puis ajoutez l'intégration avec une clé temporaire générée sur <https://api.ginko.voyage/>.

### Ajouter une fixture

1. Interrogez l'API avec `curl` en POST, pour que la clé reste hors de l'URL :

   ```bash
   set -a; . ./.env; set +a
   curl -s -X POST https://api.ginko.voyage/TR/getTempsLieu.do \
     --data-urlencode "apiKey=$GINKO_API_KEY" \
     --data-urlencode idArret=t_gvio2 --data-urlencode nb=2
   ```

2. Masquez `numVehicule` et `numCircuit`, puis vérifiez que la clé n'apparaît nulle part (`grep`).

## Logo

Les images de `custom_components/ginko/brand/` sont générées depuis `brand-source/logo-ginko.png` par `brand-source/build_brand.py`, avec la couleur #00abc4 et des PNG transparents. Le logo est une marque de ses propriétaires (voir le README).

## Publier une version

1. Mettez à jour `version` dans `custom_components/ginko/manifest.json` et ajoutez une entrée dans `CHANGELOG.md`.
2. Vérifiez que les workflows **Validate** (HACS), **Validate with hassfest** et **Tests** passent.
3. Créez une **release GitHub complète** dont le tag est identique à la version du manifest, par exemple `1.0.0`, et dont le titre porte le préfixe `v`, par exemple `v1.0.0`. Un simple tag ne suffit pas : le Marketplace lit la dernière release.
