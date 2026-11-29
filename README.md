# Volatility Desk — Tableau de bord de volatilité des actions européennes

**Volatility Desk** est une application d'aide à la décision quantitative conçue pour l'équipe de gestion actions européennes de Sanso Longchamp AM. Elle permet d'analyser en quelques secondes la dynamique de volatilité d'un titre, son positionnement historique et son comportement relatif face aux indices européens, tout en auditant la cohérence des données de marché entre deux fournisseurs indépendants (**Yahoo Finance** et **EODHD**).

---

## Présentation

L'interface s'articule autour de deux onglets complémentaires :

1. **Analyse de volatilité** :
   - Synthèse instantanée par indicateurs clés (volatilité réalisée annualisée `20J` / `60J` / `252J`, volatilité intrajournalière de Parkinson, régime historique, Z-score, structure par terme `20J / 60J`, risque relatif indiciel, bêta `60J` et drawdown).
   - Commentaire déterministe de gestionnaire de portefeuille généré à partir des métriques calculées.
   - Graphiques synchronisés : cours ajusté et volatilité réalisée avec bandes de régime `Stress` (`>= P90`) et superposition optionnelle de Parkinson, histogramme de distribution historique à 18 classes (marqueur `Aujourd'hui`), et vue comparative **Titre vs Indice** / **Drawdown**.
2. **Audit multi-sources (`Yahoo Finance` vs `EODHD`)** :
   - Réconciliation des cours ajustés et des volatilités réalisées sur la période de chevauchement (~1 an).
   - Suivi des séances asymétriques, corrélation de Pearson des rendements, écart moyen/maximal en points de base (`bps`), RMSE de volatilité en points de pourcentage (`pp`) et classement des 10 écarts majeurs avec diagnostic automatique.

### Univers préconfiguré et saisie libre

| Symbole Yahoo | Symbole EODHD | Valeur / Indice | Catégorie | Rôle |
|---|---|---|---|---|
| `S92.DE` | `S92.XETRA` | SMA Solar Technology | Énergie renouvelable (EUR) | Raccourci par défaut |
| `ENR.DE` | `ENR.XETRA` | Siemens Energy | Équipements énergétiques (EUR) | Raccourci par défaut |
| `SU.PA` | `SU.PA` | Schneider Electric | Industrie (EUR) | Paire européenne |
| `SAP.DE` | `SAP.XETRA` | SAP SE | Technologie (EUR) | Paire européenne |
| `TTE.PA` | `TTE.PA` | TotalEnergies | Énergie (EUR) | Paire européenne |
| `^STOXX50E` | `STOXX50E.INDX` | EURO STOXX 50 | Indice européen (EUR) | Indice de référence |
| `^GDAXI` | `GDAXI.INDX` | DAX | Indice allemand (EUR) | Indice de référence |

La barre de contrôle permet également d'analyser tout ticker européen compatible Yahoo Finance (conversion automatique des suffixes `.DE` → `.XETRA`, `.PA`, `.AS`, `.MC`, `.MI`, `.L` → `.LSE`, `.SW`).

---

## Démarche de conception

Face à un cahier des charges volontairement ouvert, la démarche a consisté à partir des deux questions centrales d'un gérant de portefeuille — *comment la volatilité a-t-elle évolué ?* et *la situation actuelle est-elle atypique ?* — puis à bâtir une architecture modulaire, vérifiable et résiliente :

1. **Traduction du besoin métier en indicateurs actionnables** :
   - Plutôt que d'afficher une seule courbe de volatilité, l'application combine **niveau actuel** (`20J`/`60J`/`252J` + Parkinson intrajournalier), **dynamique de court terme** (structure par terme `20J/60J` et variation sur 1 mois), **positionnement historique** (centile, Z-score, distribution à 18 classes et bandes `Stress >= P90`) et **risque relatif** face aux indices européens (`EURO STOXX 50`, `DAX`, bêta `60J` et drawdown).
   - L'ajout d'un second onglet (**Audit multi-sources**) répond à un enjeu réel de gestion quantitative : vérifier qu'un pic de volatilité ne provient pas d'une anomalie de flux ou d'un dividende mal ajusté chez un fournisseur gratuit.

