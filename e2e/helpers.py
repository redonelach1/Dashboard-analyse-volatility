"""Opaque-box schema, quantitative invariant, French localization, and Playwright UI helpers."""

from __future__ import annotations

import math
import re
import statistics
from datetime import datetime
from typing import Any, Literal

from playwright.sync_api import Locator, Page, expect

REGISTRY_EQUITIES: list[str] = ["S92.DE", "ENR.DE", "SU.PA", "SAP.DE", "TTE.PA"]
REGISTRY_DEFAULTS: list[str] = ["S92.DE", "ENR.DE"]
REGISTRY_PEERS: list[str] = ["SU.PA", "SAP.DE", "TTE.PA"]
REGISTRY_BENCHMARKS: list[str] = ["^STOXX50E", "^GDAXI"]
REGISTRY_ALL: list[str] = REGISTRY_EQUITIES + REGISTRY_BENCHMARKS

EODHD_MAPPING: dict[str, str] = {
    "S92.DE": "S92.XETRA",
    "ENR.DE": "ENR.XETRA",
    "SU.PA": "SU.PA",
    "SAP.DE": "SAP.XETRA",
    "TTE.PA": "TTE.PA",
    "^STOXX50E": "STOXX50E.INDX",
    "^GDAXI": "GDAXI.INDX",
}

VALID_PERIODS = {"6m", "1y", "3y", "5y"}
VALID_WINDOWS = {20, 60, 252}
VALID_SOURCES = {"yahoo", "eodhd"}
VALID_BENCHMARKS = {"^STOXX50E", "^GDAXI", "none"}
VALID_DATA_STATUSES = {"live", "cache", "snapshot"}
VALID_REGIMES = {"Calm", "Normal", "Elevated", "Stress"}
VALID_TERM_TRENDS = {"Expanding", "Compressing", "Stable"}
VALID_FLAGS = {"Adjustment/Dividend Delta", "Rounding/Feed Spread"}

FRENCH_REGIME_LABELS: dict[str, str] = {
    "Calm": "Calme",
    "Normal": "Normal",
    "Elevated": "Élevé",
    "Stress": "Stress",
}

FRENCH_TERM_LABELS: dict[str, str] = {
    "Expanding": "En expansion",
    "Compressing": "En compression",
    "Stable": "Stable",
}

FRENCH_STATUS_LABELS: dict[str, str] = {
    "live": "Temps réel",
    "cache": "Cache",
    "snapshot": "Snapshot",
}

FRENCH_FLAG_LABELS: dict[str, str] = {
    "Adjustment/Dividend Delta": "Écart d'ajustement / dividende",
    "Rounding/Feed Spread": "Écart d'arrondi / flux",
}

NAN_INF_REGEX = re.compile(r"(?:^|[^a-zA-Z0-9_])(NaN|-?Infinity)(?:$|[^a-zA-Z0-9_])")
DATE_YYYY_MM_DD_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}$")

FORBIDDEN_ENGLISH_PROSE = (
    "Elevated regime",
    "Calm regime",
    "Normal regime",
    "Stress regime",
    "stands at",
    "placing it in an",
    "Overlap reflects EODHD Free Starter",
    "Dual-Source Data Audit",
    "Adjustment/Dividend Delta",
    "Rounding/Feed Spread",
    "Current Realized Vol",
    "Underwater Drawdown",
    "Automated Risk Brief",
)

FORBIDDEN_ENGLISH_WORDS_REGEX = re.compile(
    r"\b(?:is|are|was|were|the|from|unavailable|not\s+found|invalid|failed|"
    r"error\s+occurred|switching|showing|compared\s+to|annualized|volatility)\b",
    re.IGNORECASE,
)

# Require unambiguously French accented characters or French-only words/stopwords
# (excludes English-ambiguous words such as source, snapshot, cache, regime, EST).
FRENCH_MARKERS_REGEX = re.compile(
    r"(?:[éèêëàâùûîïôçœ]|"
    r"\b(?:volatilit[ée]|donn[ée]es|p[ée]riode|fen[êe]tre|indice|"
    r"comparaison|indisponible|disponible|introuvable|inconnu|invalide|erreur|"
    r"symbole|titre|registre|hors|historique|jours?|s[ée]ances|[ée]cart|limite|"
    r"tendance|moyenne|m[ée]diane|r[ée]alis[ée]e|annualis[ée]e|avec|pour|"
    r"sur|dans|les|des|une|pas|aucun|aucune|brid[ée]e?|plafonn[ée]e?|ramen[ée]e?)\b)",
    re.IGNORECASE,
)

CLAMP_NOTICE_REGEX = re.compile(
    r"limit[ée]|brid[ée]|restreint|plafonn[ée]|ramen[ée]",
    re.IGNORECASE,
)


def assert_no_nan_inf_text(raw_text: str, context: str = "HTTP response") -> None:
    """Assert that raw HTTP JSON text contains zero NaN / Infinity / -Infinity tokens."""
    match = NAN_INF_REGEX.search(raw_text)
    assert match is None, f"Token non-JSON interdit ({match.group(1)}) trouvé dans {context}"


