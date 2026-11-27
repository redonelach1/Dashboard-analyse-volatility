---
trigger: glob
globs: ["backend/**/*.py"]
---

# Backend Quantitative & API Rules

1. **Pure Analytics Isolation:** Modules in `backend/app/analytics/` must only import `math`, `datetime`, `typing`, `numpy`, and `pandas`. Never import `fastapi`, `pydantic`, `httpx`, `yfinance`, `os`, or perform disk/network I/O inside `analytics/`.
2. **Financial Math Precision:**
   - Log returns: `np.log(df["adj_close"] / df["adj_close"].shift(1))`. Never `fillna(0)` on returns or missing sessions.
   - Realized vol: `returns.rolling(W, min_periods=W).std(ddof=1) * np.sqrt(252)` for `W` in `{20, 60, 252}`.
   - Parkinson vol: guard invalid rows (`high <= 0`, `low <= 0`, `high < low`) before computing `(np.log(high / low)) ** 2`.
   - Alignment: strict inner join on timezone-naive `YYYY-MM-DD` date index; never forward-fill across holiday mismatches.
3. **Pydantic v2 & NaN Safety:**
   - All API responses in `backend/app/models/schemas.py` must use strict Pydantic v2 models.
   - Recursively sanitize `float("nan")`, `float("inf")`, and `float("-inf")` (including `np.floating`) to `None` before serialization so FastAPI never emits invalid JSON or fails on `NaN`.
4. **Resilience & Secret Hygiene:**
   - Treat empty string `EODHD_API_KEY=""` identically to `None`.
   - Never hardcode `EODHD_API_KEY` or synthetic market series in application code.
   - User-facing strings returned by the API (`summary_text`, `meta.notice`, `meta.scope_note`, `reason`, HTTP `detail`) must be written in clear French, while all JSON keys and enum literals remain spec-exact English.
5. **Testing:** Every new indicator, edge case, or endpoint must have `pytest` coverage (`tests/test_volatility.py`, `test_reconciliation.py`, `test_repository.py`, `test_api.py`), and `uv run ruff check .` must pass with zero errors.