2. **Architecture découplée et choix technologiques** :
   - **Backend Python (`FastAPI` + `Pandas` / `NumPy` + `Pydantic v2`)** : idéal pour l'écosystème quantitatif, avec une séparation stricte entre l'acquisition des données (`providers/`), le calcul mathématique **100 % pur** (`analytics/`, sans aucune dépendance réseau ou disque) et l'exposition REST typée.
   - **Frontend `Next.js 15` (`TypeScript` + `Tailwind CSS` + `Recharts`)** : interface réactive, lisible en mode sombre comme clair, avec annulation des requêtes obsolètes (`AbortController`) et séparation claire entre contrat API anglais et restitution utilisateur intégralement en français.
   - **Déploiement `Docker Compose`** : garantit un lancement reproductible en une commande (`backend` + `frontend` avec contrôle de santé).

3. **Résilience des données de marché** :
   - **Complémentarité Yahoo Finance / EODHD** : Yahoo fournit la profondeur historique nécessaire (`5A+`) pour situer les régimes de volatilité, tandis qu'EODHD sert de contre-vérification indépendante sur ~1 an.
   - **Protection contre les coupures et quotas** : cache disque Parquet avec TTL (`12h` / `24h`), buffer de chauffe de `400J` en amont pour éviter tout `NaN` initial, et repli automatique sur 14 snapshots Parquet embarqués si une API échoue ou atteint son quota (`429`).

4. **Utilisation maîtrisée de l'IA et garde-fous** :
   - L'IA a été encadrée par une **spécification technique préalable**, des **règles d'architecture explicites** (`AGENTS.md`, `.agents/rules/`) et une **validation mathématique indépendante** : chaque formule est testée sur des séries synthétiques à résultat analytique connu (ex. rendements alternés $\pm 1\,\%$, série constante $\sigma = 0$, lignes Parkinson invalides, jours fériés asymétriques sans *forward-fill*) ainsi que par une suite E2E boîte noire de 157 tests.

---

## Démarrage rapide

### Prérequis

- **Option recommandée (conteneurisée)** : Docker et Docker Compose (`v2+`).
- **Option locale (développement)** : Python `3.12+` avec `uv`, et Node.js `20.18+` avec `npm`.

### Option 1 — Lancement complet via Docker Compose

1. *(Optionnel)* Préparez votre fichier d'environnement local à partir du modèle fourni :
   ```bash
   cp .env.example .env
   ```
   > **Remarque :** L'application fonctionne immédiatement **sans** clé `EODHD_API_KEY` grâce au mécanisme automatique de repli sur les snapshots Parquet pré-calculés dans `backend/data/snapshots/`. Si vous renseignez une clé EODHD dans `.env`, conservez ce fichier hors suivi Git (`.env` est ignoré dans `.gitignore` et `.dockerignore`).

2. Construisez et démarrez les services `backend` (`:8000`) et `frontend` (`:3000`) :
   ```bash
   docker compose up --build -d
   ```

3. Vérifiez l'état de l'application :
   - Interface web : `http://localhost:3000`
   - Santé de l'API : `http://localhost:8000/api/v1/health`
   - Documentation OpenAPI (Swagger) : `http://localhost:8000/docs`

4. Pour arrêter la pile :
   ```bash
   docker compose down
   ```

### Option 2 — Exécution en développement local

#### Backend FastAPI (`:8000`)

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

#### Frontend Next.js 15 (`:3000`)

```bash
cd frontend
npm install
npm run dev
```

*(Par défaut, le frontend interroge `NEXT_PUBLIC_API_URL=http://localhost:8000`.)*

#### Rafraîchissement des snapshots Parquet hors-ligne *(optionnel)*

Le script `backend/scripts/refresh_snapshots.py` met à jour les snapshots locaux de façon économe vis-à-vis du quota EODHD Free Starter (`20` requêtes/jour, saut automatique des snapshots de moins de `24h` sauf avec `--force`) :

