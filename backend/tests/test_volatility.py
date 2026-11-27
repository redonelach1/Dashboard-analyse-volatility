"""Unit tests for pure quantitative volatility analytics and French PM commentary."""

from __future__ import annotations

import ast
import math
import statistics
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.analytics.commentary import generate_pm_commentary
from app.analytics.volatility import (
    compute_log_returns,
    compute_parkinson_vol,
    compute_realized_vol,
    compute_term_structure,
    compute_volatility_analysis,
)
from tests.conftest import make_ohlcv_df


def test_analytics_modules_remain_pure_without_io_or_framework_imports() -> None:
    analytics_dir = Path(__file__).resolve().parent.parent / "app" / "analytics"
    allowed_roots = {"__future__", "math", "datetime", "typing", "numpy", "pandas", "app"}
    for py_file in analytics_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root in allowed_roots, (
                        f"Disallowed import {alias.name} in {py_file.name}"
                    )
                    if root == "app":
                        assert alias.name.startswith("app.analytics"), (
                            f"Disallowed app import {alias.name} in {py_file.name}"
                        )
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".")[0]
                assert root in allowed_roots, f"Disallowed import {node.module} in {py_file.name}"
                if root == "app":
                    assert node.module.startswith("app.analytics"), (
                        f"Disallowed app import {node.module} in {py_file.name}"
                    )


def test_constant_price_series_zero_volatility_and_single_bin() -> None:
    dates = pd.bdate_range("2025-01-02", periods=100)
    prices = [100.0] * len(dates)
    df = make_ohlcv_df(dates, prices, highs=prices, lows=prices)

    result = compute_volatility_analysis(
        df,
        display_start=dates[30].date(),
        display_end=dates[-1].date(),
        window=20,
        benchmark_name="none",
        stock_name="Test Constant",
        period_label="6m",
    )

    kpis = result["kpis"]
    assert kpis["current_vol"] == pytest.approx(0.0, abs=1e-12)
    assert kpis["current_parkinson_vol"] == pytest.approx(0.0, abs=1e-12)
    assert kpis["z_score"] == pytest.approx(0.0, abs=1e-12)
    assert kpis["percentile"] == pytest.approx(50.0, abs=1e-12)
    assert kpis["regime"] == "Normal"
    assert kpis["max_drawdown"] == pytest.approx(0.0, abs=1e-12)
    assert kpis["current_drawdown"] == pytest.approx(0.0, abs=1e-12)
    assert kpis["term_ratio"] is None
    assert kpis["term_trend"] is None
    assert len(result["distribution"]["bins"]) == 1
    assert result["distribution"]["bins"][0]["count"] == len(result["series"])
    assert all(pt["is_stress"] is False for pt in result["series"])


def test_alternating_plus_minus_one_percent_log_returns_analytical_vol() -> None:
    # Construct prices so daily log_return alternates strictly between +0.01 and -0.01
    dates = pd.bdate_range("2024-01-02", periods=320)
    returns = [0.01 if i % 2 == 0 else -0.01 for i in range(len(dates) - 1)]
    prices = [100.0]
    for r in returns:
        prices.append(prices[-1] * math.exp(r))

    df = make_ohlcv_df(dates, prices)
    lr = compute_log_returns(df)
    assert pd.isna(lr.iloc[0])

    for w in (20, 60, 252):
        expected = statistics.stdev(returns[-w:]) * math.sqrt(252.0)
        vol_series = compute_realized_vol(lr, w)
        assert vol_series.iloc[w] is not None
        assert pd.isna(vol_series.iloc[w - 1])
        assert vol_series.iloc[-1] == pytest.approx(expected, rel=1e-10, abs=1e-10)


def test_parkinson_analytical_and_invalid_row_guards() -> None:
    dates = pd.bdate_range("2025-01-02", periods=60)
    prices = [100.0] * len(dates)
    # Constant H/L ratio = exp(0.02)
    k = 0.02
    highs = [100.0 * math.exp(k / 2.0)] * len(dates)
    lows = [100.0 * math.exp(-k / 2.0)] * len(dates)
    expected_parkinson = math.sqrt((252.0 / (4.0 * math.log(2.0))) * (k**2))

    # Inject 3 types of invalid rows at indices 25, 26, 27
    highs[25] = 0.0  # high <= 0
    lows[26] = -5.0  # low <= 0
    highs[27], lows[27] = 95.0, 105.0  # high < low

    df = make_ohlcv_df(dates, prices, highs=highs, lows=lows)
    p_vol = compute_parkinson_vol(df, window=20)

    # Window [5..24] has 20 clean rows -> exact analytical value
    assert p_vol.iloc[24] == pytest.approx(expected_parkinson, rel=1e-10, abs=1e-10)
    # Windows containing rows 25..27 must be NaN
    assert pd.isna(p_vol.iloc[25])
    assert pd.isna(p_vol.iloc[46])
    # Once row 27 leaves the 20-day window (index 47 covers 28..47), Parkinson recovers
    assert p_vol.iloc[47] == pytest.approx(expected_parkinson, rel=1e-10, abs=1e-10)


