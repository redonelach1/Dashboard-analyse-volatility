# Project Rules: Volatility Desk — European Equity Volatility Dashboard

## Architecture
- Monorepo in workspace root: `backend/` (Python 3.12, FastAPI, Pydantic v2, Pandas, NumPy, yfinance, httpx, pyarrow) and `frontend/` (Next.js 15 App Router, TypeScript, Tailwind CSS, shadcn/ui, Recharts).
- Keep all financial calculations 100% pure inside `backend/app/analytics/` (`volatility.py`, `reconciliation.py`, `commentary.py`) with zero FastAPI, HTTP, yfinance, or filesystem I/O imports.
- Never fetch external market APIs from Next.js; all data flows through FastAPI `/api/v1/*`.
- Preserve `Test technique - Sanso Longchamp AM.md` and `volatility_dashboard_technical_specification.md` untouched.

## Financial & Data Integrity Guardrails
- Compute all returns and volatility strictly on adjusted close (`adj_close`, `auto_adjust=True`).
- Annualize daily log-return volatility strictly with `sqrt(252)` and sample standard deviation (`ddof=1`).
- Parkinson intraday volatility uses `sqrt(252 / (4 * W * ln(2)) * sum((ln(H / L))^2))` and masks invalid rows (`high <= 0`, `low <= 0`, `high < low`) to `NaN`.
- Fetch at least 400 calendar days prior to `display_start` so rolling windows up to `252D` have zero leading `NaN`s after slicing to `[display_start, display_end]`.
- Inner-join dates strictly on timezone-naive `YYYY-MM-DD` before computing benchmark relative volatility, `60D` beta, or Yahoo-vs-EODHD spreads; never forward-fill across holiday mismatches.
- Never crash when `EODHD_API_KEY` is missing/empty or upstream APIs fail or rate-limit (HTTP 429); fall back automatically to `backend/data/snapshots/` (or stale cache) and return `data_status="snapshot"`.
- Never hardcode mock price arrays or commit secrets in `.env.example` or source code; real snapshots are generated via `backend/scripts/refresh_snapshots.py`.

## French Localization Boundary
- **Keep Spec-Exact:** All API paths (`/api/v1/*`), query parameter names/values (`6m|1y|3y|5y`, `20|60|252`, `yahoo|eodhd`, `^STOXX50E|^GDAXI|none`), JSON field names, JSON enum strings (`Calm`, `Normal`, `Elevated`, `Stress`, `Expanding`, `Compressing`, `Stable`, `Adjustment/Dividend Delta`, `Rounding/Feed Spread`, `live`, `cache`, `snapshot`), brand name `Volatility Desk`, and ticker symbols (`S92.DE`, `ENR.DE`, etc.).
- **Must Be in French:** `summary_text`, `meta.notice`, `meta.scope_note`, `reason`, HTTP error details, all user-facing UI labels, tabs, KPI titles, buttons, badges, tooltips, table headers, `Aujourd'hui` marker, financial disclosure footer, and `README.md`. Map spec-exact JSON enum values to French display labels in the frontend.

## Verification Standards
- Backend edits require `cd backend && uv run ruff check . && uv run pytest -v` to pass.
- Frontend edits require `cd frontend && npm run typecheck && npm run lint && npm run build` to pass.
- Full-stack release verification uses `.agents/skills/verify-release/SKILL.md` (`docker compose up --build` and `GET /api/v1/health` returning `200 OK`).