```bash
cd backend
uv run python scripts/refresh_snapshots.py
```

Options disponibles : `--source all|yahoo|eodhd`, `--force`, `--tickers S92.DE ENR.DE`, `--yahoo-years 6`, `--eodhd-days 365`.

### Configuration et variables d'environnement

| Variable | Défaut | Description |
|---|---|---|
| `EODHD_API_KEY` | *(vide)* | Clé API EODHD optionnelle ; si absente ou quota atteint (`429`), repli automatique sur les snapshots Parquet |
| `BACKEND_CORS_ORIGINS` | `http://localhost:3000` | Origines CORS autorisées par FastAPI |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | URL de base de l'API FastAPI consommée par le frontend Next.js |

---

## Architecture du système

### Flux de données

```mermaid
flowchart LR
    subgraph Sources["Sources externes et snapshots"]
        YF["Yahoo Finance<br/>(yfinance, auto_adjust=True, 6 ans)"]
        EO["EODHD REST API<br/>(httpx, offre ~1 an, 20 req/j)"]
        SNAP["Snapshots Parquet<br/>(backend/data/snapshots/)"]
    end

    subgraph Backend["Backend FastAPI (:8000)"]
        REPO["MarketDataRepository<br/>Cache Parquet TTL (12h / 24h)<br/>+ Buffer 400J + Repli snapshot"]
        QUANT["Moteur quantitatif pur<br/>backend/app/analytics/<br/>(volatility, reconciliation, commentary)"]
        API["Routes REST /api/v1/*<br/>+ Pydantic v2<br/>+ Assainissement NaN/Inf -> null"]
    end

    subgraph Frontend["Frontend Next.js 15 (:3000)"]
        BAR["Barre de contrôle<br/>(Tickers, Période, Fenêtre, Indice, Source, Thème)"]
        TAB1["Onglet 1 : Analyse de volatilité<br/>(KPIs, Synthèse gérant, Prix/Vol, Distribution, Relatif/Drawdown)"]
        TAB2["Onglet 2 : Audit multi-sources<br/>(Portée, KPIs d'audit, Overlay/Écart pp, Top-10 bps)"]
    end

    YF --> REPO
    EO --> REPO
    SNAP -. "Repli hors-ligne / 429" .-> REPO
    REPO --> QUANT --> API
    API -- "JSON strict" --> BAR
    BAR --> TAB1
    BAR --> TAB2
```

### Points d'accès REST (`/api/v1/*`)

| Méthode & Route | Paramètres principaux | Rôle |
|---|---|---|
| `GET /api/v1/health` | — | État du service, configuration EODHD, tickers en cache et inventaire des snapshots Parquet |
| `GET /api/v1/tickers` | — | Liste des 5 actions européennes et des 2 indices de référence préconfigurés |
| `GET /api/v1/volatility/{symbol}` | `period` (`6m\|1y\|3y\|5y`), `window` (`20\|60\|252`), `source` (`yahoo\|eodhd`), `benchmark` (`^STOXX50E\|^GDAXI\|none`) | Série complète prix/volatilité, KPIs, commentaire gérant en français, histogramme et risque relatif |
| `GET /api/v1/compare-sources/{symbol}` | `window` (`20\|60`) | Audit croisé `Yahoo Finance` vs `EODHD`, écarts quotidiens en `bps`/`pp` et Top-10 des divergences |

#### Exemples rapides d'appel API

```bash
# Vérification de santé et inventaire des snapshots
curl -s http://localhost:8000/api/v1/health

# Analyse de volatilité de SMA Solar (S92.DE) sur 1 an, fenêtre 20J, face à l'EURO STOXX 50
curl -s "http://localhost:8000/api/v1/volatility/S92.DE?period=1y&window=20&source=yahoo&benchmark=%5ESTOXX50E"

# Audit multi-sources Yahoo vs EODHD sur 20J
curl -s "http://localhost:8000/api/v1/compare-sources/S92.DE?window=20"
```

### Arborescence du dépôt

