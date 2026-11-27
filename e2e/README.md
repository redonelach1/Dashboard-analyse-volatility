# Suite de tests E2E — Volatility Desk

Suite de tests **boîte noire**, orientée exigences, couvrant l'API REST FastAPI (`/api/v1/*`) et l'interface utilisateur Next.js (`Volatility Desk`) sur 4 niveaux complémentaires (**157 cas de test**).

## Prérequis et installation

Cette suite est isolée dans un projet `uv` autonome (`e2e/pyproject.toml`, Python >= 3.12) sans aucune dépendance vers le code source de `backend/` ou `frontend/`.

```powershell
uv sync --project e2e
```

## Commandes d'exécution

### Exécution complète

```powershell
uv run --project e2e pytest e2e/ -v
```

### Exécution séquentielle par niveau

```powershell
uv run --project e2e pytest e2e/ -m tier1 -v
uv run --project e2e pytest e2e/ -m tier2 -v
uv run --project e2e pytest e2e/ -m tier3 -v
uv run --project e2e pytest e2e/ -m tier4 -v
```

### Exécution par canal (API ou Interface Playwright)

```powershell
uv run --project e2e pytest e2e/ -m api -v
uv run --project e2e pytest e2e/ -m ui -v
```

### Vérification lint (Ruff)

```powershell
uv run --project e2e ruff check e2e/
```

## Variables d'environnement

| Variable | Défaut | Description |
|---|---|---|
| `E2E_BACKEND_URL` | `http://localhost:8000` | URL de base du backend FastAPI |
| `E2E_FRONTEND_URL` | `http://localhost:3000` | URL de base du frontend Next.js |
| `E2E_BROWSER_CHANNEL` | Auto-détecté (`msedge` / `chrome` / `None`) | Canal Playwright forcé (ex. `msedge`, `chrome`) |

## Garde-fous de disponibilité et quota EODHD (20 appels/jour)

- **Échec immédiat (*fail-fast*)** : si le backend (`/api/v1/health`) ou le frontend (`/`) est indisponible, les fixtures échouent explicitement (`pytest.fail`) sans jamais masquer l'erreur par un `skip`.
- **Protection du quota EODHD** :
  - Aucun test ne contacte directement `eodhd.com` ou `finance.yahoo.com` ; le contexte Playwright bloque et fait échouer toute requête sortante du navigateur vers ces domaines.
  - Les tests automatisés avec `source=eodhd` et `/api/v1/compare-sources/{symbol}` ciblent exclusivement les **7 instruments pré-enregistrés** (`S92.DE`, `ENR.DE`, `SU.PA`, `SAP.DE`, `TTE.PA`, `^STOXX50E`, `^GDAXI`), couverts par les snapshots Parquet et le cache TTL. Aucun ticker européen hors registre (ex. `AIR.PA`) n'est jamais envoyé vers `/api/v1/compare-sources/` ni vers `source=eodhd`.
  - Les scénarios `comparison_available=false` utilisent des symboles non mappables vers EODHD (ex. `AAPL`, `TEST.ZZ`) qui ne déclenchent aucun appel réseau EODHD.
  - **Mode hors-ligne / coupure Yahoo** : les 7 instruments du registre utilisent les snapshots locaux et doivent toujours répondre `200 OK`. Seuls les deux tests d'exploration de tickers personnalisés hors registre (`test_t2_f9_01` avec `AAPL` et `test_t4_w6` avec `AIR.PA` / `INVALID_999`, marqués `@pytest.mark.allow_external_503`) tolèrent un HTTP `503` sur `/api/v1/volatility/{symbole_hors_registre}` si Yahoo Finance est inaccessible hors-ligne, tout en continuant d'échouer sur tout `500`/`502`/`504` ou tout `503` sur les 7 instruments du registre.
  - Les dossiers `backend/data/cache/` et `backend/data/snapshots/` ne sont jamais modifiés ni supprimés par la suite E2E.

## Structure des 4 niveaux

1. **`test_tier1_features.py` (50 tests, `@pytest.mark.tier1`)** : Ligne de base fonctionnelle pour les 10 fonctionnalités (`F1` à `F10`, 5 tests par fonctionnalité).
2. **`test_tier2_boundaries.py` (52 tests, `@pytest.mark.tier2`)** : Cas limites, buffer de chauffe `400J`/`252J`, bridage `1Y` EODHD, seuils de régime/terme/50 bps, validation `422`/`404`, responsive mobile `390x844` et contrôle `AbortController`.
3. **`test_tier3_combinations.py` (48 tests, `@pytest.mark.tier3`)** : Matrice combinatoire 2-way (28 cas `/volatility`), matrice complète 7×2 (14 cas `/compare-sources`) et 6 combinaisons UI Playwright.
4. **`test_tier4_workflows.py` (7 tests, `@pytest.mark.tier4`)** : 7 parcours complets de gérant de portefeuille (`W1` à `W7`) vérifiant la localisation française, les graphiques synchronisés, le mode clair/sombre et l'audit double source.
