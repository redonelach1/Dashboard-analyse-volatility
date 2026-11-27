"""Offline FastAPI TestClient integration tests for Milestone M2."""

from __future__ import annotations

import json
import math
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.routes import get_repository
from app.config import BACKEND_DIR, Settings, get_settings
from app.main import create_app
from app.providers.repository import MarketDataRepository
from tests.conftest import FailingStubProvider


def _assert_strict_json_no_nan(raw_text: str) -> dict:
    def _reject_constant(token: str) -> None:
        raise AssertionError(f"Non-standard JSON token detected: {token}")

    parsed = json.loads(raw_text, parse_constant=_reject_constant)
    assert isinstance(parsed, dict)
    return parsed


def _build_offline_client(
    tmp_path: Path,
    *,
    cors_origins: str = "http://localhost:3000",
) -> TestClient:
    settings = Settings(
        eodhd_api_key=None,
        backend_cors_origins=cors_origins,
        cache_dir=tmp_path / "cache",
        snapshot_dir=BACKEND_DIR / "data" / "snapshots",
    )
    app = create_app(settings=settings)
    repo = MarketDataRepository(
        settings=settings,
        yahoo_provider=FailingStubProvider("yahoo", reason="empty"),
        eodhd_provider=FailingStubProvider("eodhd", reason="missing_api_key"),
    )
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_repository] = lambda: repo
    return TestClient(app)


def test_health_and_tickers_and_cors(tmp_path: Path) -> None:
    client = _build_offline_client(tmp_path, cors_origins="http://localhost:3000")

    health_resp = client.get(
        "/api/v1/health",
        headers={"Origin": "http://localhost:3000"},
    )
    assert health_resp.status_code == 200
    assert health_resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
    health = _assert_strict_json_no_nan(health_resp.text)
    assert health["status"] == "ok"
    assert health["eodhd_configured"] is False
    assert set(health["snapshot_tickers"].keys()) == {"yahoo", "eodhd"}
    assert len(health["snapshot_tickers"]["yahoo"]) == 7
    assert len(health["snapshot_tickers"]["eodhd"]) == 7

    evil_resp = client.get(
        "/api/v1/health",
        headers={"Origin": "https://evil-untrusted.example.com"},
    )
    assert evil_resp.status_code == 200
    assert evil_resp.headers.get("access-control-allow-origin") != "https://evil-untrusted.example.com"

    assert client.post("/api/v1/health").status_code == 405

    tickers_resp = client.get("/api/v1/tickers")
    assert tickers_resp.status_code == 200
    tickers = _assert_strict_json_no_nan(tickers_resp.text)
    assert len(tickers["equities"]) == 5
    assert len(tickers["benchmarks"]) == 2
    assert {e["symbol"] for e in tickers["equities"] if e["is_default"]} == {"S92.DE", "ENR.DE"}


def test_volatility_1y_252d_warmup_and_5y_252d_yahoo_snapshots(tmp_path: Path) -> None:
    client = _build_offline_client(tmp_path)

    for period in ("1y", "5y"):
        resp = client.get(
            "/api/v1/volatility/S92.DE",
            params={"period": period, "window": 252, "source": "yahoo", "benchmark": "^STOXX50E"},
        )
        assert resp.status_code == 200
        data = _assert_strict_json_no_nan(resp.text)
        assert data["meta"]["effective_period"] == period
        assert data["meta"]["data_status"] == "snapshot"
        assert data["meta"]["notice"] is not None
        assert data["series"][0]["vol_primary"] is not None
        assert data["series"][0]["vol_252d"] is not None
        assert data["series"][0]["vol_primary"] > 0.0
        assert data["series"][0]["drawdown"] == 0.0
        assert data["kpis"]["current_vol"] is not None
        assert data["kpis"]["hist_min"] is not None
        assert data["kpis"]["hist_median"] is not None
        assert data["kpis"]["hist_max"] is not None
        assert data["kpis"]["current_drawdown"] is not None
        assert math.isclose(data["series"][-1]["drawdown"], data["kpis"]["current_drawdown"])


def test_volatility_eodhd_clamping_and_6m_252d_no_nan_leak(tmp_path: Path) -> None:
    client = _build_offline_client(tmp_path)

    resp_3y = client.get(
        "/api/v1/volatility/ENR.DE",
        params={"period": "3y", "window": 20, "source": "eodhd", "benchmark": "^GDAXI"},
    )
    assert resp_3y.status_code == 200
    data_3y = _assert_strict_json_no_nan(resp_3y.text)
    assert data_3y["meta"]["period"] == "3y"
    assert data_3y["meta"]["effective_period"] == "1y"
    assert "bridée à 1 an" in data_3y["meta"]["notice"]

    resp_6m_252 = client.get(
        "/api/v1/volatility/S92.DE",
        params={"period": "6m", "window": 252, "source": "eodhd", "benchmark": "none"},
    )
    assert resp_6m_252.status_code == 200
    data_6m_252 = _assert_strict_json_no_nan(resp_6m_252.text)
    assert 0.0 <= data_6m_252["kpis"]["percentile"] <= 100.0
    assert data_6m_252["kpis"]["relative_vol"] is None
    assert data_6m_252["kpis"]["beta_60d"] is None