```text
.
├── AGENTS.md                        # Règles d'architecture et garde-fous du projet
├── docker-compose.yml               # Orchestration backend (:8000) + frontend (:3000)
├── .env.example                     # Modèle de variables d'environnement (clé vide)
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml               # Python 3.12, FastAPI, Pandas, NumPy, pyarrow, ruff, pytest
│   ├── app/
│   │   ├── main.py                  # Factory FastAPI create_app() et CORS
│   │   ├── config.py                # Paramètres et registre TICKER_REGISTRY
│   │   ├── models/schemas.py        # Contrats Pydantic v2 et assainissement NaN/Inf
│   │   ├── providers/               # Couche I/O : yahoo.py, eodhd.py, repository.py
│   │   ├── analytics/               # Cœur quantitatif 100 % pur : volatility.py, reconciliation.py, commentary.py
│   │   └── api/routes.py            # Endpoints /api/v1/*
│   ├── data/snapshots/              # 14 fichiers Parquet (7 Yahoo + 7 EODHD) + manifest.json
│   ├── scripts/refresh_snapshots.py # Script CLI de rafraîchissement des snapshots
│   └── tests/                       # 28 tests unitaires et d'intégration FastAPI
├── frontend/
│   ├── Dockerfile
│   ├── package.json                 # Next.js 15 App Router, React 19, Tailwind CSS, Recharts
│   └── src/
│       ├── app/                     # layout.tsx, globals.css, page.tsx
│       ├── lib/                     # api.ts (AbortController), format.ts (traductions & formatage FR)
│       ├── types/volatility.ts      # Types TypeScript alignés sur les schémas Pydantic
│       └── components/              # Barre de contrôle, KPIs, graphiques Recharts et Audit multi-sources
└── e2e/
    ├── pyproject.toml               # Suite E2E isolée (pytest, httpx, playwright, ruff)
    ├── README.md                    # Documentation détaillée des 4 niveaux de tests E2E
    └── test_tier1_*.py .. test_tier4_*.py  # 157 tests boîte noire (API + UI Playwright)
```

---

## Méthodologie financière

L'ensemble des calculs financiers est isolé dans `backend/app/analytics/` sans aucune dépendance réseau, disque ou HTTP :

1. **Rendements logarithmiques quotidiens sur cours ajustés** :
   Les rendements sont calculés exclusivement sur `adj_close` (Yahoo Finance avec `auto_adjust=True`, EODHD sur `adjusted_close`), sans remplissage artificiel des valeurs manquantes :
   $$r_t = \ln\left(\frac{P_t}{P_{t-1}}\right)$$

2. **Volatilité réalisée annualisée** :
   Pour chaque fenêtre glissante $W \in \{20, 60, 252\}$ jours de bourse, l'écart-type d'échantillon (`ddof=1`) est annualisé par $\sqrt{252}$ :
   $$\sigma_W(t) = \sqrt{\frac{1}{W - 1} \sum_{i=0}^{W-1} \left(r_{t-i} - \bar{r}_t\right)^2} \times \sqrt{252}$$

3. **Volatilité intrajournalière de Parkinson et garde-fous** :
   L'estimateur de Parkinson exploite l'amplitude journalière haut-bas avec masquage explicite en `NaN` de toute séance invalide ($H_t \le 0$, $L_t \le 0$ ou $H_t < L_t$) :
   $$\sigma_{\text{Park}, W}(t) = \sqrt{\frac{252}{4\,W \ln 2} \sum_{i=0}^{W-1} \left(\ln\frac{H_{t-i}}{L_{t-i}}\right)^2}$$

4. **Buffer de chauffe de 400 jours calendaires** :
   Le référentiel charge systématiquement les données à partir de `display_start - 400 jours` avant de calculer les fenêtres glissantes jusqu'à `252J`, puis découpe la série sur `[display_start, display_end]`. Cette approche garantit l'absence de `NaN` initiaux même sur un affichage `1A` avec fenêtre `252J`.

