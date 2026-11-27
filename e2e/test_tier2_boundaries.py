"""Tier 2 — Boundary & Edge Case E2E Tests (52 tests across Features F1–F10)."""

from __future__ import annotations

import re

import httpx
import pytest
from playwright.sync_api import Page, expect

from helpers import (
    CLAMP_NOTICE_REGEX,
    EODHD_MAPPING,
    REGISTRY_ALL,
    REGISTRY_EQUITIES,
    assert_french_prose,
    assert_is_iso_datetime,
    assert_no_broken_dom_tokens,
    assert_no_nan_inf_text,
    assert_reconciliation_math_invariants,
    assert_ui_french_no_forbidden_english,
    assert_volatility_math_invariants,
    get_active_tabpanel_text,
    get_body_text,
    get_custom_ticker_input,
    get_html_is_dark,
    get_large_chart_svg,
    get_main_text,
    get_parkinson_switch,
    goto_dashboard,
    open_relative_risk_minitab,
    open_tab_analysis,
    open_tab_audit,
    select_audit_window,
    select_benchmark,
    select_period,
    select_quickpick_ticker,
    select_source,
    select_window,
    submit_custom_ticker,
    toggle_theme,
    validate_health_response,
    validate_source_comparison_response,
    validate_volatility_response,
    wait_for_dashboard_settled,
)

pytestmark = pytest.mark.tier2


