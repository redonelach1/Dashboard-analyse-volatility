# Technical Specification: European Equity Volatility Dashboard

## 1. Project Overview & Objectives

### Purpose
Build an end-to-end web application enabling an equity portfolio manager (*gérant de portefeuille*) to rapidly evaluate the historical and current realized volatility of listed European equities.

### Core Portfolio Manager Questions
Within seconds of loading the dashboard, the user must be able to answer:
1. **Volatility Evolution:** How has the stock's volatility level evolved over time across short-, medium-, and long-term horizons?
2. **Historical Context & Anomaly Detection:** Is the current volatility regime unusual relative to the stock's own history and a European market benchmark?
3. **Data Reliability (Dual-Source Audit):** How consistent are market prices and derived volatility metrics across two independent financial data providers?

### Scope & Default Universe
- **Primary Demo Stocks:** SMA Solar Technology (`S92.DE`) and Siemens Energy (`ENR.DE`).
- **Additional Quick-Pick European Peers:** Schneider Electric (`SU.PA`), SAP (`SAP.DE`), TotalEnergies (`TTE.PA`).
- **European Benchmarks:** EURO STOXX 50 (`^STOXX50E`) and DAX (`^GDAXI`).
- **Custom Input:** Users can query any valid European equity symbol supported by the primary provider.

---

## 2. Tech Stack & Monorepo Architecture

### Technology Choices
- **Backend:** Python 3.12, FastAPI, Pydantic v2, Pandas, NumPy, `yfinance`, `httpx`, `pyarrow` (Parquet), `pytest`, `ruff`.
- **Frontend:** Next.js (App Router, TypeScript), Tailwind CSS, `shadcn/ui`, `shadcn/ui Charts` (Recharts), Lucide Icons.
- **Orchestration:** Docker & Docker Compose (single-command startup for reviewers).

### Repository Directory Tree
```text
volatility-dashboard/
├── AGENTS.md                          # Always-on workspace rules for Google Antigravity
├── SPEC.md                            # Master technical specification (this file)
├── docker-compose.yml                 # Launches backend (:8000) and frontend (:3000)
├── .env.example                       # Template for EODHD_API_KEY and API URLs
├── README.md                          # Setup, financial methodology, AI usage & limits
├── .agents/
│   ├── rules/
│   │   ├── backend-quant.md           # Scoped glob rule: backend/**/*.py
│   │   └── frontend-ui.md             # Scoped glob rule: frontend/**/*.{ts,tsx}
│   └── skills/
│       └── verify-release/
│           └── SKILL.md               # Repeatable lint + test + build verification
├── backend/
│   ├── pyproject.toml                 # Dependencies, ruff & pytest config
│   ├── Dockerfile
│   ├── scripts/
│   │   └── refresh_snapshots.py       # CLI script to populate offline Parquet snapshots
│   ├── data/
│   │   ├── cache/                     # Disk TTL cache (gitignored)
│   │   └── snapshots/                 # Committed Parquet snapshots (Yahoo + EODHD)
│   ├── app/
│   │   ├── main.py                    # FastAPI initialization, CORS, router mounting
│   │   ├── config.py                  # Settings, env vars, ticker & benchmark registry
│   │   ├── models/
│   │   │   └── schemas.py             # Strict Pydantic v2 response contracts
│   │   ├── providers/
│   │   │   ├── base.py                # MarketDataProvider ABC & canonical OHLCV schema
│   │   │   ├── yahoo.py               # yfinance adapter (auto_adjust, MultiIndex fix)
│   │   │   ├── eodhd.py               # EODHD REST API adapter (httpx)
│   │   │   └── repository.py          # Disk TTL caching + automatic snapshot fallback
│   │   ├── analytics/
│   │   │   ├── volatility.py          # Pure NumPy/Pandas financial calculations
│   │   │   ├── reconciliation.py      # Dual-source alignment & spread audit
│   │   │   └── commentary.py          # Deterministic PM risk brief generator
│   │   └── api/
│   │       └── routes.py              # REST endpoints (/api/v1/...)
│   └── tests/
│       ├── test_volatility.py         # Synthetic math, NaN, and warm-up slicing tests
│       ├── test_reconciliation.py     # Date alignment & bps/pp divergence tests
│       └── test_repository.py         # Cache hit & offline snapshot fallback tests
└── frontend/
    ├── package.json
    ├── Dockerfile
    ├── components.json                # shadcn/ui configuration
    └── src/
        ├── app/
        │   ├── layout.tsx             # Inter + JetBrains Mono fonts, ThemeProvider
        │   ├── globals.css            # Tailwind + shadcn --chart-1..5 CSS variables
        │   └── page.tsx               # Main dashboard shell & state management
        ├── lib/
        │   ├── api.ts                 # Typed fetch wrapper for FastAPI endpoints
        │   └── format.ts              # Percentage, bps, ratio, currency & date formatters
        ├── types/
        │   └── volatility.ts          # TypeScript interfaces mirroring Pydantic schemas
        └── components/
            ├── ui/                    # shadcn primitives (card, tabs, chart, table...)
            ├── control-bar.tsx        # Ticker, horizon, window, benchmark, source controls
            ├── kpi-strip.tsx          # 4 executive risk cards + regime badge
            ├── risk-summary.tsx       # 2-sentence automated PM risk brief banner
            ├── price-vol-chart.tsx    # Synchronized Price + Rolling Vol chart
            ├── distribution-chart.tsx # Historical volatility histogram with "Today" marker
            ├── relative-risk-chart.tsx# Benchmark vol comparison & underwater drawdown
            └── source-audit-tab.tsx   # Yahoo vs. EODHD overlay, spread & discrepancy table
```

