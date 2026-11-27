"""Tier 4 — Realistic Portfolio Manager End-to-End Workflows (7 Playwright workflows)."""

from __future__ import annotations

import re

import httpx
import pytest
from playwright.sync_api import Page, expect

from helpers import (
    CLAMP_NOTICE_REGEX,
    FRENCH_FLAG_LABELS,
    FRENCH_REGIME_LABELS,
    FRENCH_TERM_LABELS,
    assert_french_prose,
    assert_no_broken_dom_tokens,
    assert_ui_french_no_forbidden_english,
    get_body_text,
    get_freshness_badge_locator,
    get_html_is_dark,
    get_main_text,
    get_parkinson_switch,
    goto_dashboard,
    open_relative_risk_minitab,
    open_tab_audit,
    select_audit_window,
    select_benchmark,
    select_peer_ticker,
    select_period,
    select_quickpick_ticker,
    select_source,
    select_window,
    submit_custom_ticker,
    toggle_theme,
    validate_health_response,
    wait_for_dashboard_settled,
)

pytestmark = [pytest.mark.tier4, pytest.mark.ui]


def test_t4_w1_morning_volatility_check(
    page: Page, frontend_url: str, api_client: httpx.Client
) -> None:
    """W1: Morning volatility check on default German equities S92.DE -> ENR.DE."""
    s92_api = api_client.get("/api/v1/volatility/S92.DE").json()
    enr_api = api_client.get("/api/v1/volatility/ENR.DE").json()

    goto_dashboard(page, frontend_url)
    assert get_html_is_dark(page) is True

    body_s92 = get_body_text(page)
    assert_no_broken_dom_tokens(body_s92)
    assert_ui_french_no_forbidden_english(body_s92)
    expect(page.get_by_text(s92_api["summary_text"], exact=False).first).to_be_visible()
    expect(page.get_by_text("Aujourd'hui").first).to_be_visible()
    kpi_s92 = re.split(r"\bDistribution\b", get_main_text(page), maxsplit=1, flags=re.I)[0]
    assert FRENCH_REGIME_LABELS[s92_api["kpis"]["regime"]] in kpi_s92

    tabular_count = page.evaluate(
        """() => Array.from(document.querySelectorAll('*')).filter(el =>
            getComputedStyle(el).fontVariantNumeric.includes('tabular-nums')
            || el.className.toString().includes('tabular-nums')
        ).length"""
    )
    assert tabular_count >= 4

    with page.expect_response(
        lambda r: "/api/v1/volatility/ENR.DE" in r.url and r.status == 200
    ):
        select_quickpick_ticker(page, "ENR.DE")
    wait_for_dashboard_settled(page)

    body_enr = get_body_text(page)
    assert_no_broken_dom_tokens(body_enr)
    assert_ui_french_no_forbidden_english(body_enr)
    expect(page.get_by_text(enr_api["summary_text"], exact=False).first).to_be_visible()
    kpi_enr = re.split(r"\bDistribution\b", get_main_text(page), maxsplit=1, flags=re.I)[0]
    assert FRENCH_REGIME_LABELS[enr_api["kpis"]["regime"]] in kpi_enr