def assert_no_nan_inf_values(obj: Any, path: str = "root") -> None:
    """Recursively verify parsed JSON contains no Python float NaN or Inf values."""
    if isinstance(obj, float):
        assert not math.isnan(obj) and not math.isinf(obj), f"Float invalide à {path}: {obj}"
    elif isinstance(obj, dict):
        for key, val in obj.items():
            assert_no_nan_inf_values(val, f"{path}.{key}")
    elif isinstance(obj, list):
        for idx, val in enumerate(obj):
            assert_no_nan_inf_values(val, f"{path}[{idx}]")


def assert_french_prose(text: str, field_name: str = "text") -> None:
    """Verify text is non-empty French prose without untranslated English draft phrases."""
    assert isinstance(text, str) and text.strip(), f"{field_name} doit être une chaîne non vide"
    for forbidden in FORBIDDEN_ENGLISH_PROSE:
        assert forbidden.lower() not in text.lower(), (
            f"{field_name} contient un marqueur anglais non traduit '{forbidden}': {text!r}"
        )
    eng_match = FORBIDDEN_ENGLISH_WORDS_REGEX.search(text)
    assert eng_match is None, (
        f"{field_name} contient un mot anglais non traduit '{eng_match.group(0)}': {text!r}"
    )
    assert FRENCH_MARKERS_REGEX.search(text), (
        f"{field_name} ne ressemble pas à un texte français valide: {text!r}"
    )


def assert_summary_text_french_two_sentences(summary: str) -> None:
    """Verify summary_text is a 2-sentence deterministic French PM commentary."""
    assert_french_prose(summary, "summary_text")
    # Split on sentence-ending punctuation not embedded inside decimal numbers (e.g., 41.2)
    sentences = [
        s.strip()
        for s in re.split(r"(?<!\d)[.!?]+(?:\s+|$)", summary.strip())
        if s.strip()
    ]
    assert len(sentences) >= 2, (
        f"summary_text doit contenir 2 phrases françaises, trouvé {len(sentences)}: {summary!r}"
    )


def assert_is_iso_datetime(value: str, field_name: str = "timestamp") -> None:
    """Verify string parses cleanly as ISO-8601 datetime (supports trailing Z)."""
    assert isinstance(value, str) and value.strip(), f"{field_name} vide"
    normalized = value.replace("Z", "+00:00")
    datetime.fromisoformat(normalized)


def _is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _is_opt_number(val: Any) -> bool:
    return val is None or _is_number(val)


def validate_health_response(data: dict[str, Any]) -> None:
    """Validate GET /api/v1/health response against PROJECT.md §3.1."""
    required = {
        "status",
        "service",
        "eodhd_configured",
        "cached_tickers",
        "snapshot_tickers",
        "latest_snapshot_at",
    }
    missing = required - set(data.keys())
    assert not missing, f"/health clés manquantes: {missing}"
    assert data["status"] == "ok"
    assert isinstance(data["service"], str) and data["service"].strip()
    assert isinstance(data["eodhd_configured"], bool)
    assert isinstance(data["cached_tickers"], list)
    assert all(isinstance(t, str) for t in data["cached_tickers"])
    assert isinstance(data["snapshot_tickers"], dict)
    assert set(data["snapshot_tickers"].keys()).issubset({"yahoo", "eodhd"})
    for prov, symbols in data["snapshot_tickers"].items():
        assert isinstance(symbols, list), f"snapshot_tickers[{prov}] doit être une liste"
        assert all(isinstance(s, str) for s in symbols)
    if data["latest_snapshot_at"] is not None:
        assert_is_iso_datetime(data["latest_snapshot_at"], "latest_snapshot_at")


def validate_tickers_response(data: dict[str, Any]) -> None:
    """Validate GET /api/v1/tickers response against PROJECT.md §3.2."""
    assert set(data.keys()) >= {"equities", "benchmarks"}
    equities = data["equities"]
    benchmarks = data["benchmarks"]
    assert isinstance(equities, list) and len(equities) == 5
    assert isinstance(benchmarks, list) and len(benchmarks) == 2

    required_keys = {
        "symbol",
        "eodhd_symbol",
        "name",
        "sector",
        "currency",
        "kind",
        "is_default",
    }
    for item in equities + benchmarks:
        missing = required_keys - set(item.keys())
        assert not missing, f"TickerInfo clés manquantes: {missing} sur {item}"
        assert isinstance(item["symbol"], str) and item["symbol"]
        assert item["eodhd_symbol"] is None or isinstance(item["eodhd_symbol"], str)
        assert isinstance(item["name"], str) and item["name"]
        assert isinstance(item["sector"], str) and item["sector"]
        assert isinstance(item["currency"], str) and item["currency"]
        assert item["kind"] in {"equity", "benchmark"}
        assert isinstance(item["is_default"], bool)

    eq_map = {e["symbol"]: e for e in equities}
    assert set(eq_map.keys()) == set(REGISTRY_EQUITIES)
    for sym in REGISTRY_DEFAULTS:
        assert eq_map[sym]["is_default"] is True
        assert eq_map[sym]["kind"] == "equity"
    for sym in REGISTRY_PEERS:
        assert eq_map[sym]["is_default"] is False
        assert eq_map[sym]["kind"] == "equity"

    bm_map = {b["symbol"]: b for b in benchmarks}
    assert set(bm_map.keys()) == set(REGISTRY_BENCHMARKS)
    for sym in REGISTRY_BENCHMARKS:
        assert bm_map[sym]["kind"] == "benchmark"
        assert bm_map[sym]["eodhd_symbol"] == EODHD_MAPPING[sym]