---

## 3. Data Pipeline & Multi-Source Strategy

### Provider Matrix

| Provider | Role | European Symbol Format | Free-Tier Constraints & Handling |
| :--- | :--- | :--- | :--- |
| **Yahoo Finance** (`yfinance`) | Primary feed (deep history up to 5Y+) | `S92.DE`, `ENR.DE`, `^STOXX50E`, `^GDAXI` | Unofficial API; must force `auto_adjust=True`, flatten any `MultiIndex` columns, strip timezones, and cache on disk for **12 hours**. |
| **EODHD REST API** (`httpx`) | Secondary comparison feed | `S92.XETRA`, `ENR.XETRA`, `GDAXI.INDX` | Free Starter tier limits calls to **20/day** and history to the **trailing 1 year**. Cache responses on disk for **24 hours** to protect quota. |
| **Parquet Snapshots** | Offline fallback | All pre-configured defaults | Committed in `backend/data/snapshots/`. Loaded automatically if `EODHD_API_KEY` is unset, quota is exhausted, or network fails. |

### Pre-Configured Ticker Registry (`backend/app/config.py`)

| Display Name | Sector | Currency | Yahoo Symbol | EODHD Symbol | Type |
| :--- | :--- | :--- | :--- | :--- | :--- |
| SMA Solar Technology | Renewable Energy | EUR | `S92.DE` | `S92.XETRA` | Equity (Default) |
| Siemens Energy | Energy Technology | EUR | `ENR.DE` | `ENR.XETRA` | Equity (Default) |
| Schneider Electric | Industrials | EUR | `SU.PA` | `SU.PA` | Equity |
| SAP SE | Technology | EUR | `SAP.DE` | `SAP.XETRA` | Equity |
| TotalEnergies | Energy | EUR | `TTE.PA` | `TTE.PA` | Equity |
| EURO STOXX 50 | European Index | EUR | `^STOXX50E` | `STOXX50E.INDX` | Benchmark |
| DAX | German Index | EUR | `^GDAXI` | `GDAXI.INDX` | Benchmark |

### Canonical OHLCV Data Contract
Every provider adapter must return a normalized `pandas.DataFrame` indexed by timezone-naive date (`YYYY-MM-DD`, sorted ascending, deduplicated) with strictly positive prices and float64 columns:
- `open`
- `high`
- `low`
- `close`
- `adj_close`
- `volume`

### Resilience & Data Hygiene Rules
1. **Warm-Up Buffer Rule:** Whenever the user requests display range `[display_start, display_end]`, the data layer must fetch from `display_start - 400 calendar days` so rolling calculations up to $W = 252$ trading days have zero leading `NaN` gaps after slicing to the display window.
2. **Corporate Action Integrity:** All return and volatility calculations must operate on `adj_close` (split- and dividend-adjusted) to prevent artificial price drops from distorting realized volatility.
3. **Strict Trading-Day Alignment:** Before computing stock-vs-benchmark ratios, beta, or Yahoo-vs-EODHD spreads, perform an exact inner join on `YYYY-MM-DD` dates. Never forward-fill across holiday mismatches to avoid injecting zero-return days.
4. **Graceful Degradation:** Every API response carries a `data_status` field (`"live"`, `"cache"`, or `"snapshot"`) and `as_of_date`. If a custom ticker is unavailable on EODHD, return the primary Yahoo analytics normally and report `comparison_available: false` with a clear reason in the audit tab.

