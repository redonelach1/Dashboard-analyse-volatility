"""Unit tests for pure Yahoo Finance vs EODHD reconciliation analytics."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from app.analytics.reconciliation import compute_source_comparison
from tests.conftest import make_ohlcv_df


def test_reconciliation_overlap_holiday_mismatch_bps_and_50bps_flag() -> None:
    y_dates = pd.bdate_range("2025-11-03", periods=40)
    # EODHD starts later (2025-11-17) and skips one date inside overlap (index 25)
    e_dates_list = [d for i, d in enumerate(y_dates) if i >= 10 and i != 25]
    # Also add an EODHD-only date inside overlap (a Saturday/extra session 2025-11-22)
    extra_e_date = pd.Timestamp("2025-11-22")
    e_dates = pd.DatetimeIndex(sorted([*e_dates_list, extra_e_date]))

    y_prices = [100.0 + i * 0.5 for i in range(len(y_dates))]
    y_df = make_ohlcv_df(y_dates, y_prices)

    e_prices: list[float] = []
    for d in e_dates:
        if d == extra_e_date:
            e_prices.append(107.0)
        else:
            idx = y_dates.get_loc(d)
            base_p = y_prices[idx]
            if idx == 15:
                # Exact > 50 bps divergence: +60 bps -> Adjustment/Dividend Delta
                e_prices.append(base_p / 1.006)
            elif idx == 16:
                # Exact 50.0 bps boundary -> Rounding/Feed Spread (> 50.0 strictly)
                e_prices.append(base_p / 1.005)
            else:
                e_prices.append(base_p)

    e_df = make_ohlcv_df(e_dates, e_prices)

    res = compute_source_comparison(
        y_df,
        e_df,
        symbol="S92.DE",
        yahoo_symbol="S92.DE",
        eodhd_symbol="S92.XETRA",
        yahoo_status="snapshot",
        eodhd_status="snapshot",
        window=20,
    )

    assert res["comparison_available"] is True
    assert res["reason"] is None
    meta = res["meta"]
    audit = res["audit"]

    assert meta["overlap_start"] == "2025-11-17"
    assert meta["overlap_end"] == y_dates[-1].strftime("%Y-%m-%d")
    assert audit["yahoo_only_dates"] == [y_dates[25].strftime("%Y-%m-%d")]
    assert audit["eodhd_only_dates"] == ["2025-11-22"]
    assert audit["shared_days"] == len(res["series"])

    # Every unmatched date must stay within [overlap_start, overlap_end]
    for d_str in audit["yahoo_only_dates"] + audit["eodhd_only_dates"]:
        assert meta["overlap_start"] <= d_str <= meta["overlap_end"]

    # Top discrepancies sorted desc by abs(bps) and flag boundary verified
    top = res["top_discrepancies"]
    assert len(top) <= 10
    assert top[0]["date"] == y_dates[15].strftime("%Y-%m-%d")
    assert top[0]["close_diff_bps"] == pytest.approx(60.0, abs=1e-6)
    assert top[0]["flag"] == "Adjustment/Dividend Delta"

    assert top[1]["date"] == y_dates[16].strftime("%Y-%m-%d")
    assert top[1]["close_diff_bps"] == pytest.approx(50.0, abs=1e-6)
    assert top[1]["flag"] == "Rounding/Feed Spread"

    assert audit["vol_rmse_pp"] is not None
    assert audit["vol_rmse_pp"] >= 0.0
    assert audit["current_vol_diff_pp"] is not None
    assert -1.0 <= audit["return_correlation"] <= 1.0


def test_reconciliation_identical_feeds_and_constant_correlation_guard() -> None:
    dates = pd.bdate_range("2026-01-05", periods=30)
    prices = [50.0] * len(dates)
    df = make_ohlcv_df(dates, prices)

    res = compute_source_comparison(
        df,
        df.copy(),
        symbol="ENR.DE",
        yahoo_symbol="ENR.DE",
        eodhd_symbol="ENR.XETRA",
        yahoo_status="cache",
        eodhd_status="cache",
        window=20,
    )

    assert res["comparison_available"] is True
    assert res["audit"]["mean_abs_close_diff_bps"] == pytest.approx(0.0)
    assert res["audit"]["max_abs_close_diff_bps"] == pytest.approx(0.0)
    assert res["audit"]["return_correlation"] == pytest.approx(1.0)
    assert res["audit"]["vol_rmse_pp"] == pytest.approx(0.0)
    assert res["audit"]["current_vol_diff_pp"] == pytest.approx(0.0)


def test_reconciliation_non_overlapping_dates_unavailable_french() -> None:
    y_df = make_ohlcv_df(pd.bdate_range("2025-01-02", periods=10), [100.0] * 10)
    e_df = make_ohlcv_df(pd.bdate_range("2026-01-02", periods=10), [100.0] * 10)

    res = compute_source_comparison(
        y_df,
        e_df,
        symbol="S92.DE",
        yahoo_symbol="S92.DE",
        eodhd_symbol="S92.XETRA",
        yahoo_status="snapshot",
        eodhd_status="snapshot",
        window=20,
    )

    assert res["comparison_available"] is False
    assert res["reason"] is not None
    assert "aucune période de recouvrement" in res["reason"].lower()
    assert res["series"] == []
    assert res["top_discrepancies"] == []


def test_reconciliation_vol_rmse_matches_explicit_pp_spread() -> None:
    dates = pd.bdate_range("2026-01-05", periods=35)
    y_prices = [100.0 * math.exp(0.01 * ((-1) ** i) * (i % 3 + 1)) for i in range(len(dates))]
    e_prices = [p * (1.001 if i % 2 == 0 else 0.999) for i, p in enumerate(y_prices)]
    y_df = make_ohlcv_df(dates, y_prices)
    e_df = make_ohlcv_df(dates, e_prices)

    res = compute_source_comparison(
        y_df,
        e_df,
        symbol="SU.PA",
        yahoo_symbol="SU.PA",
        eodhd_symbol="SU.PA",
        yahoo_status="live",
        eodhd_status="live",
        window=20,
    )
    diffs = [pt["vol_diff_pp"] for pt in res["series"] if pt["vol_diff_pp"] is not None]
    expected_rmse = math.sqrt(sum(d * d for d in diffs) / len(diffs))
    assert res["audit"]["vol_rmse_pp"] == pytest.approx(expected_rmse, rel=1e-9)
    assert res["audit"]["current_vol_diff_pp"] == pytest.approx(diffs[-1], rel=1e-9)