def validate_volatility_response(
    data: dict[str, Any],
    *,
    expected_symbol: str | None = None,
    expected_period: str | None = None,
    expected_window: int | None = None,
    expected_source: str | None = None,
    expected_benchmark: str | None = None,
) -> None:
    """Validate GET /api/v1/volatility/{symbol} response against PROJECT.md §3.3."""
    assert_no_nan_inf_values(data)
    assert set(data.keys()) >= {"meta", "kpis", "summary_text", "series", "distribution"}

    meta = data["meta"]
    meta_keys = {
        "symbol",
        "name",
        "sector",
        "currency",
        "source",
        "data_status",
        "as_of_date",
        "period",
        "effective_period",
        "window",
        "benchmark",
        "trading_days",
        "notice",
    }
    missing_meta = meta_keys - set(meta.keys())
    assert not missing_meta, f"meta clés manquantes: {missing_meta}"

    assert isinstance(meta["symbol"], str) and meta["symbol"]
    assert isinstance(meta["name"], str) and meta["name"]
    assert isinstance(meta["sector"], str)
    assert isinstance(meta["currency"], str) and meta["currency"]
    assert meta["source"] in VALID_SOURCES
    assert meta["data_status"] in VALID_DATA_STATUSES
    assert DATE_YYYY_MM_DD_REGEX.match(meta["as_of_date"])
    assert meta["period"] in VALID_PERIODS
    assert meta["effective_period"] in VALID_PERIODS
    assert meta["window"] in VALID_WINDOWS
    assert meta["benchmark"] in VALID_BENCHMARKS
    assert isinstance(meta["trading_days"], int) and meta["trading_days"] > 0

    if meta["notice"] is not None:
        assert_french_prose(meta["notice"], "meta.notice")

    if expected_symbol is not None:
        assert meta["symbol"].upper() == expected_symbol.upper()
    if expected_period is not None:
        assert meta["period"] == expected_period
    if expected_window is not None:
        assert meta["window"] == expected_window
    if expected_source is not None:
        assert meta["source"] == expected_source
    if expected_benchmark is not None:
        assert meta["benchmark"] == expected_benchmark

    if meta["source"] == "eodhd" and meta["period"] in {"3y", "5y"}:
        assert meta["effective_period"] == "1y"
        assert meta["notice"] is not None
        assert CLAMP_NOTICE_REGEX.search(meta["notice"]), (
            f"meta.notice doit mentionner le bridage à 1 an pour EODHD {meta['period']}: "
            f"{meta['notice']!r}"
        )
    elif meta["source"] == "yahoo":
        assert meta["effective_period"] == meta["period"]

    kpis = data["kpis"]
    kpi_keys = {
        "current_vol",
        "current_parkinson_vol",
        "vol_20d",
        "vol_60d",
        "vol_252d",
        "percentile",
        "z_score",
        "regime",
        "term_ratio",
        "term_trend",
        "vol_1m_change",
        "max_drawdown",
        "relative_vol",
        "beta_60d",
    }
    missing_kpis = kpi_keys - set(kpis.keys())
    assert not missing_kpis, f"kpis clés manquantes: {missing_kpis}"
    for key in (
        "current_vol",
        "current_parkinson_vol",
        "vol_20d",
        "vol_60d",
        "vol_252d",
        "z_score",
        "term_ratio",
        "vol_1m_change",
        "max_drawdown",
        "relative_vol",
        "beta_60d",
    ):
        assert _is_opt_number(kpis[key]), f"kpis.{key} type invalide: {kpis[key]!r}"
    assert _is_number(kpis["percentile"]) and 0.0 <= kpis["percentile"] <= 100.0
    assert kpis["regime"] in VALID_REGIMES
    assert kpis["term_trend"] is None or kpis["term_trend"] in VALID_TERM_TRENDS
    if kpis["max_drawdown"] is not None:
        assert -1.0 <= kpis["max_drawdown"] <= 0.0
    if kpis["current_parkinson_vol"] is not None:
        assert kpis["current_parkinson_vol"] >= 0.0

    assert_summary_text_french_two_sentences(data["summary_text"])

    series = data["series"]
    assert isinstance(series, list) and len(series) == meta["trading_days"]
    point_keys = {
        "date",
        "close",
        "log_return",
        "vol_primary",
        "vol_20d",
        "vol_60d",
        "vol_252d",
        "parkinson_vol",
        "drawdown",
        "bench_vol",
        "relative_vol",
        "beta_60d",
        "is_stress",
    }
    prev_date = ""
    for idx, pt in enumerate(series):
        missing_pt = point_keys - set(pt.keys())
        assert not missing_pt, f"series[{idx}] clés manquantes: {missing_pt}"
        assert DATE_YYYY_MM_DD_REGEX.match(pt["date"])
        assert pt["date"] > prev_date, f"Dates non strictement croissantes à {idx}: {pt['date']}"
        prev_date = pt["date"]
        assert _is_number(pt["close"]) and pt["close"] > 0.0
        assert _is_number(pt["drawdown"]) and -1.0 <= pt["drawdown"] <= 0.0
        assert isinstance(pt["is_stress"], bool)
        for num_k in (
            "log_return",
            "vol_primary",
            "vol_20d",
            "vol_60d",
            "vol_252d",
            "parkinson_vol",
            "bench_vol",
            "relative_vol",
            "beta_60d",
        ):
            assert _is_opt_number(pt[num_k]), f"series[{idx}].{num_k} invalide: {pt[num_k]!r}"
        if pt["parkinson_vol"] is not None:
            assert pt["parkinson_vol"] >= 0.0

    dist = data["distribution"]
    dist_keys = {"p25", "p50", "p75", "p90", "current_value", "bins"}
    missing_dist = dist_keys - set(dist.keys())
    assert not missing_dist, f"distribution clés manquantes: {missing_dist}"
    for k in ("p25", "p50", "p75", "p90", "current_value"):
        assert _is_opt_number(dist[k])
    assert isinstance(dist["bins"], list)
    for b in dist["bins"]:
        assert set(b.keys()) >= {"bin_start", "bin_end", "count", "regime"}
        assert _is_number(b["bin_start"]) and _is_number(b["bin_end"])
        assert isinstance(b["count"], int) and b["count"] >= 0
        assert b["regime"] in VALID_REGIMES