---

## 4. Quantitative & Financial Analytics Engine

All functions inside `backend/app/analytics/` must be **100% pure** (no FastAPI, HTTP, or file I/O imports) for deterministic unit testing.

### 4.1 Realized Volatility & Core Risk Formulas (`volatility.py`)

1. **Daily Log Returns:**
   $$r_t = \ln\left(\frac{P_t}{P_{t-1}}\right)$$
   where $P_t$ is the adjusted closing price on trading day $t$.

2. **Annualized Rolling Realized Volatility** (for $W \in \{20, 60, 252\}$ trading days, using sample standard deviation with $\text{ddof} = 1$):
   $$\sigma_W(t) = \sqrt{\frac{1}{W - 1} \sum_{i=0}^{W-1} \left(r_{t-i} - \bar{r}_t\right)^2} \times \sqrt{252}$$

3. **Parkinson Intraday High-Low Volatility** (secondary estimator using daily range):
   $$\sigma_{\text{Park}, W}(t) = \sqrt{\frac{252}{4 W \ln 2} \sum_{i=0}^{W-1} \left(\ln\frac{H_{t-i}}{L_{t-i}}\right)^2}$$
   *(Guard against invalid rows where $H_t \le 0$, $L_t \le 0$, or $H_t < L_t$.)*

4. **Historical Regime Assessment** (evaluated over the selected display horizon):
   - **Percentile Rank ($P_{\text{pct}} \in [0, 100]$):** Percentage of historical observations of $\sigma_W$ less than or equal to the latest value $\sigma_{\text{current}}$.
   - **Z-Score:**
     $$z_{\text{current}} = \frac{\sigma_{\text{current}} - \mu_\sigma}{s_\sigma}$$
   - **Regime Classification:**
     - `Calm`: $P_{\text{pct}} < 25$
     - `Normal`: $25 \le P_{\text{pct}} < 75$
     - `Elevated`: $75 \le P_{\text{pct}} < 90$
     - `Stress`: $P_{\text{pct}} \ge 90$
   - **Term-Structure Ratio:**
     $$\text{Term Ratio} = \frac{\sigma_{20\text{D}}}{\sigma_{60\text{D}}}$$
     - `Expanding` if ratio $> 1.15$
     - `Compressing` if ratio $< 0.85$
     - `Stable` otherwise

5. **Complementary Risk Context:**
   - **Drawdown Series & Max Drawdown:**
     $$DD_t = \frac{P_t}{\max_{s \le t} P_s} - 1, \qquad \text{MaxDD} = \min_t DD_t$$
   - **Relative Volatility vs. Benchmark:**
     $$\text{RelVol}_W(t) = \frac{\sigma_{\text{stock}, W}(t)}{\sigma_{\text{bench}, W}(t)}$$
   - **Rolling $60\text{D}$ Beta vs. Benchmark:**
     $$\beta_{60\text{D}}(t) = \frac{\text{Cov}(r_{\text{stock}}, r_{\text{bench}})}{\text{Var}(r_{\text{bench}})}$$

### 4.2 Dual-Source Reconciliation (`reconciliation.py`)
Inner-join **Yahoo Finance** and **EODHD** over their common date range (typically trailing 1 year under EODHD Free Starter):
- **Coverage Audit:** `overlap_start`, `overlap_end`, `shared_days`, `yahoo_only_dates[]`, `eodhd_only_dates[]`.
- **Daily Close Divergence (basis points):**
  $$\Delta_{\text{bps}}(t) = \frac{P^{\text{yahoo}}_t - P^{\text{eodhd}}_t}{P^{\text{eodhd}}_t} \times 10000$$
  Compute `mean_abs_close_diff_bps`, `max_abs_close_diff_bps`, and return the **top 10 most divergent dates** with heuristic cause flags (e.g., `"Adjustment/Dividend Delta"` if $> 50\text{ bps}$, `"Rounding/Feed Spread"` otherwise).