def test_warmup_400d_zero_leading_nans_and_horizon_drawdown() -> None:
    # 600 business days with an early spike before display_start
    dates = pd.bdate_range("2023-06-01", periods=600)
    rng = np.random.default_rng(42)
    shocks = rng.normal(0.0002, 0.015, size=len(dates) - 1)
    prices = [200.0]
    for s in shocks:
        prices.append(prices[-1] * math.exp(float(s)))
    # Ensure a much higher peak occurred before display_start (index 10)
    prices[10] = 999.0

    df = make_ohlcv_df(dates, prices)
    display_end = dates[-1].date()
    display_start = (pd.Timestamp(display_end) - pd.DateOffset(years=1)).date()

    result = compute_volatility_analysis(
        df,
        display_start=display_start,
        display_end=display_end,
        window=252,
        benchmark_name="none",
        stock_name="Test Warmup",
        period_label="1y",
    )

    first_pt = result["series"][0]
    assert first_pt["vol_primary"] is not None
    assert first_pt["vol_252d"] is not None
    assert first_pt["vol_primary"] > 0.0
    # Drawdown must reset running_max at series[0], ignoring the pre-horizon 999.0 peak
    assert first_pt["drawdown"] == pytest.approx(0.0, abs=1e-12)
    assert len(result["distribution"]["bins"]) == 18
    assert sum(b["count"] for b in result["distribution"]["bins"]) == len(result["series"])


def test_benchmark_holiday_mismatch_inner_join_without_ffill() -> None:
    all_dates = pd.bdate_range("2025-01-02", periods=150)
    rng = np.random.default_rng(7)
    s_prices = [100.0]
    b_prices = [4000.0]
    for _ in range(len(all_dates) - 1):
        b_shock = float(rng.normal(0.0, 0.01))
        s_shock = 1.3 * b_shock + float(rng.normal(0.0, 0.005))
        s_prices.append(s_prices[-1] * math.exp(s_shock))
        b_prices.append(b_prices[-1] * math.exp(b_shock))

    stock_df = make_ohlcv_df(all_dates, s_prices)
    # Drop 3 benchmark holidays inside display range
    holiday_indices = {all_dates[120], all_dates[130], all_dates[-1]}
    bench_dates = pd.DatetimeIndex([d for d in all_dates if d not in holiday_indices])
    bench_prices = [p for d, p in zip(all_dates, b_prices, strict=True) if d not in holiday_indices]
    bench_df = make_ohlcv_df(bench_dates, bench_prices)

    result = compute_volatility_analysis(
        stock_df,
        display_start=all_dates[100].date(),
        display_end=all_dates[-1].date(),
        window=20,
        bench_df=bench_df,
        benchmark_name="^STOXX50E",
        stock_name="Test Benchmark",
        period_label="6m",
    )

    by_date = {pt["date"]: pt for pt in result["series"]}
    for h_dt in holiday_indices:
        pt = by_date[h_dt.strftime("%Y-%m-%d")]
        assert pt["vol_primary"] is not None
        assert pt["bench_vol"] is None
        assert pt["relative_vol"] is None
        assert pt["beta_60d"] is None

    # Non-holiday points have matched relative_vol & beta_60d
    matched_last = by_date[all_dates[-2].strftime("%Y-%m-%d")]
    assert matched_last["bench_vol"] is not None
    assert matched_last["relative_vol"] == pytest.approx(
        matched_last["vol_primary"] / matched_last["bench_vol"], rel=1e-9
    )
    assert matched_last["beta_60d"] is not None


def test_short_history_insufficient_for_252d_produces_clean_fallbacks() -> None:
    dates = pd.bdate_range("2026-06-01", periods=15)
    prices = [100.0 + i * 0.5 for i in range(len(dates))]
    df = make_ohlcv_df(dates, prices)

    result = compute_volatility_analysis(
        df,
        display_start=dates[0].date(),
        display_end=dates[-1].date(),
        window=252,
        benchmark_name="none",
        stock_name="Short Custom",
        period_label="6m",
    )

    assert result["kpis"]["current_vol"] is None
    assert result["kpis"]["percentile"] == pytest.approx(50.0)
    assert result["kpis"]["regime"] == "Normal"
    assert result["kpis"]["z_score"] is None
    assert result["distribution"]["bins"] == []
    assert "insuffisant" in result["summary_text"].lower()


def test_term_structure_and_french_commentary_branches() -> None:
    ratio, trend = compute_term_structure(0.24, 0.20)
    assert ratio == pytest.approx(1.2)
    assert trend == "Expanding"

    ratio_c, trend_c = compute_term_structure(0.16, 0.20)
    assert ratio_c == pytest.approx(0.8)
    assert trend_c == "Compressing"

    ratio_s, trend_s = compute_term_structure(0.20, 0.20)
    assert ratio_s == pytest.approx(1.0)
    assert trend_s == "Stable"

    text = generate_pm_commentary(
        stock_name="SMA Solar Technology",
        window=20,
        period="3y",
        current_vol=0.452,
        percentile=82.0,
        z_score=1.34,
        regime="Elevated",
        term_ratio=1.18,
        term_trend="Expanding",
        relative_vol=2.45,
        benchmark="^STOXX50E",
        max_drawdown=-0.38,
    )
    assert "Elevated regime" not in text
    assert "stands at" not in text
    assert "45.2 %" in text
    assert "Élevé" in text
    assert "EURO STOXX 50" in text
    # Two sentences ending in periods
    assert text.endswith(".")
    assert compute_volatility_analysis  # sanity export check
    with pytest.raises(ValueError):
        compute_volatility_analysis(
            pd.DataFrame(),
            display_start=date(2026, 1, 1),
            display_end=date(2026, 1, 10),
        )