def assert_volatility_math_invariants(data: dict[str, Any]) -> None:
    """Verify quantitative invariants on VolatilityResponse without backend imports."""
    meta = data["meta"]
    kpis = data["kpis"]
    series = data["series"]
    dist = data["distribution"]
    window = meta["window"]
    win_key = f"vol_{window}d"

    # 1. Primary window mapping & last non-null current_vol
    non_null_primary = [pt["vol_primary"] for pt in series if pt["vol_primary"] is not None]
    if meta["source"] == "yahoo" or window in {20, 60} or len(series) > window:
        assert len(non_null_primary) > 0, (
            f"vol_primary entièrement null pour {meta['symbol']} "
            f"({meta['source']} {meta['effective_period']} {window}D)"
        )
        assert kpis["current_vol"] is not None, (
            "kpis.current_vol ne doit pas être null lorsque vol_primary est disponible"
        )
    for pt in series:
        if pt["vol_primary"] is not None and pt[win_key] is not None:
            assert math.isclose(pt["vol_primary"], pt[win_key], rel_tol=1e-9, abs_tol=1e-9)
    if non_null_primary:
        assert kpis["current_vol"] is not None
        assert math.isclose(kpis["current_vol"], non_null_primary[-1], abs_tol=1e-6)
        if kpis[win_key] is not None:
            assert math.isclose(kpis["current_vol"], kpis[win_key], abs_tol=1e-6)

    # 2. Log returns ln(P_t / P_{t-1})
    for t in range(1, len(series)):
        if series[t]["log_return"] is not None:
            expected_lr = math.log(series[t]["close"] / series[t - 1]["close"])
            assert math.isclose(series[t]["log_return"], expected_lr, abs_tol=1e-5), (
                f"log_return mismatch à idx={t}: {series[t]['log_return']} vs {expected_lr}"
            )

    # 3. Sample standard deviation ddof=1 * sqrt(252)
    checked_vol_points = 0
    for t in range(window, len(series)):
        window_slice = [series[i]["log_return"] for i in range(t - window + 1, t + 1)]
        if all(r is not None for r in window_slice) and series[t]["vol_primary"] is not None:
            expected_vol = statistics.stdev(window_slice) * math.sqrt(252.0)
            assert math.isclose(series[t]["vol_primary"], expected_vol, abs_tol=1e-4), (
                f"Vol ddof=1*sqrt(252) mismatch à t={t}: "
                f"{series[t]['vol_primary']} vs {expected_vol}"
            )
            checked_vol_points += 1
            if checked_vol_points >= 15:
                break

    # 3b. Also verify auxiliary vol_20d / vol_60d ddof=1 * sqrt(252) (covers 6m + 252D)
    for check_win, key in ((20, "vol_20d"), (60, "vol_60d")):
        checked_aux = 0
        for t in range(check_win, len(series)):
            w_slice = [series[i]["log_return"] for i in range(t - check_win + 1, t + 1)]
            if all(r is not None for r in w_slice) and series[t][key] is not None:
                expected_v = statistics.stdev(w_slice) * math.sqrt(252.0)
                assert math.isclose(series[t][key], expected_v, abs_tol=1e-4), (
                    f"{key} ddof=1*sqrt(252) mismatch à t={t}: {series[t][key]} vs {expected_v}"
                )
                checked_aux += 1
                if checked_aux >= 10:
                    break

    # 4. Regime classification thresholds
    pct = kpis["percentile"]
    if pct < 25.0:
        assert kpis["regime"] == "Calm"
    elif pct < 75.0:
        assert kpis["regime"] == "Normal"
    elif pct < 90.0:
        assert kpis["regime"] == "Elevated"
    else:
        assert kpis["regime"] == "Stress"

    # 5. Term-structure ratio & trend
    if kpis["vol_20d"] is not None and kpis["vol_60d"] is not None and kpis["vol_60d"] > 0:
        expected_ratio = kpis["vol_20d"] / kpis["vol_60d"]
        assert kpis["term_ratio"] is not None
        assert math.isclose(kpis["term_ratio"], expected_ratio, abs_tol=1e-4)
        if kpis["term_ratio"] > 1.15:
            assert kpis["term_trend"] == "Expanding"
        elif kpis["term_ratio"] < 0.85:
            assert kpis["term_trend"] == "Compressing"
        else:
            assert kpis["term_trend"] == "Stable"

    # 6. Drawdown & max_drawdown
    running_max = 0.0
    drawdowns: list[float] = []
    for pt in series:
        running_max = max(running_max, pt["close"])
        expected_dd = pt["close"] / running_max - 1.0
        assert math.isclose(pt["drawdown"], expected_dd, abs_tol=1e-6)
        assert pt["drawdown"] <= 1e-12
        drawdowns.append(pt["drawdown"])
    if kpis["max_drawdown"] is not None and drawdowns:
        assert math.isclose(kpis["max_drawdown"], min(drawdowns), abs_tol=1e-6)

    # 7. Distribution invariants & stress bands
    p90 = dist["p90"]
    if all(dist[k] is not None for k in ("p25", "p50", "p75", "p90")):
        assert dist["p25"] <= dist["p50"] <= dist["p75"] <= dist["p90"]
    if dist["bins"]:
        assert len(dist["bins"]) in {1, 18}
        assert sum(b["count"] for b in dist["bins"]) == len(non_null_primary)
    if dist["current_value"] is not None and kpis["current_vol"] is not None:
        assert math.isclose(dist["current_value"], kpis["current_vol"], abs_tol=1e-6)
    if p90 is not None:
        for pt in series:
            if pt["vol_primary"] is not None and abs(pt["vol_primary"] - p90) > 1e-9:
                assert pt["is_stress"] is (pt["vol_primary"] >= p90)

    # 8. Benchmark inner-join invariants
    if meta["benchmark"] == "none":
        assert kpis["relative_vol"] is None
        assert kpis["beta_60d"] is None
        for pt in series:
            assert pt["bench_vol"] is None
            assert pt["relative_vol"] is None
            assert pt["beta_60d"] is None
    else:
        for pt in series:
            if (
                pt["vol_primary"] is not None
                and pt["bench_vol"] is not None
                and pt["bench_vol"] > 0
                and pt["relative_vol"] is not None
            ):
                assert math.isclose(
                    pt["relative_vol"], pt["vol_primary"] / pt["bench_vol"], abs_tol=1e-4
                )