- **Return & Volatility Consistency:**
  - Pearson correlation $r$ of aligned daily log returns.
  - Current rolling volatility spread in percentage points: $\Delta\sigma = (\sigma^{\text{yahoo}} - \sigma^{\text{eodhd}}) \times 100$.
  - Volatility RMSE across the overlapping rolling series:
    $$\text{RMSE}_\sigma = \sqrt{\frac{1}{N} \sum_{t=1}^{N} \left(\sigma^{\text{yahoo}}_t - \sigma^{\text{eodhd}}_t\right)^2}$$

### 4.3 Deterministic PM Risk Brief (`commentary.py`)
Generate a concise, factual 2-sentence summary strictly from computed metrics (no LLM call required at runtime):
> *Example:* "Siemens Energy's 20D realized volatility stands at 41.2% (84th percentile over 3Y, $+1.1\sigma$ vs. mean), placing it in an **Elevated** regime. Short-term volatility is expanding above its 60D trend ($1.18\times$) and currently runs at $2.6\times$ the EURO STOXX 50."

---

## 5. Backend REST API Specification

Base prefix: `/api/v1`

### 5.1 Endpoints

| Method | Path | Query Parameters | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | — | Returns service status, whether `EODHD_API_KEY` is configured, cached tickers, and latest snapshot timestamp. |
| `GET` | `/api/v1/tickers` | — | Returns pre-configured European equities and benchmark metadata. |
| `GET` | `/api/v1/volatility/{symbol}` | `period` (`6m\|1y\|3y\|5y`, default `3y`)<br>`window` (`20\|60\|252`, default `20`)<br>`source` (`yahoo\|eodhd`, default `yahoo`)<br>`benchmark` (`^STOXX50E\|^GDAXI\|none`, default `^STOXX50E`) | Returns full KPIs, risk brief, time-series array, and historical volatility distribution bins. |
| `GET` | `/api/v1/compare-sources/{symbol}` | `window` (`20\|60`, default `20`) | Compares Yahoo Finance vs. EODHD over their overlapping date range and returns audit metrics, overlay series, and top discrepancies. |

### 5.2 Key Response Contracts (`backend/app/models/schemas.py`)

#### `VolatilityResponse`
```json
{
  "meta": {
    "symbol": "ENR.DE",
    "name": "Siemens Energy",
    "currency": "EUR",
    "source": "yahoo",
    "data_status": "live",
    "as_of_date": "2026-11-26",
    "period": "3y",
    "window": 20,
    "benchmark": "^STOXX50E",
    "notice": null
  },
  "kpis": {
    "current_vol": 0.412,
    "vol_1m_change": 0.048,
    "vol_20d": 0.412,
    "vol_60d": 0.349,
    "vol_252d": 0.381,
    "parkinson_vol": 0.398,
    "percentile": 84.2,
    "z_score": 1.12,
    "regime": "Elevated",
    "term_ratio": 1.18,
    "term_trend": "Expanding",
    "hist_min": 0.194,
    "hist_median": 0.335,
    "hist_max": 0.682,
    "current_drawdown": -0.074,
    "max_drawdown": -0.421,
    "relative_vol": 2.61,
    "beta_60d": 1.42
  },
  "summary_text": "...",
  "series": [
    {
      "date": "2026-11-26",
      "adj_close": 48.20,
      "log_return": 0.0124,
      "vol_primary": 0.412,
      "vol_20d": 0.412,
      "vol_60d": 0.349,
      "vol_252d": 0.381,
      "parkinson_vol": 0.398,
      "drawdown": -0.074,
      "bench_vol": 0.158,
      "relative_vol": 2.61,
      "is_stress": false
    }
  ],
  "distribution": {
    "bins": [
      { "bin_start": 0.20, "bin_end": 0.25, "count": 42, "regime": "Calm" }
    ],
    "p25": 0.271,
    "p50": 0.335,
    "p75": 0.402,
    "p90": 0.489,
    "current_value": 0.412
  }
}
```

