"""Tier 1 — Functional Baseline E2E Tests (50 tests across Features F1–F10)."""

from __future__ import annotations

import re

import httpx
import pytest
from playwright.sync_api import Page, expect

from helpers import (
    EODHD_MAPPING,
    FRENCH_FLAG_LABELS,
    FRENCH_REGIME_LABELS,
    FRENCH_TERM_LABELS,
    REGISTRY_ALL,
    REGISTRY_BENCHMARKS,
    REGISTRY_DEFAULTS,
    REGISTRY_PEERS,
    assert_french_prose,
    assert_is_iso_datetime,
    assert_no_broken_dom_tokens,
    assert_no_nan_inf_text,
    assert_reconciliation_math_invariants,
    assert_ui_french_no_forbidden_english,
    assert_volatility_math_invariants,
    get_active_tabpanel_text,
    get_body_text,
    get_freshness_badge_locator,
    get_html_is_dark,
    get_large_chart_svg,
    get_main_text,
    get_parkinson_switch,
    goto_dashboard,
    open_relative_risk_minitab,
    open_tab_audit,
    select_benchmark,
    select_peer_ticker,
    select_period,
    select_quickpick_ticker,
    select_source,
    select_window,
    submit_custom_ticker,
    toggle_theme,
    validate_health_response,
    validate_source_comparison_response,
    validate_tickers_response,
    validate_volatility_response,
    wait_for_dashboard_settled,
)

pytestmark = pytest.mark.tier1