def validate_source_comparison_response(
    data: dict[str, Any],
    *,
    expected_symbol: str | None = None,
    expected_window: int | None = None,
) -> None:
    """Validate GET /api/v1/compare-sources/{symbol} response against PROJECT.md §3.4."""
    assert_no_nan_inf_values(data)
    required = {
        "comparison_available",
        "reason",
        "meta",
        "audit",
        "series",
        "top_discrepancies",
    }
    missing = required - set(data.keys())
    assert not missing, f"compare-sources clés manquantes: {missing}"
    assert isinstance(data["comparison_available"], bool)
    assert isinstance(data["series"], list)
    assert isinstance(data["top_discrepancies"], list)

    if not data["comparison_available"]:
        assert data["reason"] is not None
        assert_french_prose(data["reason"], "compare-sources.reason")
        return

    assert data["reason"] is None
    meta = data["meta"]
    audit = data["audit"]
    assert isinstance(meta, dict) and isinstance(audit, dict)

    meta_keys = {
        "symbol",
        "yahoo_symbol",
        "eodhd_symbol",
        "window",
        "overlap_start",
        "overlap_end",
        "scope_note",
    }
    assert not (meta_keys - set(meta.keys()))
    assert meta["window"] in {20, 60}
    if expected_symbol is not None:
        assert meta["symbol"].upper() == expected_symbol.upper()
    if expected_window is not None:
        assert meta["window"] == expected_window
    assert DATE_YYYY_MM_DD_REGEX.match(meta["overlap_start"])
    assert DATE_YYYY_MM_DD_REGEX.match(meta["overlap_end"])
    assert meta["overlap_start"] <= meta["overlap_end"]
    assert_french_prose(meta["scope_note"], "meta.scope_note")

    audit_keys = {
        "shared_days",
        "yahoo_only_dates",
        "eodhd_only_dates",
        "mean_abs_close_diff_bps",
        "max_abs_close_diff_bps",
        "return_correlation",
        "current_vol_diff_pp",
        "vol_rmse_pp",
    }
    assert not (audit_keys - set(audit.keys()))
    assert isinstance(audit["shared_days"], int) and audit["shared_days"] == len(data["series"])
    assert isinstance(audit["yahoo_only_dates"], list)
    assert isinstance(audit["eodhd_only_dates"], list)
    assert _is_number(audit["mean_abs_close_diff_bps"]) and audit["mean_abs_close_diff_bps"] >= 0
    assert _is_number(audit["max_abs_close_diff_bps"])
    assert audit["max_abs_close_diff_bps"] + 1e-6 >= audit["mean_abs_close_diff_bps"]
    assert _is_number(audit["return_correlation"])
    assert -1.0001 <= audit["return_correlation"] <= 1.0001
    assert _is_opt_number(audit["current_vol_diff_pp"])
    assert _is_opt_number(audit["vol_rmse_pp"])
    if audit["vol_rmse_pp"] is not None:
        assert audit["vol_rmse_pp"] >= 0.0

    for pt in data["series"]:
        assert set(pt.keys()) >= {
            "date",
            "yahoo_close",
            "eodhd_close",
            "close_diff_bps",
            "yahoo_vol",
            "eodhd_vol",
            "vol_diff_pp",
        }
        assert DATE_YYYY_MM_DD_REGEX.match(pt["date"])
        assert pt["yahoo_close"] > 0 and pt["eodhd_close"] > 0

    if data["series"]:
        assert len(data["top_discrepancies"]) >= 1, (
            "top_discrepancies ne doit pas être vide lorsque series contient des jours communs"
        )
    assert len(data["top_discrepancies"]) <= 10
    for row in data["top_discrepancies"]:
        assert set(row.keys()) >= {
            "date",
            "yahoo_close",
            "eodhd_close",
            "close_diff_bps",
            "flag",
        }
        assert row["flag"] in VALID_FLAGS