5. **Distribution historique, centile, Z-score et régime** :
   - La distribution sur la période affichée est agrégée en **18 classes** avec repères `P25`, `P50`, `P75` et `P90` (gestion dédiée des séries constantes à un seul intervalle).
   - Le rang centile $P_{\text{pct}} \in [0, 100]$ et le Z-score $z = (\sigma_{\text{actuelle}} - \mu_\sigma) / s_\sigma$ déterminent quatre régimes affichés en français :
     - **Calme** ($P_{\text{pct}} < 25$)
     - **Normal** ($25 \le P_{\text{pct}} < 75$)
     - **Élevé** ($75 \le P_{\text{pct}} < 90$)
     - **Stress** ($P_{\text{pct}} \ge 90$, matérialisé par les bandes verticales sur le graphique principal)

6. **Structure par terme (`20J / 60J`)** :
   Le ratio $\sigma_{20\text{J}} / \sigma_{60\text{J}}$ qualifie la dynamique de court terme :
   - **En expansion** ($> 1{,}15$)
   - **En compression** ($< 0{,}85$)
   - **Stable** ($0{,}85 \le \text{ratio} \le 1{,}15$)

7. **Risque relatif, bêta 60J et drawdown** :
   - Avant tout calcul contre l'indice (`^STOXX50E` ou `^GDAXI`), les séries titre et indice sont alignées par **jointure interne stricte sur les dates `YYYY-MM-DD`** (sans *forward-fill* sur les jours fériés).
   - Ratio de volatilité relative : $\text{RelVol}_W(t) = \sigma_{\text{titre},W}(t) / \sigma_{\text{indice},W}(t)$.
   - Bêta glissant 60 séances : $\beta_{60\text{J}}(t) = \text{Cov}(r_{\text{titre}}, r_{\text{indice}}) / \text{Var}(r_{\text{indice}})$.
   - Drawdown sur cours ajustés : $DD_t = P_t / \max_{s \le t} P_s - 1$.

8. **Réconciliation multi-sources (`Yahoo Finance` vs `EODHD`)** :
   - Jointure interne stricte sur les dates communes de chevauchement avec comptage des séances propres à chaque source (`yahoo_only_dates`, `eodhd_only_dates`).
   - Écart de clôture exprimé en points de base :
     $$\Delta_{\text{bps}}(t) = \frac{P^{\text{yahoo}}_t - P^{\text{eodhd}}_t}{P^{\text{eodhd}}_t} \times 10\,000$$
   - Corrélation de Pearson $r$ sur les rendements logarithmiques quotidiens, écart de volatilité en points de pourcentage ($\text{pp} = (\sigma_{\text{yahoo}} - \sigma_{\text{eodhd}}) \times 100$) et $\text{RMSE}_\sigma$.
   - Les 10 écarts de clôture les plus importants sont classés automatiquement selon un seuil de **50 bps** : `Écart d'ajustement / dividende` ($|\Delta_{\text{bps}}| > 50\text{ bps}$) ou `Écart d'arrondi / flux` ($\le 50\text{ bps}$).

---

## Choix techniques et expérience utilisateur

- **Contrat API strict et localisation côté UI** : les routes, champs JSON et valeurs d'énumération (`Calm`, `Normal`, `Elevated`, `Stress`, `Expanding`, `Compressing`, `Stable`, `live`, `cache`, `snapshot`) respectent strictement la spécification technique, tandis que l'interface Next.js traduit chaque libellé en français (`Calme`, `Élevé`, `En expansion`, `Temps réel`, etc.) et formate les chiffres avec `tabular-nums`.
- **Résilience réseau et réactivité** : annulation automatique des requêtes obsolètes via `AbortController` lors de changements rapides de ticker/période/fenêtre, affichage d'un badge de fraîcheur (`Temps réel`, `Cache`, `Snapshot`), et gestion gracieuse du mode dégradé sans clé EODHD ni ticker non mappable (`comparison_available: false`).
- **Ergonomie desk actions** : thèmes sombre et clair persistés, graphiques Recharts synchronisés avec infobulles détaillées, tri dynamique du tableau Top-10 des écarts et mise en page responsive bureau/mobile.

---

## Limites connues et compromis

