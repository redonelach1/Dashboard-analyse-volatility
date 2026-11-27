"""Tier 3 — Pairwise Combinatorial & Matrix E2E Tests (48 tests)."""

from __future__ import annotations

import math
from urllib.parse import quote

import httpx
import pytest
from playwright.sync_api import Page, expect

from helpers import (
    REGISTRY_ALL,
    assert_no_broken_dom_tokens,
    assert_no_nan_inf_text,
    assert_reconciliation_math_invariants,
    assert_ui_french_no_forbidden_english,
    assert_volatility_math_invariants,
    get_body_text,
    get_html_is_dark,
    get_parkinson_switch,
    goto_dashboard,
    open_tab_analysis,
    open_tab_audit,
    select_peer_ticker,
    select_quickpick_ticker,
    toggle_theme,
    validate_source_comparison_response,
    validate_volatility_response,
    wait_for_dashboard_settled,
)

pytestmark = pytest.mark.tier3

# ---------------------------------------------------------------------------
# A. 28 Pairwise /api/v1/volatility/{symbol} Tests (P01..P28)
# ---------------------------------------------------------------------------

VOLATILITY_PAIRWISE_CASES = [
    pytest.param("S92.DE", "6m", 20, "yahoo", "^STOXX50E", id="P01_S92_6m_20_yahoo_stoxx"),
    pytest.param("S92.DE", "1y", 60, "eodhd", "^GDAXI", id="P02_S92_1y_60_eodhd_dax"),
    pytest.param("S92.DE", "3y", 252, "yahoo", "none", id="P03_S92_3y_252_yahoo_none"),
    pytest.param("S92.DE", "5y", 20, "eodhd", "^STOXX50E", id="P04_S92_5y_20_eodhd_stoxx"),
    pytest.param("ENR.DE", "6m", 60, "eodhd", "none", id="P05_ENR_6m_60_eodhd_none"),
    pytest.param("ENR.DE", "1y", 252, "yahoo", "^STOXX50E", id="P06_ENR_1y_252_yahoo_stoxx"),
    pytest.param("ENR.DE", "3y", 20, "eodhd", "^GDAXI", id="P07_ENR_3y_20_eodhd_dax"),
    pytest.param("ENR.DE", "5y", 60, "yahoo", "none", id="P08_ENR_5y_60_yahoo_none"),
    pytest.param("SU.PA", "6m", 252, "yahoo", "^GDAXI", id="P09_SUPA_6m_252_yahoo_dax"),
    pytest.param("SU.PA", "1y", 20, "yahoo", "none", id="P10_SUPA_1y_20_yahoo_none"),
    pytest.param("SU.PA", "3y", 60, "eodhd", "^STOXX50E", id="P11_SUPA_3y_60_eodhd_stoxx"),
    pytest.param("SU.PA", "5y", 252, "yahoo", "^GDAXI", id="P12_SUPA_5y_252_yahoo_dax"),
    pytest.param("SAP.DE", "6m", 60, "eodhd", "^STOXX50E", id="P13_SAP_6m_60_eodhd_stoxx"),
    pytest.param("SAP.DE", "1y", 20, "eodhd", "^GDAXI", id="P14_SAP_1y_20_eodhd_dax"),
    pytest.param("SAP.DE", "3y", 252, "yahoo", "^STOXX50E", id="P15_SAP_3y_252_yahoo_stoxx"),
    pytest.param("SAP.DE", "5y", 20, "yahoo", "none", id="P16_SAP_5y_20_yahoo_none"),
    pytest.param("TTE.PA", "6m", 252, "eodhd", "none", id="P17_TTE_6m_252_eodhd_none"),
    pytest.param("TTE.PA", "1y", 60, "yahoo", "^STOXX50E", id="P18_TTE_1y_60_yahoo_stoxx"),
    pytest.param("TTE.PA", "3y", 20, "yahoo", "^GDAXI", id="P19_TTE_3y_20_yahoo_dax"),
    pytest.param("TTE.PA", "5y", 60, "eodhd", "^STOXX50E", id="P20_TTE_5y_60_eodhd_stoxx"),
    pytest.param("^STOXX50E", "6m", 20, "yahoo", "none", id="P21_STOXX_6m_20_yahoo_none"),
    pytest.param("^STOXX50E", "1y", 252, "eodhd", "^GDAXI", id="P22_STOXX_1y_252_eodhd_dax"),
    pytest.param("^STOXX50E", "3y", 60, "yahoo", "^STOXX50E", id="P23_STOXX_3y_60_yahoo_self"),
    pytest.param("^STOXX50E", "5y", 252, "eodhd", "none", id="P24_STOXX_5y_252_eodhd_none"),
    pytest.param("^GDAXI", "6m", 60, "yahoo", "^STOXX50E", id="P25_DAX_6m_60_yahoo_stoxx"),
    pytest.param("^GDAXI", "1y", 20, "eodhd", "none", id="P26_DAX_1y_20_eodhd_none"),
    pytest.param("^GDAXI", "3y", 252, "eodhd", "^GDAXI", id="P27_DAX_3y_252_eodhd_self"),
    pytest.param("^GDAXI", "5y", 20, "yahoo", "^STOXX50E", id="P28_DAX_5y_20_yahoo_stoxx"),
]