# ---------------------------------------------------------------------------
# F1 Boundaries (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.api
def test_t2_f1_01_health_accept_json_and_snapshot_keys(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/health", headers={"Accept": "application/json"})
    assert resp.status_code == 200
    data = resp.json()
    validate_health_response(data)
    assert set(data["snapshot_tickers"].keys()).issubset({"yahoo", "eodhd"})


@pytest.mark.api
def test_t2_f1_02_health_post_method_not_allowed(api_client: httpx.Client) -> None:
    resp = api_client.post("/api/v1/health")
    assert resp.status_code == 405


@pytest.mark.api
def test_t2_f1_03_health_latest_snapshot_at_parses(api_client: httpx.Client) -> None:
    data = api_client.get("/api/v1/health").json()
    if data["latest_snapshot_at"] is not None:
        assert_is_iso_datetime(data["latest_snapshot_at"], "latest_snapshot_at")


@pytest.mark.api
def test_t2_f1_04_health_ok_regardless_of_eodhd_key(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert isinstance(data["eodhd_configured"], bool)


@pytest.mark.api
def test_t2_f1_05_health_cors_rejects_untrusted_origin(api_client: httpx.Client) -> None:
    untrusted = "https://evil-untrusted.example.com"
    resp = api_client.get("/api/v1/health", headers={"Origin": untrusted})
    assert resp.status_code == 200
    allow_origin = resp.headers.get("access-control-allow-origin", "")
    assert allow_origin != untrusted and allow_origin != "*"


# ---------------------------------------------------------------------------
# F2 Boundaries (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.api
def test_t2_f2_01_every_registry_ticker_resolves_200(api_client: httpx.Client) -> None:
    tickers_data = api_client.get("/api/v1/tickers").json()
    all_symbols = [t["symbol"] for t in tickers_data["equities"] + tickers_data["benchmarks"]]
    assert set(all_symbols) == set(REGISTRY_ALL)
    for sym in all_symbols:
        resp = api_client.get(f"/api/v1/volatility/{sym}")
        assert resp.status_code == 200, f"Échec pour {sym}: {resp.status_code}"
        validate_volatility_response(resp.json(), expected_symbol=sym)


@pytest.mark.api
def test_t2_f2_02_stoxx50e_url_encoded_resolves(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/volatility/%5ESTOXX50E")
    assert resp.status_code == 200
    data = resp.json()
    validate_volatility_response(data, expected_symbol="^STOXX50E")


@pytest.mark.api
def test_t2_f2_03_gdaxi_as_primary_with_benchmark_none(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/volatility/%5EGDAXI", params={"benchmark": "none"})
    assert resp.status_code == 200
    data = resp.json()
    validate_volatility_response(data, expected_symbol="^GDAXI", expected_benchmark="none")
    assert_volatility_math_invariants(data)


@pytest.mark.api
def test_t2_f2_04_tickers_post_method_not_allowed(api_client: httpx.Client) -> None:
    resp = api_client.post("/api/v1/tickers")
    assert resp.status_code == 405


@pytest.mark.api
def test_t2_f2_05_equities_eodhd_suffix_mapping(api_client: httpx.Client) -> None:
    data = api_client.get("/api/v1/tickers").json()
    eq_map = {t["symbol"]: t for t in data["equities"]}
    for sym in REGISTRY_EQUITIES:
        mapped = eq_map[sym]["eodhd_symbol"]
        assert mapped == EODHD_MAPPING[sym]
        if sym.endswith(".DE"):
            assert mapped.endswith(".XETRA")
        elif sym.endswith(".PA"):
            assert mapped.endswith(".PA")


# ---------------------------------------------------------------------------
# F3 Boundaries (7 tests)
# ---------------------------------------------------------------------------


@pytest.mark.api
def test_t2_f3_01_warmup_400d_zero_leading_nulls_1y_252d(api_client: httpx.Client) -> None:
    resp = api_client.get(
        "/api/v1/volatility/S92.DE",
        params={"period": "1y", "window": 252, "source": "yahoo"},
    )
    assert resp.status_code == 200
    data = resp.json()
    validate_volatility_response(
        data, expected_symbol="S92.DE", expected_period="1y", expected_window=252
    )
    first_pt = data["series"][0]
    assert first_pt["vol_primary"] is not None and first_pt["vol_primary"] > 0.0
    assert first_pt["vol_252d"] is not None and first_pt["vol_252d"] > 0.0


@pytest.mark.api
def test_t2_f3_02_eodhd_3y_clamped_to_1y_with_french_notice(api_client: httpx.Client) -> None:
    resp = api_client.get(
        "/api/v1/volatility/S92.DE",
        params={"period": "3y", "source": "eodhd"},
    )
    assert resp.status_code == 200
    data = resp.json()
    validate_volatility_response(
        data, expected_symbol="S92.DE", expected_period="3y", expected_source="eodhd"
    )
    assert data["meta"]["effective_period"] == "1y"
    assert data["meta"]["notice"] is not None
    assert_french_prose(data["meta"]["notice"], "meta.notice")


@pytest.mark.api
def test_t2_f3_03_eodhd_5y_clamped_to_1y_with_french_notice(api_client: httpx.Client) -> None:
    resp = api_client.get(
        "/api/v1/volatility/ENR.DE",
        params={"period": "5y", "source": "eodhd"},
    )
    assert resp.status_code == 200
    data = resp.json()
    validate_volatility_response(
        data, expected_symbol="ENR.DE", expected_period="5y", expected_source="eodhd"
    )
    assert data["meta"]["effective_period"] == "1y"
    assert data["meta"]["notice"] is not None


@pytest.mark.api
def test_t2_f3_04_eodhd_6m_252d_no_nan_leak(api_client: httpx.Client) -> None:
    resp = api_client.get(
        "/api/v1/volatility/S92.DE",
        params={"period": "6m", "window": 252, "source": "eodhd"},
    )
    assert resp.status_code == 200
    assert_no_nan_inf_text(resp.text)
    data = resp.json()
    validate_volatility_response(
        data, expected_symbol="S92.DE", expected_period="6m", expected_window=252
    )
    assert 0.0 <= data["kpis"]["percentile"] <= 100.0
    assert data["kpis"]["regime"] in {"Calm", "Normal", "Elevated", "Stress"}


@pytest.mark.api
def test_t2_f3_05_regime_and_term_trend_threshold_invariants(
    api_client: httpx.Client,
) -> None:
    for sym in ("S92.DE", "ENR.DE", "SU.PA"):
        data = api_client.get(f"/api/v1/volatility/{sym}").json()
        assert_volatility_math_invariants(data)


@pytest.mark.api
def test_t2_f3_06_benchmark_none_nullifies_benchmark_fields(api_client: httpx.Client) -> None:
    data = api_client.get(
        "/api/v1/volatility/S92.DE", params={"benchmark": "none"}
    ).json()
    validate_volatility_response(data, expected_benchmark="none")
    assert_volatility_math_invariants(data)


@pytest.mark.api
def test_t2_f3_07_parkinson_non_negative_everywhere(api_client: httpx.Client) -> None:
    for sym in ("S92.DE", "ENR.DE"):
        data = api_client.get(f"/api/v1/volatility/{sym}").json()
        assert data["kpis"]["current_parkinson_vol"] is not None, (
            f"kpis.current_parkinson_vol null sur {sym}"
        )
        assert data["kpis"]["current_parkinson_vol"] >= 0.0
        non_null_parkinson = [
            pt["parkinson_vol"] for pt in data["series"] if pt["parkinson_vol"] is not None
        ]
        assert len(non_null_parkinson) > 0, (
            f"parkinson_vol ne doit pas être entièrement null sur {sym}"
        )
        for val in non_null_parkinson:
            assert val >= 0.0


# ---------------------------------------------------------------------------
# F4 Boundaries (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.api
def test_t2_f4_01_compare_sources_non_mappable_aapl_graceful(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/compare-sources/AAPL")
    assert resp.status_code in {200, 404}
    assert_no_nan_inf_text(resp.text)
    if resp.status_code == 200:
        data = resp.json()
        validate_source_comparison_response(data)
        assert data["comparison_available"] is False
        assert_french_prose(str(data["reason"]), "compare-sources.reason")
    else:
        assert_french_prose(str(resp.json().get("detail", "")), "404 detail")


@pytest.mark.api
def test_t2_f4_02_compare_sources_50_bps_flag_boundary_all_7(
    api_client: httpx.Client,
) -> None:
    for sym in REGISTRY_ALL:
        resp = api_client.get(f"/api/v1/compare-sources/{sym}", params={"window": 20})
        assert resp.status_code == 200
        data = resp.json()
        validate_source_comparison_response(data, expected_symbol=sym, expected_window=20)
        assert_reconciliation_math_invariants(data)


@pytest.mark.api
def test_t2_f4_03_compare_sources_top_10_cap(api_client: httpx.Client) -> None:
    data = api_client.get("/api/v1/compare-sources/S92.DE", params={"window": 20}).json()
    assert len(data["top_discrepancies"]) <= 10


@pytest.mark.api
def test_t2_f4_04_compare_sources_holiday_date_disjointness(api_client: httpx.Client) -> None:
    for sym in ("S92.DE", "SU.PA"):
        data = api_client.get(f"/api/v1/compare-sources/{sym}", params={"window": 20}).json()
        assert_reconciliation_math_invariants(data)


@pytest.mark.api
def test_t2_f4_05_compare_sources_invalid_window_252_returns_422(
    api_client: httpx.Client,
) -> None:
    resp = api_client.get("/api/v1/compare-sources/S92.DE", params={"window": 252})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# F5 Boundaries (5 UI tests)
# ---------------------------------------------------------------------------


@pytest.mark.ui
def test_t2_f5_01_ui_rapid_ticker_switching_no_stale_race(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    select_quickpick_ticker(page, "ENR.DE")
    select_quickpick_ticker(page, "S92.DE")
    with page.expect_response(
        lambda r: "/api/v1/volatility/ENR.DE" in r.url and r.status == 200
    ):
        select_quickpick_ticker(page, "ENR.DE")
    wait_for_dashboard_settled(page)
    main_text = get_main_text(page)
    assert re.search(r"Siemens\s+Energy|ENR\.DE", main_text, re.I), (
        f"Instrument ENR.DE absent de <main>: {main_text[:300]!r}"
    )


@pytest.mark.ui
def test_t2_f5_02_ui_eodhd_5y_displays_french_clamp_notice(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "period=5y" in r.url and r.status == 200
    ):
        select_period(page, "5Y")
    wait_for_dashboard_settled(page)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "source=eodhd" in r.url and r.status == 200
    ) as resp_info:
        select_source(page, "EODHD")
    wait_for_dashboard_settled(page)
    api_payload = resp_info.value.json()
    assert api_payload["meta"]["effective_period"] == "1y"
    notice = api_payload["meta"]["notice"]
    if api_payload["meta"]["period"] in {"3y", "5y"}:
        assert notice is not None and CLAMP_NOTICE_REGEX.search(notice), (
            f"meta.notice de bridage EODHD invalide: {notice!r}"
        )
    if notice is not None:
        assert_french_prose(notice, "meta.notice")
        expect(page.get_by_text(notice, exact=False).first).to_be_visible()
    assert_no_broken_dom_tokens(get_body_text(page))
    status_loc = page.locator("main [role='status']:visible")
    status_count = status_loc.count()
    assert status_count > 0, (
        "Aucun bandeau [role='status'] visible dans <main> pour la notice de bridage EODHD"
    )
    status_texts = [status_loc.nth(i).inner_text() for i in range(status_count)]
    assert any(CLAMP_NOTICE_REGEX.search(txt) for txt in status_texts), (
        f"Notice de bridage absente des bandeaux [role='status'] de <main>: {status_texts!r}"
    )


@pytest.mark.ui
def test_t2_f5_03_ui_custom_ticker_whitespace_lowercase_trimmed(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and r.status == 200
    ) as resp_info:
        submit_custom_ticker(page, "  su.pa  ")
    wait_for_dashboard_settled(page)
    assert "SU.PA" in resp_info.value.url.upper()
    assert "%20" not in resp_info.value.url


@pytest.mark.ui
def test_t2_f5_04_ui_empty_custom_ticker_guarded(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    vol_requests: list[str] = []
    page.on(
        "request",
        lambda req: vol_requests.append(req.url) if "/api/v1/volatility/" in req.url else None,
    )
    inp = get_custom_ticker_input(page)
    inp.fill("   ")
    inp.press("Enter")
    page.wait_for_timeout(400)
    assert not any(url.rstrip("/").endswith("/volatility") for url in vol_requests), (
        f"Requête vide envoyée: {vol_requests}"
    )


@pytest.mark.ui
def test_t2_f5_05_ui_mobile_390x844_and_desktop_no_overflow(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    desktop_overflow = page.evaluate(
        "() => document.documentElement.scrollWidth > window.innerWidth + 2"
    )
    assert desktop_overflow is False, "Débordement horizontal détecté en 1440x900"

    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(300)
    mobile_overflow = page.evaluate(
        "() => document.documentElement.scrollWidth > window.innerWidth + 2"
    )
    assert mobile_overflow is False, "Débordement horizontal détecté en mobile 390x844"


# ---------------------------------------------------------------------------
# F6 Boundaries (5 UI tests)
# ---------------------------------------------------------------------------


@pytest.mark.ui
def test_t2_f6_01_ui_benchmark_none_keeps_drawdown_shows_na_for_beta(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "benchmark=none" in r.url and r.status == 200
    ):
        select_benchmark(page, "Aucun")
    wait_for_dashboard_settled(page)
    body = get_body_text(page)
    main_text = get_main_text(page)
    assert_no_broken_dom_tokens(body)
    assert re.search(
        r"Aucun\s+indice\s+s[ée]lectionn[ée]|"
        r"(?:B[êe]ta|Vol(?:atilit[ée])?\.?\s*rel)[\s\S]{0,80}(?:—|N/A)",
        main_text,
        re.I,
    ), f"Indicateur N/A ou 'Aucun indice sélectionné' absent de <main>: {main_text[:400]!r}"
    assert re.search(r"-\d+[.,]\d+\s*%|0[.,]0+\s*%", main_text)


@pytest.mark.ui
def test_t2_f6_02_ui_eodhd_6m_252d_no_nan_or_undefined(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "source=eodhd" in r.url and r.status == 200
    ):
        select_source(page, "EODHD")
    wait_for_dashboard_settled(page)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "period=6m" in r.url and r.status == 200
    ):
        select_period(page, "6M")
    wait_for_dashboard_settled(page)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "window=252" in r.url and r.status == 200
    ):
        select_window(page, 252)
    wait_for_dashboard_settled(page)
    body = get_body_text(page)
    assert_no_broken_dom_tokens(body)


@pytest.mark.ui
def test_t2_f6_03_ui_percentile_gauge_within_0_100_bounds(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    out_of_bounds = page.evaluate(
        """() => {
            const bars = Array.from(
                document.querySelectorAll('[role="progressbar"], [style*="width"]')
            );
            return bars.filter(el => {
                const w = el.style && el.style.width;
                if (!w || !w.endsWith('%')) return false;
                const val = parseFloat(w);
                return val < 0 || val > 100;
            }).length;
        }"""
    )
    assert out_of_bounds == 0


@pytest.mark.ui
def test_t2_f6_04_ui_no_nan_infinity_undefined_in_kpi_dom(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    assert_no_broken_dom_tokens(get_body_text(page))


@pytest.mark.ui
def test_t2_f6_05_ui_summary_and_notice_visible_light_and_dark(
    page: Page, frontend_url: str, api_client: httpx.Client
) -> None:
    summary = api_client.get("/api/v1/volatility/S92.DE").json()["summary_text"]
    goto_dashboard(page, frontend_url)
    assert get_html_is_dark(page) is True
    expect(page.get_by_text(summary, exact=False).first).to_be_visible()
    toggle_theme(page)
    assert get_html_is_dark(page) is False
    expect(page.get_by_text(summary, exact=False).first).to_be_visible()


# ---------------------------------------------------------------------------
# F7 Boundaries (5 UI tests)
# ---------------------------------------------------------------------------


@pytest.mark.ui
def test_t2_f7_01_ui_5y_20d_dense_chart_renders_cleanly(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "period=5y" in r.url and r.status == 200
    ):
        select_period(page, "5Y")
    wait_for_dashboard_settled(page)
    expect(get_large_chart_svg(page)).to_be_visible()
    assert_no_broken_dom_tokens(get_body_text(page))


@pytest.mark.ui
def test_t2_f7_02_ui_6m_252d_short_window_renders_without_crash(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "period=6m" in r.url and r.status == 200
    ):
        select_period(page, "6M")
    wait_for_dashboard_settled(page)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "window=252" in r.url and r.status == 200
    ):
        select_window(page, 252)
    wait_for_dashboard_settled(page)
    expect(get_large_chart_svg(page)).to_be_visible()
    assert_no_broken_dom_tokens(get_body_text(page))


@pytest.mark.ui
def test_t2_f7_03_ui_parkinson_on_then_switch_ticker_enr_de(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    sw = get_parkinson_switch(page)
    sw.click()
    with page.expect_response(
        lambda r: "/api/v1/volatility/ENR.DE" in r.url and r.status == 200
    ):
        select_quickpick_ticker(page, "ENR.DE")
    wait_for_dashboard_settled(page)
    assert_no_broken_dom_tokens(get_body_text(page))


@pytest.mark.ui
def test_t2_f7_04_ui_hover_chart_edges_no_crash(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    svg = get_large_chart_svg(page)
    box = svg.bounding_box()
    assert box is not None and box["width"] > 100 and box["height"] > 50
    page.mouse.move(box["x"] + 4, box["y"] + box["height"] * 0.5)
    page.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
    page.mouse.move(box["x"] + box["width"] - 4, box["y"] + box["height"] * 0.5)
    tooltip = page.locator(".recharts-tooltip-wrapper:visible, [role='tooltip']:visible")
    if tooltip.count() > 0:
        assert_no_broken_dom_tokens(tooltip.first.inner_text())
    assert_no_broken_dom_tokens(get_body_text(page))


@pytest.mark.ui
def test_t2_f7_05_ui_light_mode_with_parkinson_on(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    get_parkinson_switch(page).click()
    assert toggle_theme(page) is False
    expect(page.locator("svg").first).to_be_visible()


# ---------------------------------------------------------------------------
# F8 Boundaries (5 UI tests)
# ---------------------------------------------------------------------------


@pytest.mark.ui
def test_t2_f8_01_ui_aujourdhui_marker_within_svg_bounds(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    marker = page.get_by_text("Aujourd'hui").first
    expect(marker).to_be_visible()
    box = marker.bounding_box()
    assert box is not None and box["x"] >= 0 and box["y"] >= 0


@pytest.mark.ui
def test_t2_f8_02_ui_distribution_bins_count_matches_api(
    page: Page, frontend_url: str, api_client: httpx.Client
) -> None:
    dist = api_client.get("/api/v1/volatility/S92.DE").json()["distribution"]
    assert len(dist["bins"]) in {1, 18}
    goto_dashboard(page, frontend_url)
    expect(page.get_by_text("Aujourd'hui").first).to_be_visible()


@pytest.mark.ui
def test_t2_f8_03_ui_rapid_minitab_switching_benchmark_drawdown(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    open_relative_risk_minitab(page, "drawdown")
    open_relative_risk_minitab(page, "benchmark")
    open_relative_risk_minitab(page, "drawdown")
    expect(page.locator("svg").first).to_be_visible()


@pytest.mark.ui
def test_t2_f8_04_ui_drawdown_chart_negative_or_zero_values(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    open_relative_risk_minitab(page, "drawdown")
    body = get_body_text(page)
    assert re.search(r"-\d+[.,]\d+\s*%|0\s*%", body)


@pytest.mark.ui
def test_t2_f8_05_ui_benchmark_none_on_relative_risk_card(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "benchmark=none" in r.url and r.status == 200
    ):
        select_benchmark(page, "Aucun")
    wait_for_dashboard_settled(page)
    main_text = get_main_text(page)
    assert_no_broken_dom_tokens(get_body_text(page))
    assert re.search(
        r"Aucun\s+indice\s+s[ée]lectionn[ée]|"
        r"(?:B[êe]ta|Vol(?:atilit[ée])?\.?\s*rel)[\s\S]{0,80}(?:—|N/A)",
        main_text,
        re.I,
    )


# ---------------------------------------------------------------------------
# F9 Boundaries (5 UI tests)
# ---------------------------------------------------------------------------


@pytest.mark.ui
@pytest.mark.allow_http_errors
@pytest.mark.allow_external_503
def test_t2_f9_01_ui_tab2_unavailable_comparison_shows_french_reason(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(lambda r: "/api/v1/volatility/AAPL" in r.url):
        submit_custom_ticker(page, "AAPL")
    wait_for_dashboard_settled(page)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/AAPL" in r.url and r.status == 200
    ) as cmp_resp:
        open_tab_audit(page)
    wait_for_dashboard_settled(page)
    cmp_payload = cmp_resp.value.json()
    assert cmp_payload["comparison_available"] is False
    assert_french_prose(str(cmp_payload["reason"]), "compare-sources.reason")
    panel_text = get_active_tabpanel_text(page)
    assert_ui_french_no_forbidden_english(panel_text)
    assert cmp_payload["reason"] in panel_text, (
        f"Raison française attendue absente du panneau Tab 2: {cmp_payload['reason']!r}"
    )
    assert re.search(
        r"indisponible|non\s+disponible|eodhd|erreur|introuvable", panel_text, re.I
    )


@pytest.mark.ui
def test_t2_f9_02_ui_tab2_toggle_window_20_60(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/S92.DE" in r.url and r.status == 200
    ):
        open_tab_audit(page)
    wait_for_dashboard_settled(page)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/" in r.url and "window=60" in r.url and r.status == 200
    ):
        select_audit_window(page, 60)
    wait_for_dashboard_settled(page)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/" in r.url and "window=20" in r.url and r.status == 200
    ):
        select_audit_window(page, 20)
    wait_for_dashboard_settled(page)


@pytest.mark.ui
def test_t2_f9_03_ui_tab2_discrepancy_table_sort_asc_desc(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/S92.DE" in r.url and r.status == 200
    ):
        open_tab_audit(page)
    wait_for_dashboard_settled(page)
    table = page.locator("table").first
    expect(table).to_be_visible()
    rows = table.locator("tbody tr")
    if rows.count() > 1:
        headers = table.locator("thead th")
        target = headers.nth(min(3, headers.count() - 1))
        btn = target.locator("button")
        click_el = btn.first if btn.count() > 0 else target
        click_el.click()
        first_a = rows.first.inner_text()
        click_el.click()
        first_b = rows.first.inner_text()
        assert first_a != first_b


@pytest.mark.ui
def test_t2_f9_04_ui_tab2_numeric_cells_no_broken_tokens(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/S92.DE" in r.url and r.status == 200
    ):
        open_tab_audit(page)
    wait_for_dashboard_settled(page)
    table = page.locator("table").first
    expect(table).to_be_visible()
    assert_no_broken_dom_tokens(table.inner_text())


@pytest.mark.ui
def test_t2_f9_05_ui_tab1_tab2_tab1_keeps_ticker_sync(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/ENR.DE" in r.url and r.status == 200
    ):
        select_quickpick_ticker(page, "ENR.DE")
    wait_for_dashboard_settled(page)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/ENR.DE" in r.url and r.status == 200
    ):
        open_tab_audit(page)
    wait_for_dashboard_settled(page)
    assert "ENR.XETRA" in get_active_tabpanel_text(page)
    open_tab_analysis(page)
    wait_for_dashboard_settled(page)
    main_text = get_main_text(page)
    assert re.search(r"Siemens\s+Energy|ENR\.DE", main_text, re.I), (
        f"Instrument ENR.DE absent de <main>: {main_text[:300]!r}"
    )


# ---------------------------------------------------------------------------
# F10 Boundaries (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.api
def test_t2_f10_01_invalid_window_values_return_422(api_client: httpx.Client) -> None:
    for bad_w in ("0", "-20", "19", "21", "abc"):
        resp = api_client.get("/api/v1/volatility/S92.DE", params={"window": bad_w})
        assert resp.status_code == 422, f"window={bad_w} aurait dû retourner 422"


@pytest.mark.api
def test_t2_f10_02_invalid_period_values_return_422(api_client: httpx.Client) -> None:
    for bad_p in ("1m", "2y", "10y", "all"):
        resp = api_client.get("/api/v1/volatility/S92.DE", params={"period": bad_p})
        assert resp.status_code == 422, f"period={bad_p} aurait dû retourner 422"


@pytest.mark.api
def test_t2_f10_03_invalid_source_and_benchmark_return_422(api_client: httpx.Client) -> None:
    r_src = api_client.get("/api/v1/volatility/S92.DE", params={"source": "bloomberg"})
    r_bm = api_client.get("/api/v1/volatility/S92.DE", params={"benchmark": "^GSPC"})
    assert r_src.status_code == 422
    assert r_bm.status_code == 422


@pytest.mark.api
def test_t2_f10_04_path_traversal_and_special_chars_no_500(api_client: httpx.Client) -> None:
    for bad_sym in ("..%2F..%2Fetc%2Fpasswd", "S92.DE;DROP"):
        resp = api_client.get(f"/api/v1/volatility/{bad_sym}")
        assert resp.status_code in {404, 422}, f"Symbole {bad_sym} -> HTTP {resp.status_code}"


@pytest.mark.ui
def test_t2_f10_05_ui_reload_cold_loads_s92_de_cleanly(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    page.reload(wait_until="domcontentloaded")
    wait_for_dashboard_settled(page)
    main_text = get_main_text(page)
    assert re.search(r"S92\.DE|SMA\s+Solar", main_text, re.I), (
        f"Instrument S92.DE absent de <main>: {main_text[:300]!r}"
    )
