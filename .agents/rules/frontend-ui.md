---
trigger: glob
globs: ["frontend/**/*.{ts,tsx}"]
---

# Frontend UI & TypeScript Rules

1. **Architecture & Data Flow:**
   - Use Next.js 15 App Router, strict TypeScript, Tailwind CSS, `shadcn/ui` primitives, and Recharts (`ChartContainer`, `ChartTooltipContent`).
   - Never call Yahoo Finance, EODHD, or any external market API directly from the browser or Next.js routes; fetch exclusively from FastAPI (`NEXT_PUBLIC_API_URL`) via `src/lib/api.ts` with `AbortController` cancellation on rapid control changes.
   - Keep market data fetching client-side (`"use client"`) so `NEXT_PUBLIC_API_URL=http://localhost:8000` resolves consistently in local dev and Docker Compose.
2. **Type Safety:**
   - Keep `src/types/volatility.ts` strictly aligned with `backend/app/models/schemas.py` (all nullable KPI and series fields typed as `number | null` / `string | null`).
3. **Visual & Typography Standards:**
   - Default to institutional Slate dark mode (`class` strategy) with a working light-mode toggle and `--chart-1`..`--chart-5` CSS tokens.
   - Use `Inter` for UI copy and `JetBrains Mono` with `tabular-nums` on every KPI value, chart axis tick, tooltip number, and table cell.
   - Render `Skeleton` loading states during fetches and graceful unavailable alerts when `comparison_available === false`.
4. **French Localization Boundary:**
   - All user-facing labels, tabs, KPI titles, buttons, tooltips, table headers, the `Aujourd'hui` distribution marker, and the realized-vs-implied volatility disclosure footer must be in French.
   - Keep brand name `Volatility Desk`, ticker symbols (`S92.DE`, `ENR.DE`, etc.), API paths, query params, and JSON enum checks spec-exact, mapping JSON enums to French labels in UI components (`Calm` -> `Calme`, `Normal` -> `Normal`, `Elevated` -> `Élevé`, `Stress` -> `Stress`; `Expanding` -> `En expansion`, `Compressing` -> `En compression`, `Stable` -> `Stable`; `live` -> `Temps réel`, `cache` -> `Cache`, `snapshot` -> `Snapshot`; `Adjustment/Dividend Delta` -> `Écart d'ajustement / dividende`, `Rounding/Feed Spread` -> `Écart d'arrondi / flux`).
5. **Verification:** Every frontend edit must pass `npm run typecheck`, `npm run lint`, and `npm run build` with zero errors.
