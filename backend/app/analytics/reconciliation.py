"""Pure dual-source Yahoo Finance vs EODHD reconciliation analytics."""

from __future__ import annotations

import math
from typing import Any, Literal

import numpy as np
import pandas as pd

from app.analytics.volatility import TRADING_DAYS_PER_YEAR, _to_finite_float

DISCREPANCY_BPS_THRESHOLD = 50.0


def _compute_return_correlation(y_ret: pd.Series, e_ret: pd.Series) -> float:
    paired = pd.DataFrame({"y": y_ret, "e": e_ret}).dropna()
    if len(paired) < 2:
        return 0.0
    y_vals = paired["y"].to_numpy(dtype=float)
    e_vals = paired["e"].to_numpy(dtype=float)
    y_std = float(np.std(y_vals, ddof=1))
    e_std = float(np.std(e_vals, ddof=1))
    if not math.isfinite(y_std) or not math.isfinite(e_std):
        return 0.0
    if y_std <= 1e-15 and e_std <= 1e-15:
        return 1.0 if np.allclose(y_vals, e_vals, atol=1e-12) else 0.0
    if y_std <= 1e-15 or e_std <= 1e-15:
        return 0.0
    corr = float(paired["y"].corr(paired["e"]))
    if not math.isfinite(corr):
        return 0.0
    return float(np.clip(corr, -1.0, 1.0))