# ---------------------------------------------------------------------------
# F1 — Service Health & Store Readiness (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.api
def test_t1_f1_01_health_status_ok(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/health")
    assert resp.status_code == 200
    assert_no_nan_inf_text(resp.text, "/api/v1/health")
    data = resp.json()
    validate_health_response(data)
    assert data["status"] == "ok"
    assert isinstance(data["service"], str) and len(data["service"].strip()) > 0


@pytest.mark.api
def test_t1_f1_02_health_types_eodhd_and_cache(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    validate_health_response(data)
    assert isinstance(data["eodhd_configured"], bool)
    assert isinstance(data["cached_tickers"], list)
    assert all(isinstance(item, str) for item in data["cached_tickers"])


@pytest.mark.api
def test_t1_f1_03_health_snapshot_tickers_yahoo_all_7(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    validate_health_response(data)
    for prov in ("yahoo", "eodhd"):
        assert prov in data["snapshot_tickers"], f"Clé '{prov}' absente de snapshot_tickers"
        snaps = set(data["snapshot_tickers"][prov])
        assert set(REGISTRY_ALL).issubset(snaps), (
            f"Snapshots {prov} incomplets: attendu {REGISTRY_ALL}, reçu {snaps}"
        )


@pytest.mark.api
def test_t1_f1_04_health_latest_snapshot_at_iso(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    validate_health_response(data)
    assert data["latest_snapshot_at"] is not None
    assert_is_iso_datetime(data["latest_snapshot_at"], "latest_snapshot_at")


@pytest.mark.api
def test_t1_f1_05_health_cors_allows_localhost_3000(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    assert resp.status_code == 200
    allow_origin = resp.headers.get("access-control-allow-origin", "")
    assert allow_origin in {"http://localhost:3000", "*"}

    preflight = api_client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert preflight.status_code in {200, 204}
    assert preflight.headers.get("access-control-allow-origin", "") in {
        "http://localhost:3000",
        "*",
    }


# ---------------------------------------------------------------------------
# F2 — Instrument Universe & Metadata (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.api
def test_t1_f2_01_tickers_counts(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/tickers")
    assert resp.status_code == 200
    assert_no_nan_inf_text(resp.text, "/api/v1/tickers")
    data = resp.json()
    validate_tickers_response(data)
    assert len(data["equities"]) == 5
    assert len(data["benchmarks"]) == 2


@pytest.mark.api
def test_t1_f2_02_tickers_default_equities(api_client: httpx.Client) -> None:
    data = api_client.get("/api/v1/tickers").json()
    eq_map = {item["symbol"]: item for item in data["equities"]}
    for sym in REGISTRY_DEFAULTS:
        assert eq_map[sym]["is_default"] is True
        assert eq_map[sym]["kind"] == "equity"
        assert eq_map[sym]["currency"] == "EUR"


@pytest.mark.api
def test_t1_f2_03_tickers_peers_and_eodhd_mapping(api_client: httpx.Client) -> None:
    data = api_client.get("/api/v1/tickers").json()
    eq_map = {item["symbol"]: item for item in data["equities"]}
    for sym in REGISTRY_PEERS:
        assert sym in eq_map
        assert eq_map[sym]["is_default"] is False
        assert eq_map[sym]["eodhd_symbol"] == EODHD_MAPPING[sym]


@pytest.mark.api
def test_t1_f2_04_tickers_benchmarks_mapped(api_client: httpx.Client) -> None:
    data = api_client.get("/api/v1/tickers").json()
    bm_map = {item["symbol"]: item for item in data["benchmarks"]}
    for sym in REGISTRY_BENCHMARKS:
        assert sym in bm_map
        assert bm_map[sym]["kind"] == "benchmark"
        assert bm_map[sym]["eodhd_symbol"] == EODHD_MAPPING[sym]


@pytest.mark.api
def test_t1_f2_05_tickers_all_7_required_keys(api_client: httpx.Client) -> None:
    data = api_client.get("/api/v1/tickers").json()
    validate_tickers_response(data)


# ---------------------------------------------------------------------------
# F3 — Volatility & Risk Analytics (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.api
def test_t1_f3_01_volatility_default_s92_de(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/volatility/S92.DE")
    assert resp.status_code == 200
    assert_no_nan_inf_text(resp.text, "/api/v1/volatility/S92.DE")
    data = resp.json()
    validate_volatility_response(
        data,
        expected_symbol="S92.DE",
        expected_period="3y",
        expected_window=20,
        expected_source="yahoo",
        expected_benchmark="^STOXX50E",
    )
    assert_volatility_math_invariants(data)


@pytest.mark.api
def test_t1_f3_02_volatility_enr_de_ddof1_sqrt252(api_client: httpx.Client) -> None:
    resp = api_client.get(
        "/api/v1/volatility/ENR.DE",
        params={"period": "3y", "window": 20, "source": "yahoo", "benchmark": "^STOXX50E"},
    )
    assert resp.status_code == 200
    assert_no_nan_inf_text(resp.text)
    data = resp.json()
    validate_volatility_response(
        data,
        expected_symbol="ENR.DE",
        expected_period="3y",
        expected_window=20,
        expected_source="yahoo",
        expected_benchmark="^STOXX50E",
    )
    assert data["kpis"]["current_vol"] == pytest.approx(data["kpis"]["vol_20d"], abs=1e-6)
    assert_volatility_math_invariants(data)


@pytest.mark.api
def test_t1_f3_03_volatility_s92_de_window_60(api_client: httpx.Client) -> None:
    resp = api_client.get(
        "/api/v1/volatility/S92.DE",
        params={"period": "3y", "window": 60},
    )
    assert resp.status_code == 200
    data = resp.json()
    validate_volatility_response(data, expected_symbol="S92.DE", expected_window=60)
    assert_volatility_math_invariants(data)


@pytest.mark.api
def test_t1_f3_04_volatility_s92_de_eodhd_1y(api_client: httpx.Client) -> None:
    resp = api_client.get(
        "/api/v1/volatility/S92.DE",
        params={"period": "1y", "source": "eodhd"},
    )
    assert resp.status_code == 200
    assert_no_nan_inf_text(resp.text)
    data = resp.json()
    validate_volatility_response(
        data, expected_symbol="S92.DE", expected_period="1y", expected_source="eodhd"
    )
    assert data["meta"]["effective_period"] == "1y"


@pytest.mark.api
def test_t1_f3_05_volatility_enr_de_dax_benchmark(api_client: httpx.Client) -> None:
    resp = api_client.get(
        "/api/v1/volatility/ENR.DE",
        params={"benchmark": "^GDAXI"},
    )
    assert resp.status_code == 200
    data = resp.json()
    validate_volatility_response(data, expected_symbol="ENR.DE", expected_benchmark="^GDAXI")
    assert_volatility_math_invariants(data)
    assert any(pt["bench_vol"] is not None for pt in data["series"])
    assert any(pt["relative_vol"] is not None for pt in data["series"])
    assert any(pt["beta_60d"] is not None for pt in data["series"])


# ---------------------------------------------------------------------------
# F4 — Dual-Source Reconciliation & Audit (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.api
def test_t1_f4_01_compare_sources_s92_de_20d(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/compare-sources/S92.DE", params={"window": 20})
    assert resp.status_code == 200
    assert_no_nan_inf_text(resp.text)
    data = resp.json()
    validate_source_comparison_response(data, expected_symbol="S92.DE", expected_window=20)
    assert data["comparison_available"] is True
    assert data["audit"]["shared_days"] == len(data["series"])


@pytest.mark.api
def test_t1_f4_02_compare_sources_enr_de_formulas(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/compare-sources/ENR.DE", params={"window": 20})
    assert resp.status_code == 200
    data = resp.json()
    validate_source_comparison_response(data, expected_symbol="ENR.DE", expected_window=20)
    assert data["comparison_available"] is True
    assert_reconciliation_math_invariants(data)


@pytest.mark.api
def test_t1_f4_03_compare_sources_s92_de_60d(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/compare-sources/S92.DE", params={"window": 60})
    assert resp.status_code == 200
    data = resp.json()
    validate_source_comparison_response(data, expected_symbol="S92.DE", expected_window=60)
    assert data["comparison_available"] is True
    assert data["meta"]["window"] == 60
    if data["audit"]["vol_rmse_pp"] is not None:
        assert data["audit"]["vol_rmse_pp"] >= 0.0
    assert (
        data["audit"]["mean_abs_close_diff_bps"]
        <= data["audit"]["max_abs_close_diff_bps"] + 1e-6
    )


@pytest.mark.api
def test_t1_f4_04_compare_sources_sap_de_top_discrepancies(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/compare-sources/SAP.DE", params={"window": 20})
    assert resp.status_code == 200
    data = resp.json()
    validate_source_comparison_response(data, expected_symbol="SAP.DE", expected_window=20)
    assert data["comparison_available"] is True
    assert_reconciliation_math_invariants(data)


@pytest.mark.api
def test_t1_f4_05_compare_sources_french_scope_note(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/compare-sources/S92.DE")
    assert resp.status_code == 200
    data = resp.json()
    validate_source_comparison_response(data, expected_symbol="S92.DE")
    assert data["comparison_available"] is True
    assert data["reason"] is None
    assert_french_prose(data["meta"]["scope_note"], "meta.scope_note")


# ---------------------------------------------------------------------------
# F5 — Sticky Control Bar, Theme & Freshness Badge (5 UI tests)
# ---------------------------------------------------------------------------


@pytest.mark.ui
def test_t1_f5_01_ui_header_and_controls_present(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    expect(page.get_by_text("Volatility Desk").first).to_be_visible()
    expect(page.get_by_role("button", name=re.compile(r"S92\.DE", re.I)).first).to_be_visible()
    expect(page.get_by_role("button", name=re.compile(r"ENR\.DE", re.I)).first).to_be_visible()
    body = get_body_text(page)
    assert_ui_french_no_forbidden_english(body)


@pytest.mark.ui
def test_t1_f5_02_ui_quickpick_enr_de(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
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
def test_t1_f5_03_ui_select_peer_su_pa(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/SU.PA" in r.url and r.status == 200
    ):
        select_peer_ticker(page, "SU.PA")
    wait_for_dashboard_settled(page)
    main_text = get_main_text(page)
    assert re.search(r"Schneider\s+Electric|SU\.PA", main_text, re.I), (
        f"Instrument SU.PA absent de <main>: {main_text[:300]!r}"
    )


@pytest.mark.ui
def test_t1_f5_04_ui_switch_period_window_benchmark_source(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)

    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "period=1y" in r.url and r.status == 200
    ):
        select_period(page, "1Y")
    wait_for_dashboard_settled(page)

    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "window=60" in r.url and r.status == 200
    ):
        select_window(page, 60)
    wait_for_dashboard_settled(page)

    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url
        and ("benchmark=%5EGDAXI" in r.url or "benchmark=^GDAXI" in r.url)
        and r.status == 200
    ):
        select_benchmark(page, "DAX")
    wait_for_dashboard_settled(page)

    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "source=eodhd" in r.url and r.status == 200
    ):
        select_source(page, "EODHD")
    wait_for_dashboard_settled(page)


@pytest.mark.ui
def test_t1_f5_05_ui_theme_toggle_and_freshness_badge(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    assert get_html_is_dark(page) is True, "Le thème par défaut doit être sombre (classe dark)"
    badge = get_freshness_badge_locator(page)
    expect(badge).to_be_visible()
    badge.hover()
    new_is_dark = toggle_theme(page)
    assert new_is_dark is False


# ---------------------------------------------------------------------------
# F6 — Tab 1: Executive KPI Strip, PM Brief & Footer Disclosure (5 UI tests)
# ---------------------------------------------------------------------------


@pytest.mark.ui
def test_t1_f6_01_ui_kpi_cards_and_tabular_nums(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    body = get_body_text(page)
    assert_no_broken_dom_tokens(body)
    assert_ui_french_no_forbidden_english(body)
    # Check at least 4 KPI percentage/numeric elements use tabular-nums styling
    tabular_count = page.evaluate(
        """() => {
            const els = Array.from(document.querySelectorAll('*'));
            return els.filter(el => {
                const cs = getComputedStyle(el);
                return cs.fontVariantNumeric.includes('tabular-nums')
                    || el.className.toString().includes('tabular-nums');
            }).length;
        }"""
    )
    assert tabular_count >= 4, "Les KPIs doivent utiliser tabular-nums"


@pytest.mark.ui
def test_t1_f6_02_ui_kpi_regime_and_term_badges(
    page: Page, frontend_url: str, api_client: httpx.Client
) -> None:
    api_data = api_client.get("/api/v1/volatility/S92.DE").json()
    expected_regime = FRENCH_REGIME_LABELS[api_data["kpis"]["regime"]]
    expected_term = (
        FRENCH_TERM_LABELS[api_data["kpis"]["term_trend"]]
        if api_data["kpis"]["term_trend"]
        else None
    )

    goto_dashboard(page, frontend_url)
    main_text = get_main_text(page)
    kpi_region = re.split(r"\bDistribution\b", main_text, maxsplit=1, flags=re.I)[0]
    assert expected_regime in kpi_region, (
        f"Badge régime français '{expected_regime}' absent de la zone KPI: {kpi_region!r}"
    )
    if expected_term:
        assert expected_term in kpi_region, (
            f"Badge terme français '{expected_term}' absent de la zone KPI: {kpi_region!r}"
        )

    body = get_body_text(page)
    assert re.search(r"\bCalme\b", body) and re.search(r"\b[ÉE]lev[ée]\b", body), (
        "Les libellés français de régime ('Calme', 'Élevé') doivent être traduits dans l'UI"
    )
    assert not re.search(r"\b(?:Calm|Elevated|Expanding|Compressing)\b", body), (
        "Libellé anglais non traduit détecté dans l'UI"
    )


@pytest.mark.ui
def test_t1_f6_03_ui_kpi_zscore_relvol_drawdown(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    body = get_body_text(page)
    assert re.search(r"z-?score|σ", body, re.I), "Z-score introuvable dans la barre KPI"
    assert re.search(r"drawdown", body, re.I), "Drawdown introuvable dans la barre KPI"
    assert re.search(r"b[êe]ta|beta", body, re.I), "Bêta 60J introuvable dans la barre KPI"


@pytest.mark.ui
def test_t1_f6_04_ui_pm_risk_brief_matches_api(
    page: Page, frontend_url: str, api_client: httpx.Client
) -> None:
    api_data = api_client.get("/api/v1/volatility/S92.DE").json()
    summary = api_data["summary_text"]
    goto_dashboard(page, frontend_url)
    expect(page.get_by_text(summary, exact=False).first).to_be_visible()


@pytest.mark.ui
def test_t1_f6_05_ui_footer_french_disclosure(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    footer = page.locator("footer")
    text = footer.inner_text() if footer.count() > 0 else get_body_text(page)
    assert re.search(r"volatilit[ée]\s+r[ée]alis[ée]e", text, re.I)
    assert re.search(r"252", text)
    assert re.search(r"implicite", text, re.I)


# ---------------------------------------------------------------------------
# F7 — Tab 1: Synchronized Price & Vol Chart (5 UI tests)
# ---------------------------------------------------------------------------


@pytest.mark.ui
def test_t1_f7_01_ui_price_vol_chart_svg_renders(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    svgs = page.locator("svg")
    assert svgs.count() >= 2, "Les panneaux graphiques SVG doivent être rendus"


@pytest.mark.ui
def test_t1_f7_02_ui_vol_chart_reference_lines_p50_p90(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    body = get_body_text(page)
    assert re.search(r"P50|M[ée]diane", body, re.I)
    assert re.search(r"P90|Stress", body, re.I)


@pytest.mark.ui
def test_t1_f7_03_ui_parkinson_switch_toggle(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    sw = get_parkinson_switch(page)
    expect(sw).to_be_visible()
    aria_before = sw.get_attribute("aria-checked")
    if aria_before is not None:
        assert aria_before == "false", f"État initial inattendu: aria-checked={aria_before!r}"
        sw.click()
        expect(sw).to_have_attribute("aria-checked", "true")
    else:
        assert sw.is_checked() is False
        sw.click()
        expect(sw).to_be_checked()

    expect(
        page.get_by_text(re.compile(r"Parkinson\s*\(?\d+\s*[DJ]\)?", re.I)).first
    ).to_be_visible()

    if aria_before is not None:
        sw.click()
        expect(sw).to_have_attribute("aria-checked", "false")
    else:
        sw.click()
        expect(sw).not_to_be_checked()


@pytest.mark.ui
def test_t1_f7_04_ui_price_vol_chart_hover_tooltip(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    chart_svg = get_large_chart_svg(page)
    box = chart_svg.bounding_box()
    assert box is not None and box["width"] > 100 and box["height"] > 50
    cx = box["x"] + box["width"] * 0.5
    cy = box["y"] + box["height"] * 0.5
    page.mouse.move(cx - 5, cy)
    page.mouse.move(cx, cy)
    tooltip = page.locator(".recharts-tooltip-wrapper:visible, [role='tooltip']:visible")
    expect(tooltip.first).to_be_visible(timeout=3000)
    tip_text = tooltip.first.inner_text()
    assert tip_text.strip(), "Tooltip visible mais vide au survol du graphique"
    assert_no_broken_dom_tokens(tip_text)
    assert_no_broken_dom_tokens(get_body_text(page))


@pytest.mark.ui
def test_t1_f7_05_ui_window_20_to_252_updates_chart(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and "window=252" in r.url and r.status == 200
    ):
        select_window(page, 252)
    wait_for_dashboard_settled(page)
    assert_no_broken_dom_tokens(get_body_text(page))


# ---------------------------------------------------------------------------
# F8 — Tab 1: Distribution Histogram & Relative Risk Card (5 UI tests)
# ---------------------------------------------------------------------------


@pytest.mark.ui
def test_t1_f8_01_ui_distribution_histogram_renders(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    body = get_body_text(page)
    assert re.search(r"distribution|histogramme", body, re.I)


@pytest.mark.ui
def test_t1_f8_02_ui_distribution_marker_aujourdhui_not_today(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    expect(page.get_by_text("Aujourd'hui").first).to_be_visible()
    assert_ui_french_no_forbidden_english(get_body_text(page))


@pytest.mark.ui
def test_t1_f8_03_ui_relative_risk_benchmark_default(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    body = get_body_text(page)
    assert re.search(r"EURO\s*STOXX\s*50", body, re.I)


@pytest.mark.ui
def test_t1_f8_04_ui_relative_risk_drawdown_minitab(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    open_relative_risk_minitab(page, "drawdown")
    expect(page.get_by_text(re.compile(r"drawdown", re.I)).first).to_be_visible()


@pytest.mark.ui
def test_t1_f8_05_ui_benchmark_none_renders_na_cleanly(page: Page, frontend_url: str) -> None:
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


# ---------------------------------------------------------------------------
# F9 — Tab 2: Dual-Source Data Audit & Discrepancy Table (5 UI tests)
# ---------------------------------------------------------------------------


@pytest.mark.ui
def test_t1_f9_01_ui_tab2_audit_kpis_and_banner(
    page: Page, frontend_url: str, api_client: httpx.Client
) -> None:
    cmp_data = api_client.get("/api/v1/compare-sources/S92.DE", params={"window": 20}).json()
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/S92.DE" in r.url and r.status == 200
    ):
        open_tab_audit(page)
    wait_for_dashboard_settled(page)
    expect(page.get_by_text(cmp_data["meta"]["scope_note"], exact=False).first).to_be_visible()
    body = get_body_text(page)
    assert_ui_french_no_forbidden_english(body)


@pytest.mark.ui
def test_t1_f9_02_ui_tab2_overlay_and_spread_charts(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/S92.DE" in r.url and r.status == 200
    ):
        open_tab_audit(page)
    wait_for_dashboard_settled(page)
    expect(page.locator("svg >> visible=true").first).to_be_visible()
    body = get_body_text(page)
    assert re.search(r"\b(?:pp|bps)\b", body, re.I)


@pytest.mark.ui
def test_t1_f9_03_ui_tab2_top10_discrepancy_table_french_flags(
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
    expect(rows.first).to_be_visible()
    assert 1 <= rows.count() <= 10
    table_text = table.inner_text()
    assert_ui_french_no_forbidden_english(table_text)
    assert any(
        fr_flag in table_text for fr_flag in FRENCH_FLAG_LABELS.values()
    ), f"Drapeaux français attendus dans la table: {table_text!r}"


@pytest.mark.ui
def test_t1_f9_04_ui_tab2_discrepancy_table_sort(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/S92.DE" in r.url and r.status == 200
    ):
        open_tab_audit(page)
    wait_for_dashboard_settled(page)
    table = page.locator("table").first
    expect(table).to_be_visible()
    headers = table.locator("thead th")
    assert headers.count() >= 4
    first_row_before = table.locator("tbody tr").first.inner_text()
    # Click date or bps column header (button inside th or th itself)
    sort_target = headers.first.locator("button")
    if sort_target.count() > 0:
        sort_target.first.click()
    else:
        headers.first.click()
    first_row_after = table.locator("tbody tr").first.inner_text()
    if first_row_after == first_row_before:
        # Click again to reverse sort order
        if sort_target.count() > 0:
            sort_target.first.click()
        else:
            headers.first.click()
        first_row_after = table.locator("tbody tr").first.inner_text()
    assert table.locator("tbody tr").count() >= 1
    assert first_row_after != first_row_before or table.locator("tbody tr").count() == 1


@pytest.mark.ui
def test_t1_f9_05_ui_tab2_switch_ticker_enr_de(page: Page, frontend_url: str) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/S92.DE" in r.url and r.status == 200
    ):
        open_tab_audit(page)
    wait_for_dashboard_settled(page)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/ENR.DE" in r.url and r.status == 200
    ):
        select_quickpick_ticker(page, "ENR.DE")
    wait_for_dashboard_settled(page)
    panel_text = get_active_tabpanel_text(page)
    assert "ENR.XETRA" in panel_text, (
        f"Symbole EODHD 'ENR.XETRA' absent du panneau Tab 2: {panel_text[:400]!r}"
    )


# ---------------------------------------------------------------------------
# F10 — Cross-Cutting Validation, NaN/Inf Sanitization & Resilience (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.api
def test_t1_f10_01_volatility_invalid_period_422(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/volatility/S92.DE", params={"period": "invalid"})
    assert resp.status_code == 422


@pytest.mark.api
def test_t1_f10_02_volatility_unknown_symbol_404_french(api_client: httpx.Client) -> None:
    resp = api_client.get("/api/v1/volatility/NONEXISTENT_XYZ99.DE")
    assert resp.status_code == 404
    body = resp.json()
    assert "detail" in body
    assert_french_prose(str(body["detail"]), "404 detail")


@pytest.mark.api
def test_t1_f10_03_zero_nan_inf_across_endpoints(api_client: httpx.Client) -> None:
    endpoints = [
        "/api/v1/health",
        "/api/v1/tickers",
        "/api/v1/volatility/S92.DE",
        "/api/v1/volatility/ENR.DE?period=6m&window=252&source=eodhd",
        "/api/v1/compare-sources/S92.DE?window=20",
    ]
    for ep in endpoints:
        resp = api_client.get(ep)
        assert resp.status_code == 200
        assert_no_nan_inf_text(resp.text, ep)


@pytest.mark.ui
@pytest.mark.allow_http_errors
def test_t1_f10_04_ui_invalid_custom_symbol_french_error_and_recovery(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    submit_custom_ticker(page, "BADTICKER999")
    expect(
        page.get_by_text(
            re.compile(r"introuvable|inconnu|erreur|invalide|indisponible", re.I)
        ).first
    ).to_be_visible(timeout=10000)
    # Dashboard must remain interactive
    with page.expect_response(
        lambda r: "/api/v1/volatility/S92.DE" in r.url and r.status == 200
    ):
        select_quickpick_ticker(page, "S92.DE")
    wait_for_dashboard_settled(page)


@pytest.mark.ui
def test_t1_f10_05_ui_zero_console_or_5xx_across_tabs_and_defaults(
    page: Page, frontend_url: str
) -> None:
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/compare-sources/S92.DE" in r.url and r.status == 200
    ):
        open_tab_audit(page)
    wait_for_dashboard_settled(page)
    with page.expect_response(
        lambda r: "/api/v1/volatility/ENR.DE" in r.url and r.status == 200
    ):
        select_quickpick_ticker(page, "ENR.DE")
    wait_for_dashboard_settled(page)
    assert_no_broken_dom_tokens(get_body_text(page))