#### `SourceComparisonResponse`
```json
{
  "meta": {
    "symbol": "ENR.DE",
    "yahoo_symbol": "ENR.DE",
    "eodhd_symbol": "ENR.XETRA",
    "yahoo_status": "live",
    "eodhd_status": "snapshot",
    "window": 20,
    "scope_note": "Overlap reflects EODHD Free Starter 1-year history depth."
  },
  "audit": {
    "overlap_start": "2025-11-27",
    "overlap_end": "2026-11-26",
    "shared_days": 251,
    "yahoo_only_dates": [],
    "eodhd_only_dates": [],
    "return_correlation": 0.9994,
    "mean_abs_close_diff_bps": 4.2,
    "max_abs_close_diff_bps": 18.7,
    "current_vol_diff_pp": 0.14,
    "vol_rmse_pp": 0.21
  },
  "series": [
    {
      "date": "2026-11-26",
      "yahoo_close": 48.20,
      "eodhd_close": 48.19,
      "close_diff_bps": 2.07,
      "yahoo_vol": 0.412,
      "eodhd_vol": 0.4106,
      "vol_diff_pp": 0.14
    }
  ],
  "top_discrepancies": [
    {
      "date": "2026-05-14",
      "yahoo_close": 39.42,
      "eodhd_close": 39.35,
      "close_diff_bps": 17.79,
      "flag": "Rounding/Feed Spread"
    }
  ]
}
```

### 5.3 Backend Test Requirements (`pytest`)
- **Synthetic Constant Series:** Constant price yields $\sigma = 0.0$ and zero `NaN`s after warm-up.
- **Known Analytical Return Series:** Alternating $+1\%$ / $-1\%$ log returns match exact expected annualized volatility with $\sqrt{252}$ and $\text{ddof} = 1$.
- **Warm-Up Window Guarantee:** Requesting a `1y` period with `252D` rolling window returns non-null volatility from day 1 of the display range.
- **Holiday Alignment:** Two misaligned date indexes produce exact inner-join alignment and accurately list `yahoo_only_dates` and `eodhd_only_dates`.
- **Offline Fallback:** Unsetting `EODHD_API_KEY` or simulating HTTP 429 cleanly serves Parquet snapshots with `data_status="snapshot"`.

---

## 6. Frontend Specification (Next.js App Router + shadcn/ui)

### 6.1 Setup & Components
Initialize Next.js with TypeScript + Tailwind CSS and install required shadcn/ui primitives:
```bash
npx shadcn@latest init
npx shadcn@latest add chart card tabs select badge table switch tooltip skeleton separator input button
```

### 6.2 Visual & UX Guidelines
- **Theme:** Institutional asset-management aesthetic using neutral Slate surfaces, hairline `1px` borders, default dark mode with a light-mode toggle.
- **Typography:** `Inter` for labels/UI and `JetBrains Mono` with `tabular-nums` on every KPI, axis tick, tooltip number, and table cell.
- **Chart Tokens:** Use shadcn/ui `ChartContainer` and `ChartTooltipContent` mapped to `--chart-1` through `--chart-5`.
- **Regime Badge Palette:**
  - `Calm`: Emerald (`emerald-500`)
  - `Normal`: Slate/Sky (`sky-500`)
  - `Elevated`: Amber (`amber-500`)
  - `Stress`: Rose (`rose-500`)
- **Explicit Financial Disclosure:** Include a subtle footer note clarifying that all volatility metrics represent **realized (historical) volatility** based on daily log returns annualized with $\sqrt{252}$, not options-implied volatility.

### 6.3 Layout & Component Breakdown

#### Sticky Header & Control Bar (`control-bar.tsx`)
- Brand header: **Volatility Desk** (*European Equity Risk Monitor*).
- Instant quick-select pills for **SMA Solar (`S92.DE`)** and **Siemens Energy (`ENR.DE`)**, plus a selector/input for European peers or custom Yahoo tickers.
- Segmented controls for:
  - **Period:** `6M`, `1Y`, `3Y`, `5Y` (auto-clamps or notifies if `source=eodhd` is selected beyond `1Y`).
  - **Rolling Window:** `20D`, `60D`, `252D`.
  - **Benchmark:** `EURO STOXX 50`, `DAX`, `None`.
  - **Primary Source:** `Yahoo Finance`, `EODHD`.
- **Data Freshness Badge:** Shows `Live`, `Cached`, or `Snapshot` with tooltip displaying the exact `as_of_date`.