@pytest.mark.api
@pytest.mark.parametrize(
    ("symbol", "period", "window", "source", "benchmark"),
    VOLATILITY_PAIRWISE_CASES,
)
def test_t3_volatility_pairwise(
    api_client: httpx.Client,
    symbol: str,
    period: str,
    window: int,
    source: str,
    benchmark: str,
) -> None:
    encoded_sym = quote(symbol, safe="")
    resp = api_client.get(
        f"/api/v1/volatility/{encoded_sym}",
        params={
            "period": period,
            "window": window,
            "source": source,
            "benchmark": benchmark,
        },
    )
    assert resp.status_code == 200
    assert_no_nan_inf_text(resp.text, f"volatility {symbol}")
    data = resp.json()
    validate_volatility_response(
        data,
        expected_symbol=symbol,
        expected_period=period,
        expected_window=window,
        expected_source=source,
        expected_benchmark=benchmark,
    )
    assert_volatility_math_invariants(data)

    # Warm-up zero leading null check on Yahoo 6m/1y with 252D
    if source == "yahoo" and window == 252 and period in {"6m", "1y"}:
        assert data["series"][0]["vol_primary"] is not None

    # Self-benchmark check on ^STOXX50E (P23)
    if symbol == "^STOXX50E" and benchmark == "^STOXX50E":
        if data["kpis"]["relative_vol"] is not None:
            assert math.isclose(data["kpis"]["relative_vol"], 1.0, abs_tol=0.02)
        if data["kpis"]["beta_60d"] is not None:
            assert math.isclose(data["kpis"]["beta_60d"], 1.0, abs_tol=0.02)


# ---------------------------------------------------------------------------
# B. 14 /api/v1/compare-sources/{symbol} Full Cartesian Matrix (7 x 2)
# ---------------------------------------------------------------------------

COMPARE_MATRIX_CASES = [
    pytest.param(sym, win, id=f"cmp_{sym}_{win}")
    for sym in REGISTRY_ALL
    for win in (20, 60)
]


@pytest.mark.api
@pytest.mark.parametrize(("symbol", "window"), COMPARE_MATRIX_CASES)
def test_t3_compare_sources_matrix(
    api_client: httpx.Client,
    symbol: str,
    window: int,
) -> None:
    encoded_sym = quote(symbol, safe="")
    resp = api_client.get(f"/api/v1/compare-sources/{encoded_sym}", params={"window": window})
    assert resp.status_code == 200
    assert_no_nan_inf_text(resp.text, f"compare-sources {symbol} {window}")
    data = resp.json()
    validate_source_comparison_response(data, expected_symbol=symbol, expected_window=window)
    assert data["comparison_available"] is True
    assert_reconciliation_math_invariants(data)


# ---------------------------------------------------------------------------
# C. 6 Frontend UI Pairwise Combinations (Ticker x Tab x Theme x Parkinson)
# ---------------------------------------------------------------------------

UI_PAIRWISE_CASES = [
    pytest.param("S92.DE", "tab1", "dark", False, id="ui_p01_S92_tab1_dark_parkOff"),
    pytest.param("S92.DE", "tab2", "light", True, id="ui_p02_S92_tab2_light_parkOn"),
    pytest.param("ENR.DE", "tab1", "light", True, id="ui_p03_ENR_tab1_light_parkOn"),
    pytest.param("ENR.DE", "tab2", "dark", False, id="ui_p04_ENR_tab2_dark_parkOff"),
    pytest.param("SU.PA", "tab1", "dark", True, id="ui_p05_SUPA_tab1_dark_parkOn"),
    pytest.param("SU.PA", "tab2", "light", False, id="ui_p06_SUPA_tab2_light_parkOff"),
]


@pytest.mark.ui
@pytest.mark.parametrize(
    ("ticker", "tab", "theme", "parkinson_on"),
    UI_PAIRWISE_CASES,
)
def test_t3_ui_pairwise(
    page: Page,
    frontend_url: str,
    ticker: str,
    tab: str,
    theme: str,
    parkinson_on: bool,
) -> None:
    goto_dashboard(page, frontend_url)

    if ticker in {"S92.DE", "ENR.DE"}:
        if ticker != "S92.DE":
            with page.expect_response(
                lambda r: f"/api/v1/volatility/{ticker}" in r.url and r.status == 200
            ):
                select_quickpick_ticker(page, ticker)
    else:
        with page.expect_response(
            lambda r: f"/api/v1/volatility/{ticker}" in r.url and r.status == 200
        ):
            select_peer_ticker(page, ticker)

    wait_for_dashboard_settled(page)

    if theme == "light" and get_html_is_dark(page):
        assert toggle_theme(page) is False
    elif theme == "dark" and not get_html_is_dark(page):
        assert toggle_theme(page) is True

    if parkinson_on:
        open_tab_analysis(page)
        sw = get_parkinson_switch(page)
        sw.click()

    if tab == "tab2":
        with page.expect_response(
            lambda r: f"/api/v1/compare-sources/{ticker}" in r.url and r.status == 200
        ):
            open_tab_audit(page)
        wait_for_dashboard_settled(page)
        expect(page.locator("table").first).to_be_visible()
    else:
        open_tab_analysis(page)
        wait_for_dashboard_settled(page)
        expect(page.get_by_text("Aujourd'hui").first).to_be_visible()

    body = get_body_text(page)
    assert_no_broken_dom_tokens(body)
    assert_ui_french_no_forbidden_english(body)