def assert_reconciliation_math_invariants(data: dict[str, Any]) -> None:
    """Verify quantitative invariants on SourceComparisonResponse."""
    if not data["comparison_available"]:
        return

    meta = data["meta"]
    audit = data["audit"]
    series = data["series"]
    discrepancies = data["top_discrepancies"]

    series_dates = {pt["date"] for pt in series}
    yahoo_only = set(audit["yahoo_only_dates"])
    eodhd_only = set(audit["eodhd_only_dates"])
    assert yahoo_only.isdisjoint(series_dates)
    assert eodhd_only.isdisjoint(series_dates)
    assert yahoo_only.isdisjoint(eodhd_only)
    for d in yahoo_only | eodhd_only:
        assert meta["overlap_start"] <= d <= meta["overlap_end"]

    abs_bps_list: list[float] = []
    for pt in series:
        expected_bps = ((pt["yahoo_close"] - pt["eodhd_close"]) / pt["eodhd_close"]) * 10000.0
        assert math.isclose(pt["close_diff_bps"], expected_bps, abs_tol=1e-2)
        abs_bps_list.append(abs(pt["close_diff_bps"]))
        if (
            pt["yahoo_vol"] is not None
            and pt["eodhd_vol"] is not None
            and pt["vol_diff_pp"] is not None
        ):
            expected_pp = (pt["yahoo_vol"] - pt["eodhd_vol"]) * 100.0
            assert math.isclose(pt["vol_diff_pp"], expected_pp, abs_tol=1e-2)

    if abs_bps_list:
        assert math.isclose(
            audit["mean_abs_close_diff_bps"],
            sum(abs_bps_list) / len(abs_bps_list),
            abs_tol=1e-2,
        )
        assert math.isclose(audit["max_abs_close_diff_bps"], max(abs_bps_list), abs_tol=1e-2)

    prev_abs = float("inf")
    for row in discrepancies:
        curr_abs = abs(row["close_diff_bps"])
        assert curr_abs <= prev_abs + 1e-6, (
            "top_discrepancies doit être trié par |close_diff_bps| desc"
        )
        prev_abs = curr_abs
        expected_flag = (
            "Adjustment/Dividend Delta" if curr_abs > 50.0 else "Rounding/Feed Spread"
        )
        assert row["flag"] == expected_flag


def assert_no_broken_dom_tokens(text: str) -> None:
    """Assert visible UI text never leaks NaN, Infinity, undefined, or raw null tokens."""
    for token in ("NaN", "Infinity", "undefined"):
        assert not re.search(rf"\b{token}\b", text), f"Jeton DOM invalide '{token}' détecté"


def assert_ui_french_no_forbidden_english(text: str) -> None:
    """Assert rendered UI text adheres to the French localization boundary."""
    for forbidden in FORBIDDEN_ENGLISH_PROSE:
        assert forbidden.lower() not in text.lower(), (
            f"Texte UI anglais interdit détecté: '{forbidden}'"
        )
    assert not re.search(r"\bToday\b", text), "Le marqueur 'Aujourd'hui' ne doit pas être 'Today'"


# ---------------------------------------------------------------------------
# Resilient Opaque-Box Playwright UI Helpers
# ---------------------------------------------------------------------------


def wait_for_dashboard_settled(page: Page) -> None:
    """Wait until Volatility Desk shell is rendered and pending network loads settle."""
    expect(page.get_by_text("Volatility Desk").first).to_be_visible(timeout=15000)
    page.wait_for_load_state("networkidle", timeout=15000)
    page.wait_for_timeout(100)


def goto_dashboard(page: Page, frontend_url: str) -> None:
    """Navigate to dashboard root and wait until initial volatility data has rendered."""
    with page.expect_response(
        lambda r: "/api/v1/volatility/" in r.url and r.status == 200,
        timeout=15000,
    ):
        page.goto(frontend_url, wait_until="domcontentloaded")
    wait_for_dashboard_settled(page)


def get_body_text(page: Page) -> str:
    return page.locator("body").inner_text()


def get_main_text(page: Page) -> str:
    """Return inner text scoped to <main> (excluding <header>/<nav> dropdown labels)."""
    main = page.locator("main")
    if main.count() > 0:
        return main.first.inner_text()
    return page.evaluate(
        """() => {
            const clone = document.body.cloneNode(true);
            clone.querySelectorAll('header, nav').forEach(el => el.remove());
            return clone.innerText || '';
        }"""
    )


def get_active_tabpanel_text(page: Page) -> str:
    """Return inner text of the active visible [role='tabpanel'], or fall back to <main>."""
    panel = page.locator("[role='tabpanel']:visible")
    if panel.count() > 0:
        return panel.first.inner_text()
    return get_main_text(page)