def compute_source_comparison(
    yahoo_df: pd.DataFrame,
    eodhd_df: pd.DataFrame,
    *,
    symbol: str,
    yahoo_symbol: str,
    eodhd_symbol: str,
    yahoo_status: Literal["live", "cache", "snapshot"],
    eodhd_status: Literal["live", "cache", "snapshot"],
    window: Literal[20, 60] = 20,
) -> dict[str, Any]:
    """Reconcile Yahoo Finance and EODHD OHLCV histories over their common overlap."""
    if window not in (20, 60):
        raise ValueError(f"Fenêtre d'audit invalide : {window}")

    if yahoo_df is None or yahoo_df.empty or eodhd_df is None or eodhd_df.empty:
        return {
            "comparison_available": False,
            "reason": (
                "Comparaison impossible : l'historique de l'une des deux sources "
                "est vide pour ce symbole."
            ),
            "meta": None,
            "audit": None,
            "series": [],
            "top_discrepancies": [],
        }

    y_sorted = yahoo_df.sort_index(ascending=True)
    e_sorted = eodhd_df.sort_index(ascending=True)

    overlap_start_ts = max(y_sorted.index.min(), e_sorted.index.min())
    overlap_end_ts = min(y_sorted.index.max(), e_sorted.index.max())

    if overlap_start_ts > overlap_end_ts:
        return {
            "comparison_available": False,
            "reason": (
                "Aucune période de recouvrement commune entre Yahoo Finance et EODHD "
                "pour ce symbole."
            ),
            "meta": None,
            "audit": None,
            "series": [],
            "top_discrepancies": [],
        }

    y_ov = y_sorted.loc[overlap_start_ts:overlap_end_ts]
    e_ov = e_sorted.loc[overlap_start_ts:overlap_end_ts]
    common_idx = y_ov.index.intersection(e_ov.index).sort_values()

    if common_idx.empty:
        return {
            "comparison_available": False,
            "reason": (
                "Aucune séance de bourse commune trouvée entre Yahoo Finance et EODHD "
                "sur la fenêtre de recouvrement."
            ),
            "meta": None,
            "audit": None,
            "series": [],
            "top_discrepancies": [],
        }

    yahoo_only_dates = sorted(d.strftime("%Y-%m-%d") for d in y_ov.index.difference(common_idx))
    eodhd_only_dates = sorted(d.strftime("%Y-%m-%d") for d in e_ov.index.difference(common_idx))

    y_close = y_ov.loc[common_idx, "adj_close"].astype("float64")
    e_close = e_ov.loc[common_idx, "adj_close"].astype("float64")

    close_diff_bps = ((y_close - e_close) / e_close) * 10000.0
    abs_bps = close_diff_bps.abs()
    mean_abs_bps = float(abs_bps.mean())
    max_abs_bps = float(abs_bps.max())

    y_ret = np.log(y_close / y_close.shift(1))
    e_ret = np.log(e_close / e_close.shift(1))
    return_corr = _compute_return_correlation(y_ret, e_ret)

    y_vol = y_ret.rolling(window=window, min_periods=window).std(ddof=1) * math.sqrt(
        TRADING_DAYS_PER_YEAR
    )
    e_vol = e_ret.rolling(window=window, min_periods=window).std(ddof=1) * math.sqrt(
        TRADING_DAYS_PER_YEAR
    )
    vol_diff_pp = (y_vol - e_vol) * 100.0

    valid_diff = vol_diff_pp.dropna()
    valid_diff = valid_diff[np.isfinite(valid_diff)]
    if valid_diff.empty:
        current_vol_diff_pp: float | None = None
        vol_rmse_pp: float | None = None
    else:
        current_vol_diff_pp = float(valid_diff.iloc[-1])
        vol_rmse_pp = float(np.sqrt(np.mean(np.square(valid_diff.to_numpy(dtype=float)))))

    series_points: list[dict[str, Any]] = []
    discrepancy_candidates: list[dict[str, Any]] = []

    for ts in common_idx:
        date_str = ts.strftime("%Y-%m-%d")
        yc = float(y_close.loc[ts])
        ec = float(e_close.loc[ts])
        bps = float(close_diff_bps.loc[ts])
        yv = _to_finite_float(y_vol.loc[ts])
        ev = _to_finite_float(e_vol.loc[ts])
        vdiff = _to_finite_float(vol_diff_pp.loc[ts])

        series_points.append(
            {
                "date": date_str,
                "yahoo_close": yc,
                "eodhd_close": ec,
                "close_diff_bps": bps,
                "yahoo_vol": yv,
                "eodhd_vol": ev,
                "vol_diff_pp": vdiff,
            }
        )

        flag: Literal["Adjustment/Dividend Delta", "Rounding/Feed Spread"] = (
            "Adjustment/Dividend Delta"
            if abs(bps) > DISCREPANCY_BPS_THRESHOLD
            else "Rounding/Feed Spread"
        )
        discrepancy_candidates.append(
            {
                "date": date_str,
                "yahoo_close": yc,
                "eodhd_close": ec,
                "close_diff_bps": bps,
                "flag": flag,
            }
        )

    discrepancy_candidates.sort(key=lambda item: abs(item["close_diff_bps"]), reverse=True)
    top_discrepancies = discrepancy_candidates[:10]

    overlap_start_str = overlap_start_ts.strftime("%Y-%m-%d")
    overlap_end_str = overlap_end_ts.strftime("%Y-%m-%d")

    scope_note = (
        f"Audit sur la fenêtre commune {overlap_start_str} au {overlap_end_str} "
        f"({len(common_idx)} séances partagées) ; l'historique EODHD gratuit est limité à ~1 an."
    )

    return {
        "comparison_available": True,
        "reason": None,
        "meta": {
            "symbol": symbol,
            "yahoo_symbol": yahoo_symbol,
            "eodhd_symbol": eodhd_symbol,
            "yahoo_status": yahoo_status,
            "eodhd_status": eodhd_status,
            "window": window,
            "overlap_start": overlap_start_str,
            "overlap_end": overlap_end_str,
            "scope_note": scope_note,
        },
        "audit": {
            "shared_days": len(series_points),
            "yahoo_only_dates": yahoo_only_dates,
            "eodhd_only_dates": eodhd_only_dates,
            "mean_abs_close_diff_bps": mean_abs_bps,
            "max_abs_close_diff_bps": max_abs_bps,
            "return_correlation": return_corr,
            "current_vol_diff_pp": current_vol_diff_pp,
            "vol_rmse_pp": vol_rmse_pp,
        },
        "series": series_points,
        "top_discrepancies": top_discrepancies,
    }