def test_volatility_validation_and_error_responses_in_french(tmp_path: Path) -> None:
    client = _build_offline_client(tmp_path)

    for bad_symbol in ("S92.DE;DROP", "..%2F..%2Fetc%2Fpasswd"):
        resp = client.get(f"/api/v1/volatility/{bad_symbol}")
        assert resp.status_code in {404, 422}

    bad_params = client.get("/api/v1/volatility/S92.DE", params={"window": 19})
    assert bad_params.status_code == 422

    missing_resp = client.get("/api/v1/volatility/UNKNOWN.DE")
    assert missing_resp.status_code == 404
    assert "introuvables" in missing_resp.json()["detail"].lower()


def test_compare_sources_snapshot_and_aapl_graceful_unavailable(tmp_path: Path) -> None:
    client = _build_offline_client(tmp_path)

    for sym in ("S92.DE", "ENR.DE", "^STOXX50E"):
        resp = client.get(f"/api/v1/compare-sources/{sym}", params={"window": 20})
        assert resp.status_code == 200
        data = _assert_strict_json_no_nan(resp.text)
        assert data["comparison_available"] is True
        assert data["meta"]["yahoo_status"] == "snapshot"
        assert data["meta"]["eodhd_status"] == "snapshot"
        assert data["audit"]["shared_days"] == len(data["series"])
        assert len(data["top_discrepancies"]) <= 10

    aapl_resp = client.get("/api/v1/compare-sources/AAPL")
    assert aapl_resp.status_code == 200
    aapl_data = _assert_strict_json_no_nan(aapl_resp.text)
    assert aapl_data["comparison_available"] is False
    assert aapl_data["reason"] is not None
    assert "correspondance eodhd" in aapl_data["reason"].lower()

    bad_w = client.get("/api/v1/compare-sources/S92.DE", params={"window": 252})
    assert bad_w.status_code == 422


def test_offline_snapshot_matrix_all_tickers_sources_and_windows(tmp_path: Path) -> None:
    client = _build_offline_client(tmp_path)

    matrix = [
        ("S92.DE", "6m", 20, "yahoo", "^STOXX50E"),
        ("S92.DE", "1y", 60, "eodhd", "^GDAXI"),
        ("ENR.DE", "3y", 252, "yahoo", "none"),
        ("ENR.DE", "5y", 20, "eodhd", "^STOXX50E"),
        ("SU.PA", "1y", 252, "yahoo", "^GDAXI"),
        ("SAP.DE", "6m", 60, "eodhd", "^STOXX50E"),
        ("TTE.PA", "5y", 252, "eodhd", "none"),
        ("^STOXX50E", "3y", 60, "yahoo", "^STOXX50E"),
        ("^GDAXI", "3y", 252, "eodhd", "^GDAXI"),
    ]
    for sym, period, window, source, benchmark in matrix:
        resp = client.get(
            f"/api/v1/volatility/{sym}",
            params={
                "period": period,
                "window": window,
                "source": source,
                "benchmark": benchmark,
            },
        )
        assert resp.status_code == 200
        data = _assert_strict_json_no_nan(resp.text)
        assert data["meta"]["symbol"] == sym
        assert data["meta"]["trading_days"] == len(data["series"]) > 0
        assert 0.0 <= data["kpis"]["percentile"] <= 100.0
        if sym == "^STOXX50E" and benchmark == "^STOXX50E":
            assert data["kpis"]["relative_vol"] == 1.0 or math.isclose(
                data["kpis"]["relative_vol"], 1.0, abs_tol=1e-6
            )

    for sym in ("S92.DE", "ENR.DE", "SU.PA", "SAP.DE", "TTE.PA", "^STOXX50E", "^GDAXI"):
        for cmp_win in (20, 60):
            resp = client.get(f"/api/v1/compare-sources/{sym}", params={"window": cmp_win})
            assert resp.status_code == 200
            cmp_data = _assert_strict_json_no_nan(resp.text)
            assert cmp_data["comparison_available"] is True
            assert cmp_data["meta"]["window"] == cmp_win
            assert -1.0 <= cmp_data["audit"]["return_correlation"] <= 1.0


def test_create_app_injects_custom_settings_via_di(tmp_path: Path) -> None:
    empty_snapshots = tmp_path / "empty_snapshots"
    empty_snapshots.mkdir(parents=True, exist_ok=True)
    cache_dir = tmp_path / "cache"

    settings_disabled = Settings(
        eodhd_api_key=None,
        cache_dir=cache_dir,
        snapshot_dir=empty_snapshots,
    )
    client_disabled = TestClient(create_app(settings=settings_disabled))
    resp_disabled = client_disabled.get("/api/v1/health")
    assert resp_disabled.status_code == 200
    payload_disabled = _assert_strict_json_no_nan(resp_disabled.text)
    assert payload_disabled["eodhd_configured"] is False
    assert payload_disabled["snapshot_tickers"] == {"yahoo": [], "eodhd": []}
    assert payload_disabled["latest_snapshot_at"] is None

    settings_enabled = Settings(
        eodhd_api_key="test-override-key",
        cache_dir=cache_dir,
        snapshot_dir=empty_snapshots,
    )
    client_enabled = TestClient(create_app(settings=settings_enabled))
    resp_enabled = client_enabled.get("/api/v1/health")
    assert resp_enabled.status_code == 200
    payload_enabled = _assert_strict_json_no_nan(resp_enabled.text)
    assert payload_enabled["eodhd_configured"] is True
    assert payload_enabled["snapshot_tickers"] == {"yahoo": [], "eodhd": []}
    assert payload_enabled["latest_snapshot_at"] is None