def get_large_chart_svg(page: Page) -> Locator:
    """Return the first chart SVG (>100x50), preferring Recharts .recharts-surface."""
    recharts_svgs = page.locator("svg.recharts-surface:visible")
    for idx in range(recharts_svgs.count()):
        cand = recharts_svgs.nth(idx)
        box = cand.bounding_box()
        if box is not None and box["width"] > 100 and box["height"] > 50:
            return cand
    all_svgs = page.locator("svg:visible")
    for idx in range(all_svgs.count()):
        cand = all_svgs.nth(idx)
        box = cand.bounding_box()
        if box is not None and box["width"] > 100 and box["height"] > 50:
            return cand
    raise AssertionError("Aucun graphique SVG (>100x50) visible trouvé")


def get_html_is_dark(page: Page) -> bool:
    return bool(page.evaluate("() => document.documentElement.classList.contains('dark')"))


def toggle_theme(page: Page) -> bool:
    """Click theme toggle button and return new dark-mode boolean state."""
    before = get_html_is_dark(page)
    candidates = page.locator("header button, nav button").filter(
        has_text=re.compile(r"clair|sombre|th[èe]me|mode|light|dark", re.I)
    )
    if candidates.count() > 0:
        candidates.first.click()
    else:
        aria_btn = page.locator(
            "button[aria-label*='thème' i], button[aria-label*='theme' i], "
            "button[aria-label*='mode' i], button[aria-label*='clair' i], "
            "button[aria-label*='sombre' i], button[title*='thème' i], "
            "button[title*='theme' i], button[title*='mode' i]"
        )
        assert aria_btn.count() > 0, "Bouton de bascule thème clair/sombre introuvable"
        aria_btn.first.click()
    page.wait_for_function(
        f"() => document.documentElement.classList.contains('dark') !== {str(before).lower()}",
        timeout=5000,
    )
    return not before


def _click_button_or_option(page: Page, pattern: re.Pattern[str]) -> None:
    for role in ("button", "tab", "radio"):
        loc = page.get_by_role(role, name=pattern)
        if loc.count() > 0:
            loc.first.click()
            return
    raise AssertionError(f"Contrôle UI introuvable pour le motif: {pattern.pattern}")


def select_quickpick_ticker(page: Page, symbol: str) -> None:
    pattern = re.compile(re.escape(symbol), re.I)
    btn = page.get_by_role("button", name=pattern)
    assert btn.count() > 0, f"Bouton d'accès rapide '{symbol}' introuvable"
    btn.first.click()


def select_peer_ticker(page: Page, symbol: str) -> None:
    """Select a peer ticker (e.g., SU.PA, SAP.DE, TTE.PA) via Select/Combobox or button."""
    pattern = re.compile(re.escape(symbol), re.I)
    native_select = page.locator("select").filter(has_text=pattern)
    if native_select.count() > 0:
        options = native_select.first.locator("option")
        for idx in range(options.count()):
            opt = options.nth(idx)
            opt_text = opt.inner_text()
            opt_val = opt.get_attribute("value") or ""
            if pattern.search(opt_text) or pattern.search(opt_val):
                native_select.first.select_option(value=opt_val if opt_val else opt_text)
                return

    comboboxes = page.locator("[role='combobox']")
    prioritized: list[int] = []
    fallback: list[int] = []
    for idx in range(comboboxes.count()):
        cb = comboboxes.nth(idx)
        aria = (cb.get_attribute("aria-label") or "").lower()
        txt = cb.inner_text()
        if (
            any(k in aria for k in ("valeur", "peer", "action", "ticker", "instrument"))
            or re.search(r"S92\.DE|ENR\.DE|SU\.PA|SAP\.DE|TTE\.PA", txt, re.I)
        ):
            prioritized.append(idx)
        else:
            fallback.append(idx)

    for idx in prioritized + fallback:
        cb = comboboxes.nth(idx)
        cb.click()
        opt = page.get_by_role("option", name=pattern)
        if opt.count() > 0:
            opt.first.click()
            return
        page.keyboard.press("Escape")

    btn = page.get_by_role("button", name=pattern)
    assert btn.count() > 0, f"Sélecteur de pair introuvable pour '{symbol}'"
    btn.first.click()


def get_custom_ticker_input(page: Page) -> Locator:
    loc = page.locator(
        "input[placeholder*='ticker' i], input[placeholder*='symbole' i], "
        "input[placeholder*='yahoo' i], input[placeholder*='ex' i], "
        "header input, form input, input[type='text'], input[type='search']"
    )
    assert loc.count() > 0, "Champ de saisie de ticker personnalisé introuvable"
    return loc.first


def submit_custom_ticker(page: Page, symbol: str) -> None:
    inp = get_custom_ticker_input(page)
    inp.fill(symbol)
    form = inp.locator("xpath=ancestor::form[1]")
    if form.count() > 0:
        submit_btn = form.locator("button[type='submit'], button").last
        if submit_btn.count() > 0 and submit_btn.is_visible():
            submit_btn.click()
            return
    inp.press("Enter")


PERIOD_BUTTON_PATTERNS: dict[str, re.Pattern[str]] = {
    "6m": re.compile(r"^6\s*M$", re.I),
    "1y": re.compile(r"^1\s*[YA]$", re.I),
    "3y": re.compile(r"^3\s*[YA]$", re.I),
    "5y": re.compile(r"^5\s*[YA]$", re.I),
}


def select_period(page: Page, period: Literal["6M", "1Y", "3Y", "5Y"]) -> None:
    key = period.lower()
    pat = PERIOD_BUTTON_PATTERNS.get(key, re.compile(rf"^{re.escape(period)}$", re.I))
    _click_button_or_option(page, pat)


