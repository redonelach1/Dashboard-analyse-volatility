---
name: verify-release
description: Repeatable release verification checklist covering secret hygiene, backend lint/pytest, Parquet snapshots, frontend typecheck/lint/build, and Docker Compose health checks.
---

# Verify Release Skill

Run all checks in order before declaring any milestone or release complete.

## 1. Secret & Ignore Hygiene
- Confirm `.env` is listed in `.gitignore` and `.dockerignore`.
- Confirm `.env.example` has blank `EODHD_API_KEY=`.
- Confirm no EODHD API key literal appears anywhere in `backend/`, `frontend/`, `.env.example`, or docs.

## 2. Backend Verification
```bash
cd backend
uv run ruff check .
uv run pytest -v
```
- Expected: `ruff check .` exits 0 with zero errors; all `pytest` tests pass.
- Confirm `backend/data/snapshots/manifest.json` and 7 Yahoo + 7 EODHD `.parquet` files are present.

## 3. Frontend Verification
```bash
cd frontend
npm run typecheck
npm run lint
npm run build
```
- Expected: zero TypeScript, ESLint, or Next.js production build errors.

## 4. Docker Full-Stack Verification
```bash
docker compose up --build -d
```
- Verify `GET http://localhost:8000/api/v1/health` returns `200 OK` with `status: "ok"`.
- Verify `http://localhost:3000` responds `200 OK` and renders both tabs across `S92.DE` and `ENR.DE` in dark and light mode with zero console or hydration errors.
- Tear down after verification when appropriate: `docker compose down`.