#### Tab 1: Volatility Analysis (Portfolio Manager View)
1. **Row 1 — 4-Card Executive KPI Strip (`kpi-strip.tsx`):**
   - **Card 1 — Current Realized Vol:** Primary `{window}D` volatility percentage, 1-month change badge, and `20D/60D` term-structure badge (`Expanding` / `Compressing` / `Stable`).
   - **Card 2 — Historical Regime:** Color-coded regime `Badge` (`Calm` / `Normal` / `Elevated` / `Stress`), exact percentile rank (e.g., `84th pct over 3Y`), and compact visual gauge bar.
   - **Card 3 — Z-Score & Range:** Z-score vs. selected lookback mean (e.g., `$+1.12\sigma$`) with `Min / Median / Max` sub-caption.
   - **Card 4 — Benchmark & Drawdown:** Relative volatility multiple (e.g., `2.6x EURO STOXX 50`), $60\text{D}$ Beta, and Current / Max Drawdown.
2. **Row 2 — Automated Risk Brief (`risk-summary.tsx`):**
   - Full-width slim banner displaying `summary_text` returned by the backend.
3. **Row 3 — Synchronized Price & Volatility Evolution (`price-vol-chart.tsx`):**
   - **Top Panel:** Adjusted Close Price area chart with subtle rose background bands (`ReferenceArea`) highlighting historical `Stress` periods ($P_{\text{pct}} \ge 90$).
   - **Bottom Panel:** Primary rolling volatility curve overlaid with the $60\text{D}$ trend line, dashed horizontal reference lines for Historical Median (`P50`) and Stress Threshold (`P90`), and a `Switch` toggle to overlay **Parkinson High-Low Vol**.
4. **Row 4 — Two-Column Contextual Analytics:**
   - **Left (`distribution-chart.tsx`):** Historical volatility histogram colored by regime band, featuring a bold vertical `ReferenceLine` labeled **Today** and shaded P25–P75 interquartile range.
   - **Right (`relative-risk-chart.tsx`):** Mini-tabbed card switching between **Stock vs. Benchmark Volatility** (dual curves + relative ratio tooltip) and **Underwater Drawdown** (negative shaded area chart).

#### Tab 2: Dual-Source Data Audit (`source-audit-tab.tsx`)
1. **Scope Banner:** Explains the Yahoo Finance vs. EODHD comparison window (trailing 1-year overlap) and displays both feeds' live/cache/snapshot status badges.
2. **4 Audit KPI Cards:**
   - Shared Trading Days & Missing Sessions count
   - Daily Return Correlation ($r$)
   - Mean / Max Adjusted Close Spread (bps)
   - Current Volatility Delta (pp) & RMSE (pp)
3. **Dual-Feed Overlay & Spread Charts:**
   - Top chart: Yahoo Finance vs. EODHD rolling volatility curves plotted on shared axes.
   - Bottom mini bar chart: Daily volatility spread (`Yahoo - EODHD` in percentage points).
4. **Discrepancy Table:**
   - Sortable shadcn `Table` showing the top 10 sessions by absolute close divergence (`Date`, `Yahoo Adj Close`, `EODHD Adj Close`, `Diff (bps)`, `Diagnostic Flag`).

---

## 7. Packaging & Reviewer Handoff

### Environment Variables (`.env.example`)
```bash
# Optional: EODHD Free Starter key (falls back to bundled Parquet snapshots if omitted)
EODHD_API_KEY=

# Backend & Frontend URLs
BACKEND_CORS_ORIGINS=http://localhost:3000
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Docker Compose (`docker-compose.yml`)
- `backend` service: builds `backend/Dockerfile`, exposes `8000`, mounts `.env` if present, includes healthcheck on `/api/v1/health`.
- `frontend` service: builds `frontend/Dockerfile`, exposes `3000`, depends on `backend`, passes `NEXT_PUBLIC_API_URL`.

### `README.md` Required Sections
1. **Quick Start:** 1-command `docker compose up --build` and local dev commands (`uvicorn` + `npm run dev`).
2. **Architecture & Data Pipeline:** Diagram covering Yahoo Finance, EODHD, TTL cache, and Parquet snapshot fallback.
3. **Financial Methodology:** Formulas for log returns, $\sqrt{252}$ annualized realized vol, Parkinson vol, regime percentiles, Z-score, drawdown, and benchmark beta.
4. **Known Limitations & Trade-offs:** Realized vs. options-implied volatility, EODHD 1Y free-tier overlap cap, unofficial `yfinance` rate-limit mitigation via caching/snapshots.
5. **AI Usage & Verification Approach:** Brief explanation of how AI tools were directed with strict specs, pure-function isolation, and synthetic unit tests to prevent financial math errors.

---

## 8. Google Antigravity Implementation Playbook

### Step 0 — Starter `AGENTS.md` (Place in Repo Root)
```markdown
# Project Rules: European Equity Volatility Dashboard