def select_window(page: Page, window: Literal[20, 60, 252]) -> None:
    _click_button_or_option(page, re.compile(rf"^{window}\s*[DJ]?$", re.I))


def select_audit_window(page: Page, window: Literal[20, 60]) -> None:
    """Select rolling window (20J/60J) scoped to Tab 2's audit panel rather than ControlBar."""
    pat = re.compile(rf"^{window}\s*[DJ]?$", re.I)
    panel = page.locator("[role='tabpanel']:visible")
    if panel.count() > 0:
        for role in ("button", "tab", "radio"):
            loc = panel.first.get_by_role(role, name=pat)
            if loc.count() > 0:
                loc.first.click()
                return

    audit_containers = page.locator("section, div").filter(
        has_text=re.compile(r"Fen[êe]tre\s+d['’]audit", re.I)
    )
    for idx in range(audit_containers.count() - 1, -1, -1):
        scope = audit_containers.nth(idx)
        for role in ("button", "tab", "radio"):
            loc = scope.get_by_role(role, name=pat)
            if loc.count() > 0:
                loc.first.click()
                return

    raise AssertionError(f"Contrôle de fenêtre d'audit Tab 2 ({window}J) introuvable")


def select_benchmark(page: Page, label: Literal["EURO STOXX 50", "DAX", "Aucun"]) -> None:
    if label == "EURO STOXX 50":
        pat = re.compile(r"EURO\s*STOXX\s*50|\^?STOXX50E", re.I)
    elif label == "DAX":
        pat = re.compile(r"^DAX\b|\^?GDAXI", re.I)
    else:
        pat = re.compile(r"^Aucun(?:\s+indice)?$|^none$", re.I)

    native_select = page.locator("select").filter(has_text=pat)
    if native_select.count() > 0:
        options = native_select.first.locator("option")
        for idx in range(options.count()):
            opt = options.nth(idx)
            opt_text = opt.inner_text()
            opt_val = opt.get_attribute("value") or ""
            if pat.search(opt_text) or pat.search(opt_val):
                native_select.first.select_option(value=opt_val if opt_val else opt_text)
                return

    comboboxes = page.locator("[role='combobox']")
    cb_indices = list(range(comboboxes.count()))
    prioritized: list[int] = []
    fallback: list[int] = []
    for idx in cb_indices:
        cb = comboboxes.nth(idx)
        aria = (cb.get_attribute("aria-label") or "").lower()
        txt = cb.inner_text()
        if (
            any(k in aria for k in ("indice", "benchmark", "référence", "reference"))
            or re.search(r"STOXX|DAX|Aucun", txt, re.I)
        ):
            prioritized.append(idx)
        else:
            fallback.append(idx)

    for idx in prioritized + fallback:
        cb = comboboxes.nth(idx)
        cb.click()
        opt = page.get_by_role("option", name=pat)
        if opt.count() > 0:
            opt.first.click()
            return
        page.keyboard.press("Escape")

    _click_button_or_option(page, pat)


def select_source(page: Page, source: Literal["Yahoo Finance", "EODHD"]) -> None:
    if source == "Yahoo Finance":
        pat = re.compile(r"Yahoo(\s*Finance)?", re.I)
    else:
        pat = re.compile(r"^EODHD$", re.I)
    _click_button_or_option(page, pat)


def open_tab_analysis(page: Page) -> None:
    tab = page.get_by_role("tab", name=re.compile(r"analyse|volatilit[ée]", re.I))
    tab.first.wait_for(state="visible", timeout=5000)
    assert tab.count() > 0, "Onglet Tab 1 (Analyse de volatilité) introuvable"
    tab.first.click()
    page.wait_for_load_state("networkidle", timeout=15000)


def open_tab_audit(page: Page) -> None:
    tab = page.get_by_role("tab", name=re.compile(r"audit|double\s*source|sources", re.I))
    tab.first.wait_for(state="visible", timeout=5000)
    assert tab.count() > 0, "Onglet Tab 2 (Audit double source) introuvable"
    tab.first.click()
    page.wait_for_load_state("networkidle", timeout=15000)


def get_parkinson_switch(page: Page) -> Locator:
    sw = page.get_by_role("switch", name=re.compile(r"parkinson", re.I))
    if sw.count() > 0:
        return sw.first
    any_sw = page.get_by_role("switch")
    if any_sw.count() > 0:
        return any_sw.first
    cb = page.get_by_role("checkbox", name=re.compile(r"parkinson", re.I))
    assert cb.count() > 0, "Interrupteur Parkinson introuvable"
    return cb.first


def open_relative_risk_minitab(page: Page, kind: Literal["benchmark", "drawdown"]) -> None:
    if kind == "drawdown":
        pat = re.compile(r"drawdown", re.I)
    else:
        pat = re.compile(r"benchmark|indice|action\s*vs|comparatif", re.I)
    for role in ("tab", "button"):
        loc = page.get_by_role(role, name=pat)
        if loc.count() > 0:
            loc.first.click()
            return
    raise AssertionError(f"Mini-onglet Risque Relatif introuvable pour: {kind}")


def get_freshness_badge_locator(page: Page) -> Locator:
    loc = page.get_by_text(re.compile(r"^(Temps réel|Cache|Snapshot)$"))
    assert loc.count() > 0, "Badge de fraîcheur (Temps réel/Cache/Snapshot) introuvable"
    return loc.first