- **Profondeur et quota EODHD Free Starter (~1 an, 20 requêtes/jour)** : l'offre gratuite EODHD plafonne l'historique à environ un an glissant et limite le volume d'appels quotidiens. L'application bride donc automatiquement la période à `1A` lorsque la source `EODHD` est sélectionnée (avec message d'information dédié) et s'appuie sur un cache disque Parquet de `24h` ainsi que sur les snapshots locaux. Sur `1A`, une fenêtre `252J` ne dispose pas d'historique suffisant côté EODHD et affiche un état explicite.
- **Latence ou limitation `yfinance` (`HTTP 429`)** : l'API Yahoo Finance n'étant pas officielle, des ralentissements ou refus temporaires peuvent survenir. Un cache Parquet de `12h` et le basculement automatique sur les snapshots embarqués assurent la continuité de service (`Badge Snapshot`).
- **Absence de *forward-fill* entre calendriers boursiers** : lors des comparaisons entre Xetra (`S92.DE`, `ENR.DE`, `SAP.DE`, `^GDAXI`) et Euronext / STOXX (`SU.PA`, `TTE.PA`, `^STOXX50E`), les jours fériés propres à une place sont exclus par jointure interne stricte afin d'éviter d'introduire des rendements nuls artificiels qui biaiseraient la volatilité et le bêta.
- **Volatilité réalisée uniquement** : les métriques présentées mesurent la volatilité historique constatée sur les cours de clôture et amplitudes journalières ; elles n'intègrent pas de volatilité implicite issue des marchés d'options.
- **Mise à l'échelle OHLC côté EODHD** : EODHD fournissant des cours `open`/`high`/`low` non ajustés aux opérations sur titres aux côtés de `adjusted_close`, ces trois bornes sont remises à l'échelle proportionnellement par le facteur `adj_close / close` afin de préserver la cohérence de l'estimateur de Parkinson lors des détachements de dividendes ou divisions de nominal.

---

## Approche qualité et vérification

Le projet s'appuie sur une pyramide de tests complète couvrant la logique mathématique, l'API REST et l'interface navigateur :

- **Backend (`backend/tests/`, 28 tests `pytest`)** : validation sur séries synthétiques constantes ($\sigma = 0$), séries analytiques $\pm 1\,\%$ (vérification de $\sqrt{252}$ et `ddof=1`), estimateur de Parkinson avec lignes invalides, garantie zéro-`NaN` sur `1y` avec fenêtre `252J` grâce au buffer de `400J`, alignement sans *forward-fill* sur jours fériés asymétriques, injection de configuration via `create_app(settings=...)` et repli hors-ligne sur snapshots Parquet.
- **Frontend (`frontend/`)** : vérification stricte TypeScript (`tsc --noEmit`), ESLint (`next lint`) et build de production Next.js (`next build`).
- **Suite E2E boîte noire (`e2e/`, 157 tests `pytest` + `Playwright`)** : couverture en 4 niveaux (`tier1` fonctionnalités de base, `tier2` cas limites et responsive mobile, `tier3` matrices combinatoires 2-way API & UI, `tier4` 7 parcours complets de gérant de portefeuille en modes sombre et clair, avec blocage de tout appel navigateur direct vers Yahoo/EODHD).

### Commandes de vérification

```bash
# 1. Qualité et tests du backend (28 tests)
cd backend
uv run ruff check .
uv run pytest -v

# 2. Typage, lint et build de production du frontend
cd ../frontend
npm run typecheck
npm run lint
npm run build

# 3. Pile complète Docker Compose et contrôle de santé
cd ..
docker compose up --build -d
# Vérifier GET http://localhost:8000/api/v1/health -> HTTP 200 {"status": "ok", ...}
# Vérifier http://localhost:3000 -> HTTP 200

# 4. Suite E2E boîte noire contre la pile démarrée (157 tests)
uv run --project e2e ruff check e2e/
uv run --project e2e pytest e2e/ -v
```

---

*Outil interne d'aide à la décision quantitative — les calculs présentés reposent sur la volatilité historique réalisée et ne constituent pas un conseil en investissement.*