def test_t4_w2_horizon_and_term_structure_drilldown(
    page: Page, frontend_url: str
) -> None:
    """W2: Horizon & term-structure drill-down on ENR.DE."""
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/ENR.DE" in r.url and r.status == 200
    ):
        select_quickpick_ticker(page, "ENR.DE")
    wait_for_dashboard_settled(page)

    for period in ("6M", "1Y", "5Y"):
        with page.expect_response(
            lambda r, p=period.lower(): "/api/v1/volatility/ENR.DE" in r.url
            and f"period={p}" in r.url
            and r.status == 200
        ):
            select_period(page, period)  # type: ignore[arg-type]
        wait_for_dashboard_settled(page)

    with page.expect_response(
        lambda r: "/api/v1/volatility/ENR.DE" in r.url
        and "period=1y" in r.url
        and r.status == 200
    ):
        select_period(page, "1Y")
    wait_for_dashboard_settled(page)

    for win in (60, 252):
        with page.expect_response(
            lambda r, w=win: "/api/v1/volatility/ENR.DE" in r.url
            and f"window={w}" in r.url
            and r.status == 200
        ):
            select_window(page, win)  # type: ignore[arg-type]
        wait_for_dashboard_settled(page)

    sw = get_parkinson_switch(page)
    sw.click()
    expect(
        page.get_by_text(re.compile(r"Parkinson\s*\(?\d+\s*[DJ]\)?", re.I)).first
    ).to_be_visible()

    open_relative_risk_minitab(page, "drawdown")
    body = get_body_text(page)
    assert_no_broken_dom_tokens(body)
    assert any(lbl in body for lbl in FRENCH_TERM_LABELS.values())
    assert re.search(r"-\d+[.,]\d+\s*%|0\s*%", body)


def test_t4_w3_french_peer_and_benchmark_comparison(
    page: Page, frontend_url: str
) -> None:
    """W3: French peer SU.PA & benchmark switching EURO STOXX 50 -> DAX -> Aucun."""
    goto_dashboard(page, frontend_url)
    with page.expect_response(
        lambda r: "/api/v1/volatility/SU.PA" in r.url and r.status == 200
    ):
        select_peer_ticker(page, "SU.PA")
    wait_for_dashboard_settled(page)

    with page.expect_response(
        lambda r: "/api/v1/volatility/SU.PA" in r.url
        and ("benchmark=%5EGDAXI" in r.url or "benchmark=^GDAXI" in r.url)
        and r.status == 200
    ):
        select_benchmark(page, "DAX")
    wait_for_dashboard_settled(page)

    with page.expect_response(
        lambda r: "/api/v1/volatility/SU.PA" in r.url
        and "benchmark=none" in r.url
        and r.status == 200
    ):
        select_benchmark(page, "Aucun")
    wait_for_dashboard_settled(page)
    body_none = get_body_text(page)
    main_none = get_main_text(page)
    assert_no_broken_dom_tokens(body_none)
    assert re.search(
        r"Aucun\s+indice\s+s[ée]lectionn[ée]|"
        r"(?:B[êe]ta|Vol(?:atilit[ée])?\.?\s*rel)[\s\S]{0,80}(?:—|N/A)",
        main_none,
        re.I,
    )

    with page.expect_response(
        lambda r: "/api/v1/volatility/SU.PA" in r.url
        and ("benchmark=%5ESTOXX50E" in r.url or "benchmark=^STOXX50E" in r.url)
        and r.status == 200
    ):
        select_benchmark(page, "EURO STOXX 50")
    wait_for_dashboard_settled(page)
    expect(page.get_by_text(re.compile(r"EURO\s*STOXX\s*50", re.I)).first).to_be_visible()


def test_t4_w4_dual_source_data_audit_and_discrepancy_investigation(
    page: Page, frontend_url: str, api_client: httpx.Client
) -> None:
    """W4: Tab 2 Dual-Source Data Audit, window 20D->60D, table sort, and switch to ENR.DE."""
    cmp_s92 = api_client.get("/api/v1/compare-sources/S92.DE", params={"window": 20}).json()
    goto_dashboard(page, frontend_url)

    with page.expect_response(
        lambda r: "/api/v1/compare-sources/S92.DE" in r.url and r.status == 200
    ):
        open_tab_audit(page)
    wait_for_dashboard_settled(page)
    expect(page.get_by_text(cmp_s92["meta"]["scope_note"], exact=False).first).to_be_visible()

    with page.expect_response(
        lambda r: "/api/v1/compare-sources/S92.DE" in r.url
        and "window=60" in r.url
        and r.status == 200
    ):
        select_audit_window(page, 60)
    wait_for_dashboard_settled(page)

    table = page.locator("table").first
    expect(table).to_be_visible()
    table_text = table.inner_text()
    assert any(flag in table_text for flag in FRENCH_FLAG_LABELS.values())

    headers = table.locator("thead th")
    if table.locator("tbody tr").count() > 1 and headers.count() >= 4:
        col_btn = headers.nth(3).locator("button")
        (col_btn.first if col_btn.count() > 0 else headers.nth(3)).click()

    with page.expect_response(
        lambda r: "/api/v1/compare-sources/ENR.DE" in r.url and r.status == 200
    ):
        select_quickpick_ticker(page, "ENR.DE")
    wait_for_dashboard_settled(page)

    body = get_body_text(page)
    assert_no_broken_dom_tokens(body)
    assert_ui_french_no_forbidden_english(body)