## Architecture
- Monorepo: `backend/` (Python 3.12, FastAPI, Pandas, NumPy, yfinance, httpx) and `frontend/` (Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui + Recharts).
- Keep all financial calculations 100% pure inside `backend/app/analytics/` with zero HTTP, FastAPI, or filesystem dependencies.
- Never fetch external market APIs from Next.js; all data flows through FastAPI `/api/v1/*`.

## Financial & Data Integrity Guardrails
- Always compute returns and volatility on adjusted close (`adj_close`, `auto_adjust=True`).
- Annualize daily volatility strictly with `sqrt(252)` and sample standard deviation (`ddof=1`).
- Fetch at least 400 calendar days prior to `display_start` so rolling windows (up to 252D) have zero leading NaNs after slicing.
- Inner-join dates strictly on naive `YYYY-MM-DD` before computing benchmark ratios, betas, or Yahoo-vs-EODHD spreads.
- Never crash when `EODHD_API_KEY` is missing or upstream APIs rate-limit; fall back to `backend/data/snapshots/` and return `data_status="snapshot"`.

## Verification Standards
- Backend edits require `pytest` and `ruff check` to pass.
- Frontend edits require `npm run typecheck` and `npm run build` to pass.
- Never hardcode fake/mock price arrays in production code; use live feeds or real Parquet snapshots generated via `backend/scripts/refresh_snapshots.py`.
```

### Scoped Workspace Rules (`.agents/rules/`)
- **`.agents/rules/backend-quant.md`** (`trigger: glob`, `globs: ["backend/**/*.py"]`): Enforce strict Pydantic v2 models, vectorized Pandas/NumPy operations, no silent `fillna(0)` on returns, explicit `NaN` handling before JSON serialization (converting `np.nan` to `None`), and `pytest` coverage for every new indicator.
- **`.agents/rules/frontend-ui.md`** (`trigger: glob`, `globs: ["frontend/**/*.{ts,tsx}"]`): Enforce shadcn/ui primitives, `tabular-nums` on numeric outputs, proper `Skeleton` loading states, responsive `ChartContainer` sizing, and strict TypeScript types matching `backend/app/models/schemas.py`.

### Phased `/plan` Execution Sequence
Run each phase in a dedicated Antigravity session using `/plan` and review the Implementation Plan artifact before approving execution:

1. **Phase 1 — Workspace Scaffolding:** Create `AGENTS.md`, `.agents/rules/backend-quant.md`, `.agents/rules/frontend-ui.md`, `.agents/skills/verify-release/SKILL.md`, folder structure, `pyproject.toml`, `.env.example`, and `docker-compose.yml`.
2. **Phase 2 — Dual-Source Data Layer & Snapshots:** Implement `backend/app/config.py`, `providers/` (`base.py`, `yahoo.py`, `eodhd.py`, `repository.py`), and `scripts/refresh_snapshots.py`. Run the snapshot script once locally to commit Parquet files for `S92`, `ENR`, `^STOXX50E`, and `^GDAXI`.
3. **Phase 3 — Analytics Engine, API & Tests:** Implement `analytics/` (`volatility.py`, `reconciliation.py`, `commentary.py`), `models/schemas.py`, `api/routes.py`, `main.py`, and `tests/`. Verify all tests and `ruff check` pass.
4. **Phase 4 — Next.js + shadcn/ui Dashboard:** Scaffold `frontend/`, build the typed API client, control bar, Tab 1 (Volatility Analysis), and Tab 2 (Dual-Source Data Audit). Verify `npm run typecheck` and `npm run build`.
5. **Phase 5 — Visual Audit & Handoff:** Launch with `docker compose up --build`, inspect both tabs across SMA Solar and Siemens Energy in dark and light modes via Antigravity's browser verification, confirm zero console errors, and finalize `README.md`.