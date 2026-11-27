"""Pure quantitative volatility, Parkinson, drawdown, and benchmark analytics engine."""

from __future__ import annotations

import math
from datetime import date
from typing import Any, Literal

import numpy as np
import pandas as pd

from app.analytics.commentary import generate_pm_commentary

RegimeType = Literal["Calm", "Normal", "Elevated", "Stress"]
TermTrendType = Literal["Expanding", "Compressing", "Stable"]

TRADING_DAYS_PER_YEAR = 252.0
HISTOGRAM_BINS = 18


def _to_finite_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    return numeric if math.isfinite(numeric) else None


def _last_finite(series: pd.Series) -> float | None:
    if series.empty:
        return None
    valid = series.dropna()
    if valid.empty:
        return None
    for idx in range(len(valid) - 1, -1, -1):
        val = _to_finite_float(valid.iloc[idx])
        if val is not None:
            return val
    return None


def compute_log_returns(df: pd.DataFrame) -> pd.Series:
    """Compute daily close-to-close log returns strictly on adj_close."""
    adj_close = df["adj_close"].astype("float64")
    return np.log(adj_close / adj_close.shift(1))


def compute_realized_vol(log_returns: pd.Series, window: int) -> pd.Series:
    """Compute annualized rolling realized volatility (ddof=1, sqrt(252))."""
    if window <= 1:
        raise ValueError("Rolling window must be greater than 1")
    return log_returns.rolling(window=window, min_periods=window).std(ddof=1) * math.sqrt(
        TRADING_DAYS_PER_YEAR
    )


def compute_parkinson_vol(df: pd.DataFrame, window: int) -> pd.Series:
    """Compute annualized Parkinson intraday volatility with invalid-row guards."""
    if window <= 0:
        raise ValueError("Parkinson window must be positive")
    high = df["high"].astype("float64")
    low = df["low"].astype("float64")
    valid_hl = (
        high.notna()
        & low.notna()
        & np.isfinite(high)
        & np.isfinite(low)
        & (high > 0.0)
        & (low > 0.0)
        & (high >= low)
    )
    ratio = high.where(valid_hl) / low.where(valid_hl)
    log_hl_sq = np.square(np.log(ratio))
    scale = TRADING_DAYS_PER_YEAR / (4.0 * float(window) * math.log(2.0))
    rolling_sum = log_hl_sq.rolling(window=window, min_periods=window).sum()
    return np.sqrt((scale * rolling_sum).clip(lower=0.0))


def classify_regime(percentile: float) -> RegimeType:
    """Classify volatility percentile into spec-exact regime buckets."""
    if percentile < 25.0:
        return "Calm"
    if percentile < 75.0:
        return "Normal"
    if percentile < 90.0:
        return "Elevated"
    return "Stress"


def _classify_threshold_regime(
    value: float,
    p25: float,
    p75: float,
    p90: float,
) -> RegimeType:
    if value < p25:
        return "Calm"
    if value < p75:
        return "Normal"
    if value < p90:
        return "Elevated"
    return "Stress"


def compute_term_structure(
    vol_20d: float | None,
    vol_60d: float | None,
) -> tuple[float | None, TermTrendType | None]:
    """Compute 20D/60D volatility term-structure ratio and directional trend."""
    if (
        vol_20d is None
        or vol_60d is None
        or not math.isfinite(vol_20d)
        or not math.isfinite(vol_60d)
        or vol_60d <= 1e-12
    ):
        return None, None
    ratio = vol_20d / vol_60d
    if ratio > 1.15:
        trend: TermTrendType = "Expanding"
    elif ratio < 0.85:
        trend = "Compressing"
    else:
        trend = "Stable"
    return ratio, trend