def test_t4_w5_eodhd_primary_clamping_and_light_mode(
    page: Page, frontend_url: str
) -> None:
    """W5: Light mode toggle, EODHD 3Y/5Y clamping French notice, freshness badge, restore Dark."""
    goto_dashboard(page, frontend_url)
    assert toggle_theme(page) is False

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

    body = get_body_text(page)
    assert_no_broken_dom_tokens(body)
    assert_ui_french_no_forbidden_english(body)
    status_loc = page.locator("main [role='status']:visible")
    status_count = status_loc.count()
    assert status_count > 0, (
        "Aucun bandeau [role='status'] visible dans <main> pour la notice de bridage EODHD"
    )
    status_texts = [status_loc.nth(i).inner_text() for i in range(status_count)]
    assert any(CLAMP_NOTICE_REGEX.search(txt) for txt in status_texts), (
        f"Notice de bridage absente des bandeaux [role='status'] de <main>: {status_texts!r}"
    )

    badge = get_freshness_badge_locator(page)
    expect(badge).to_be_visible()
    badge.hover()

    assert toggle_theme(page) is True


@pytest.mark.allow_http_errors
@pytest.mark.allow_external_503
def test_t4_w6_custom_ticker_exploration_and_invalid_recovery(
    page: Page, frontend_url: str
) -> None:
    """W6: Custom ticker AIR.PA exploration on Tab 1 -> INVALID_999 recovery -> S92.DE."""
    goto_dashboard(page, frontend_url)

    with page.expect_response(lambda r: "/api/v1/volatility/AIR.PA" in r.url) as air_resp:
        submit_custom_ticker(page, "AIR.PA")
    wait_for_dashboard_settled(page)

    if air_resp.value.status == 200:
        body_air = get_body_text(page)
        assert_no_broken_dom_tokens(body_air)
        assert_ui_french_no_forbidden_english(body_air)

    with page.expect_response(lambda r: "/api/v1/volatility/INVALID_999" in r.url):
        submit_custom_ticker(page, "INVALID_999")
    wait_for_dashboard_settled(page)

    expect(
        page.get_by_text(
            re.compile(r"introuvable|inconnu|erreur|invalide|indisponible", re.I)
        ).first
    ).to_be_visible(timeout=10000)

    with page.expect_response(
        lambda r: "/api/v1/volatility/S92.DE" in r.url and r.status == 200
    ):
        select_quickpick_ticker(page, "S92.DE")
    wait_for_dashboard_settled(page)


def test_t4_w7_cold_start_health_and_disclosure_audit(
    page: Page, frontend_url: str, api_client: httpx.Client
) -> None:
    """W7: Healthcheck green, fresh browser cold-start, French sqrt(252) disclosure, zero 5xx."""
    health_resp = api_client.get("/api/v1/health")
    assert health_resp.status_code == 200
    validate_health_response(health_resp.json())

    goto_dashboard(page, frontend_url)
    footer = page.locator("footer")
    footer_text = footer.inner_text() if footer.count() > 0 else get_body_text(page)
    assert re.search(r"volatilit[ée]\s+r[ée]alis[ée]e", footer_text, re.I)
    assert re.search(r"252", footer_text)
    assert re.search(r"implicite", footer_text, re.I)
    assert_no_broken_dom_tokens(get_body_text(page))
    assert_ui_french_no_forbidden_english(get_body_text(page))