def compute_volatility_analysis(
    stock_df: pd.DataFrame,
    *,
    display_start: date,
    display_end: date,
    window: Literal[20, 60, 252] = 20,
    bench_df: pd.DataFrame | None = None,
    benchmark_name: str = "none",
    stock_name: str = "",
    period_label: str = "3y",
) -> dict[str, Any]:
    """Compute pure realized/Parkinson volatility analytics over warm-up + display horizon."""
    if stock_df is None or stock_df.empty:
        raise ValueError("Aucune donnée de marché disponible pour ce symbole.")
    if window not in (20, 60, 252):
        raise ValueError(f"Fenêtre de calcul invalide : {window}")

    stock_full = stock_df.sort_index(ascending=True)
    log_return = compute_log_returns(stock_full)
    vol_20d = compute_realized_vol(log_return, 20)
    vol_60d = compute_realized_vol(log_return, 60)
    vol_252d = compute_realized_vol(log_return, 252)
    vol_map: dict[int, pd.Series] = {20: vol_20d, 60: vol_60d, 252: vol_252d}
    vol_primary = vol_map[window]
    parkinson_vol = compute_parkinson_vol(stock_full, window)

    nan_full = pd.Series(np.nan, index=stock_full.index, dtype="float64")
    bench_vol_full = nan_full.copy()
    relative_vol_full = nan_full.copy()
    beta_60_full = nan_full.copy()

    if bench_df is not None and not bench_df.empty and benchmark_name != "none":
        bench_full = bench_df.sort_index(ascending=True)
        common_idx = stock_full.index.intersection(bench_full.index).sort_values()
        if len(common_idx) >= 2:
            s_aligned = stock_full.loc[common_idx, "adj_close"].astype("float64")
            b_aligned = bench_full.loc[common_idx, "adj_close"].astype("float64")
            s_ret = np.log(s_aligned / s_aligned.shift(1))
            b_ret = np.log(b_aligned / b_aligned.shift(1))

            bench_vol_aligned = b_ret.rolling(window=window, min_periods=window).std(
                ddof=1
            ) * math.sqrt(TRADING_DAYS_PER_YEAR)
            cov_60 = s_ret.rolling(window=60, min_periods=60).cov(b_ret)
            var_60 = b_ret.rolling(window=60, min_periods=60).var(ddof=1)
            beta_vals = np.where(
                (var_60 > 1e-18) & cov_60.notna() & var_60.notna(),
                cov_60 / var_60,
                np.nan,
            )
            beta_aligned = pd.Series(beta_vals, index=common_idx, dtype="float64")

            bench_vol_full = bench_vol_aligned.reindex(stock_full.index)
            beta_60_full = beta_aligned.reindex(stock_full.index)
            rel_vals = np.where(
                vol_primary.notna() & bench_vol_full.notna() & (bench_vol_full > 1e-12),
                vol_primary / bench_vol_full,
                np.nan,
            )
            relative_vol_full = pd.Series(rel_vals, index=stock_full.index, dtype="float64")

    work = pd.DataFrame(
        {
            "close": stock_full["adj_close"].astype("float64"),
            "log_return": log_return,
            "vol_primary": vol_primary,
            "vol_20d": vol_20d,
            "vol_60d": vol_60d,
            "vol_252d": vol_252d,
            "parkinson_vol": parkinson_vol,
            "bench_vol": bench_vol_full,
            "relative_vol": relative_vol_full,
            "beta_60d": beta_60_full,
        },
        index=stock_full.index,
    )

    display_df = work.loc[pd.Timestamp(display_start) : pd.Timestamp(display_end)].copy()
    if display_df.empty:
        raise ValueError("Aucune donnée disponible sur la période demandée.")

    running_max = display_df["close"].cummax()
    display_df["drawdown"] = (display_df["close"] / running_max) - 1.0
    current_drawdown = _to_finite_float(display_df["drawdown"].iloc[-1])
    max_drawdown = _to_finite_float(display_df["drawdown"].min())

    last_vol_20d = _last_finite(display_df["vol_20d"])
    last_vol_60d = _last_finite(display_df["vol_60d"])
    last_vol_252d = _last_finite(display_df["vol_252d"])
    current_parkinson_vol = _last_finite(display_df["parkinson_vol"])
    last_relative_vol = _last_finite(display_df["relative_vol"])
    last_beta_60d = _last_finite(display_df["beta_60d"])
    term_ratio, term_trend = compute_term_structure(last_vol_20d, last_vol_60d)

    valid_vol = display_df["vol_primary"].dropna()
    valid_vol = valid_vol[np.isfinite(valid_vol)]

    if valid_vol.empty:
        current_vol: float | None = None
        percentile = 50.0
        regime: RegimeType = "Normal"
        z_score: float | None = None
        vol_1m_change: float | None = None
        p25: float | None = None
        p50: float | None = None
        p75: float | None = None
        p90: float | None = None
        hist_min: float | None = None
        hist_median: float | None = None
        hist_max: float | None = None
        bins: list[dict[str, Any]] = []
        is_stress_series = pd.Series(False, index=display_df.index, dtype=bool)
    else:
        current_vol = float(valid_vol.iloc[-1])
        p25 = float(np.quantile(valid_vol, 0.25))
        p50 = float(np.quantile(valid_vol, 0.50))
        p75 = float(np.quantile(valid_vol, 0.75))
        p90 = float(np.quantile(valid_vol, 0.90))
        hist_min = float(valid_vol.min())
        hist_median = p50
        hist_max = float(valid_vol.max())
        is_constant = (hist_max - hist_min) <= 1e-12

        if is_constant:
            percentile = 50.0
            regime = "Normal"
            z_score = 0.0
            bins = [
                {
                    "bin_start": hist_min,
                    "bin_end": hist_max,
                    "count": int(len(valid_vol)),
                    "regime": "Normal",
                }
            ]
            is_stress_series = pd.Series(False, index=display_df.index, dtype=bool)
        else:
            percentile = float(np.clip((valid_vol <= current_vol).mean() * 100.0, 0.0, 100.0))
            regime = classify_regime(percentile)
            sd = float(valid_vol.std(ddof=1)) if len(valid_vol) >= 2 else 0.0
            if not math.isfinite(sd) or sd <= 1e-12:
                z_score = 0.0
            else:
                z_score = float((current_vol - float(valid_vol.mean())) / sd)

            counts, edges = np.histogram(valid_vol.to_numpy(dtype=float), bins=HISTOGRAM_BINS)
            bins = []
            for idx_bin in range(len(counts)):
                start_val = float(edges[idx_bin])
                end_val = float(edges[idx_bin + 1])
                midpoint = 0.5 * (start_val + end_val)
                bins.append(
                    {
                        "bin_start": start_val,
                        "bin_end": end_val,
                        "count": int(counts[idx_bin]),
                        "regime": _classify_threshold_regime(midpoint, p25, p75, p90),
                    }
                )
            is_stress_series = display_df["vol_primary"].notna() & (
                display_df["vol_primary"] >= p90
            )

        if len(valid_vol) >= 22:
            vol_1m_change = float(valid_vol.iloc[-1] - valid_vol.iloc[-22])
        elif len(valid_vol) >= 2:
            vol_1m_change = float(valid_vol.iloc[-1] - valid_vol.iloc[0])
        else:
            vol_1m_change = None

    series_points: list[dict[str, Any]] = []
    for ts, row in display_df.iterrows():
        series_points.append(
            {
                "date": ts.strftime("%Y-%m-%d"),
                "close": float(row["close"]),
                "log_return": _to_finite_float(row["log_return"]),
                "vol_primary": _to_finite_float(row["vol_primary"]),
                "vol_20d": _to_finite_float(row["vol_20d"]),
                "vol_60d": _to_finite_float(row["vol_60d"]),
                "vol_252d": _to_finite_float(row["vol_252d"]),
                "parkinson_vol": _to_finite_float(row["parkinson_vol"]),
                "drawdown": float(row["drawdown"]),
                "bench_vol": _to_finite_float(row["bench_vol"]),
                "relative_vol": _to_finite_float(row["relative_vol"]),
                "beta_60d": _to_finite_float(row["beta_60d"]),
                "is_stress": bool(is_stress_series.loc[ts]),
            }
        )

    summary_text = generate_pm_commentary(
        stock_name=stock_name,
        window=window,
        period=period_label,
        current_vol=current_vol,
        percentile=percentile,
        z_score=z_score,
        regime=regime,
        term_ratio=term_ratio,
        term_trend=term_trend,
        relative_vol=last_relative_vol,
        benchmark=benchmark_name,
        max_drawdown=max_drawdown,
    )

    return {
        "trading_days": len(series_points),
        "kpis": {
            "current_vol": current_vol,
            "current_parkinson_vol": current_parkinson_vol,
            "vol_20d": last_vol_20d,
            "vol_60d": last_vol_60d,
            "vol_252d": last_vol_252d,
            "percentile": percentile,
            "z_score": z_score,
            "regime": regime,
            "term_ratio": term_ratio,
            "term_trend": term_trend,
            "vol_1m_change": vol_1m_change,
            "max_drawdown": max_drawdown,
            "relative_vol": last_relative_vol,
            "beta_60d": last_beta_60d,
            "hist_min": hist_min,
            "hist_median": hist_median,
            "hist_max": hist_max,
            "current_drawdown": current_drawdown,
        },
        "summary_text": summary_text,
        "series": series_points,
        "distribution": {
            "p25": p25,
            "p50": p50,
            "p75": p75,
            "p90": p90,
            "current_value": current_vol,
            "bins": bins,
        },
    }
