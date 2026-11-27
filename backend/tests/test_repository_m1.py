"""Offline unit tests for Milestone M1 config, providers, and repository."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import httpx
import numpy as np
import pandas as pd
import pytest

from app.config import (
    BACKEND_DIR,
    TICKER_REGISTRY,
    Settings,
    get_ticker_metadata,
    map_yahoo_to_eodhd,
)
from app.providers.base import (
    CANONICAL_COLUMNS,
    MarketDataProvider,
    ProviderUnavailableError,
    normalize_ohlcv,
)
from app.providers.eodhd import EODHDProvider
from app.providers.repository import MarketDataRepository, safe_symbol
from app.providers.yahoo import YahooFinanceProvider


@pytest.fixture
def tmp_path() -> Iterator[Path]:
    """Use TemporaryDirectory directly to avoid Windows symlink_to hangs in pytest tmpdir."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        yield Path(tmp_dir)


def _make_sample_df(
    start: str = "2026-01-05",
    periods: int = 5,
    base: float = 100.0,
) -> pd.DataFrame:
    dates = pd.date_range(start=start, periods=periods, freq="B")
    prices = [base + i for i in range(periods)]
    return pd.DataFrame(
        {
            "open": prices,
            "high": [p + 2.0 for p in prices],
            "low": [p - 2.0 for p in prices],
            "close": prices,
            "adj_close": prices,
            "volume": [1000.0 + i * 10 for i in range(periods)],
        },
        index=pd.DatetimeIndex(dates, name="date"),
    )


class _StubProvider(MarketDataProvider):
    def __init__(
        self,
        source_name: str,
        df: pd.DataFrame | None = None,
        error: ProviderUnavailableError | None = None,
    ) -> None:
        self.source_name = source_name  # type: ignore[assignment]
        self._df = df
        self._error = error
        self.calls: list[tuple[str, date, date]] = []

    def fetch_history(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        self.calls.append((symbol, start_date, end_date))
        if self._error is not None:
            raise self._error
        assert self._df is not None
        return self._df.copy()


def test_ticker_registry_and_suffix_mapper() -> None:
    expected_keys = {"S92.DE", "ENR.DE", "SU.PA", "SAP.DE", "TTE.PA", "^STOXX50E", "^GDAXI"}
    assert set(TICKER_REGISTRY.keys()) == expected_keys

    assert get_ticker_metadata("s92.de") is TICKER_REGISTRY["S92.DE"]
    assert TICKER_REGISTRY["S92.DE"].is_default is True
    assert TICKER_REGISTRY["ENR.DE"].is_default is True
    assert TICKER_REGISTRY["^STOXX50E"].is_default is True
    assert TICKER_REGISTRY["^GDAXI"].is_default is False

    assert map_yahoo_to_eodhd("S92.DE") == "S92.XETRA"
    assert map_yahoo_to_eodhd("^STOXX50E") == "STOXX50E.INDX"
    assert map_yahoo_to_eodhd("^GDAXI") == "GDAXI.INDX"
    assert map_yahoo_to_eodhd(" air.pa ") == "AIR.PA"
    assert map_yahoo_to_eodhd("ASML.AS") == "ASML.AS"
    assert map_yahoo_to_eodhd("SAN.MC") == "SAN.MC"
    assert map_yahoo_to_eodhd("ENI.MI") == "ENI.MI"
    assert map_yahoo_to_eodhd("BP.L") == "BP.LSE"
    assert map_yahoo_to_eodhd("NESN.SW") == "NESN.SW"

    assert map_yahoo_to_eodhd("AAPL") is None
    assert map_yahoo_to_eodhd("FOO.XYZ") is None
    assert map_yahoo_to_eodhd("^FCHI") is None
    assert map_yahoo_to_eodhd("   ") is None


def test_settings_path_anchoring_and_blank_key(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "EODHD_API_KEY=\n"
        "BACKEND_CORS_ORIGINS=http://localhost:3000, https://example.com\n"
        "NEXT_PUBLIC_API_URL=http://localhost:8000\n",
        encoding="utf-8",
    )

    with patch.dict(os.environ, {}, clear=False):
        os.environ.pop("EODHD_API_KEY", None)
        settings = Settings(_env_file=env_file)

    assert settings.eodhd_api_key is None
    assert settings.is_eodhd_configured is False
    assert settings.cors_origins_list == ["http://localhost:3000", "https://example.com"]
    assert settings.cache_dir == BACKEND_DIR / "data" / "cache"
    assert settings.snapshot_dir == BACKEND_DIR / "data" / "snapshots"

    ws_settings = Settings(_env_file=env_file, eodhd_api_key="   ")
    assert ws_settings.eodhd_api_key is None
    assert ws_settings.is_eodhd_configured is False


def test_normalize_ohlcv_timezone_dedup_and_invalid_rows() -> None:
    empty = normalize_ohlcv(pd.DataFrame())
    assert empty.empty
    assert list(empty.columns) == list(CANONICAL_COLUMNS)
    assert empty.index.name == "date"

    # Mixed CET/CEST midnight timestamps must preserve local calendar date (no UTC -1 day shift)
    raw_idx = [
        pd.Timestamp("2026-01-03 00:00:00+01:00"),
        pd.Timestamp("2026-01-02 00:00:00+01:00"),
        pd.Timestamp("2026-01-02 00:00:00+01:00"),  # duplicate -> keep last
        pd.Timestamp("2026-07-02 00:00:00+02:00"),  # CEST -> still 2026-07-02
        pd.Timestamp("2026-07-03 00:00:00+02:00"),  # invalid close <= 0 -> dropped
        pd.Timestamp("2026-07-06 00:00:00+02:00"),  # invalid NaN adj_close -> dropped
    ]
    raw = pd.DataFrame(
        {
            "Open": [10, 20, 21, 30, 40, 50],
            "High": [12, 22, 23, 32, 42, 52],
            "Low": [9, 19, 20, 29, 39, 49],
            "Close": [11, 21, 22, 31, 0.0, 51],
            "Adj Close": [11, 21, 22, 31, 41, np.nan],
            "Volume": [100, 200, 250, np.nan, 400, 500],
        },
        index=raw_idx,
    )

    norm = normalize_ohlcv(raw)
    assert norm.index.tz is None
    assert norm.index.name == "date"
    assert [d.strftime("%Y-%m-%d") for d in norm.index] == [
        "2026-01-02",
        "2026-01-03",
        "2026-07-02",
    ]
    assert norm.loc[pd.Timestamp("2026-01-02"), "close"] == 22.0
    assert norm.loc[pd.Timestamp("2026-07-02"), "volume"] == 0.0
    for col in CANONICAL_COLUMNS:
        assert norm[col].dtype == np.float64


def test_yahoo_provider_multiindex_and_close_fallback() -> None:
    dates = pd.DatetimeIndex(
        [
            pd.Timestamp("2026-03-02 00:00:00+01:00"),
            pd.Timestamp("2026-03-03 00:00:00+01:00"),
        ],
        name="Date",
    )
    cols = pd.MultiIndex.from_tuples(
        [
            ("Open", "S92.DE"),
            ("High", "S92.DE"),
            ("Low", "S92.DE"),
            ("Close", "S92.DE"),
            ("Volume", "S92.DE"),
        ],
        names=["Price", "Ticker"],
    )
    yf_df = pd.DataFrame(
        [
            [20.0, 22.0, 19.5, 21.0, 150000],
            [21.0, 23.0, 20.5, 22.5, 180000],
        ],
        index=dates,
        columns=cols,
    )

    provider = YahooFinanceProvider()
    with patch("app.providers.yahoo.yf.download", return_value=yf_df) as mock_dl:
        result = provider.fetch_history("s92.de", date(2026, 3, 2), date(2026, 3, 3))

    mock_dl.assert_called_once_with(
        tickers="S92.DE",
        start="2026-03-02",
        end="2026-03-04",
        interval="1d",
        auto_adjust=True,
        progress=False,
        threads=False,
    )
    assert list(result.columns) == list(CANONICAL_COLUMNS)
    assert result.index.tz is None
    assert [d.strftime("%Y-%m-%d") for d in result.index] == ["2026-03-02", "2026-03-03"]
    assert np.allclose(result["adj_close"], result["close"])

    with patch("app.providers.yahoo.yf.download", return_value=pd.DataFrame()):
        with pytest.raises(ProviderUnavailableError) as exc_info:
            provider.fetch_history("S92.DE", date(2026, 3, 2), date(2026, 3, 3))
    assert exc_info.value.reason == "empty"


def test_eodhd_provider_scaling_and_typed_errors() -> None:
    secret_key = "dummy_secret_not_real"

    # Missing key -> immediate error, no HTTP
    no_key_provider = EODHDProvider(api_key=None)
    with pytest.raises(ProviderUnavailableError) as exc_missing:
        no_key_provider.fetch_history("S92.DE", date(2026, 1, 1), date(2026, 1, 10))
    assert exc_missing.value.reason == "missing_api_key"

    # Unsupported symbol -> immediate error
    with pytest.raises(ProviderUnavailableError) as exc_unsupp:
        EODHDProvider(api_key=secret_key).fetch_history("AAPL", date(2026, 1, 1), date(2026, 1, 10))
    assert exc_unsupp.value.reason == "unsupported_symbol"

    # Successful response with proportional OHLC scaling
    payload = [
        {
            "date": "2026-01-05",
            "open": 100.0,
            "high": 110.0,
            "low": 90.0,
            "close": 100.0,
            "adjusted_close": 50.0,
            "volume": 12000,
        },
        {
            "date": "2026-01-06",
            "open": 102.0,
            "high": 108.0,
            "low": 96.0,
            "close": 104.0,
            "adjusted_close": 52.0,
            "volume": 15000,
        },
    ]

    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/eod/S92.XETRA"
        return httpx.Response(200, json=payload)

    client_ok = httpx.Client(transport=httpx.MockTransport(ok_handler))
    df = EODHDProvider(api_key=secret_key, client=client_ok).fetch_history(
        "S92.DE", date(2026, 1, 5), date(2026, 1, 6)
    )
    assert df.loc[pd.Timestamp("2026-01-05"), "open"] == pytest.approx(50.0)
    assert df.loc[pd.Timestamp("2026-01-05"), "high"] == pytest.approx(55.0)
    assert df.loc[pd.Timestamp("2026-01-05"), "low"] == pytest.approx(45.0)
    assert df.loc[pd.Timestamp("2026-01-05"), "adj_close"] == pytest.approx(50.0)
    # High/Low ratio preserved after scaling
    hl_ratio = (
        df.loc[pd.Timestamp("2026-01-05"), "high"]
        / df.loc[pd.Timestamp("2026-01-05"), "low"]
    )
    assert hl_ratio == pytest.approx(110.0 / 90.0)

    # HTTP 429 quota_exceeded without leaking api_key
    client_429 = httpx.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(429, text="Rate limit"))
    )
    with pytest.raises(ProviderUnavailableError) as exc_429:
        EODHDProvider(api_key=secret_key, client=client_429).fetch_history(
            "S92.DE", date(2026, 1, 5), date(2026, 1, 6)
        )
    assert exc_429.value.reason == "quota_exceeded"
    assert exc_429.value.status_code == 429
    assert secret_key not in str(exc_429.value)

    # Empty JSON list
    client_empty = httpx.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json=[]))
    )
    with pytest.raises(ProviderUnavailableError) as exc_empty:
        EODHDProvider(api_key=secret_key, client=client_empty).fetch_history(
            "S92.DE", date(2026, 1, 5), date(2026, 1, 6)
        )
    assert exc_empty.value.reason == "empty_payload"

    # Timeout
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    client_timeout = httpx.Client(transport=httpx.MockTransport(timeout_handler))
    with pytest.raises(ProviderUnavailableError) as exc_timeout:
        EODHDProvider(api_key=secret_key, client=client_timeout).fetch_history(
            "S92.DE", date(2026, 1, 5), date(2026, 1, 6)
        )
    assert exc_timeout.value.reason == "timeout"


def test_repository_warmup_cache_hit_and_snapshot_fallback(tmp_path: Path) -> None:
    assert safe_symbol("^STOXX50E") == "_STOXX50E"
    assert safe_symbol("^GDAXI") == "_GDAXI"
    assert safe_symbol("S92.DE") == "S92.DE"

    settings = Settings(
        eodhd_api_key=None,
        cache_dir=tmp_path / "cache",
        snapshot_dir=tmp_path / "snapshots",
        yahoo_cache_ttl_hours=12,
        eodhd_cache_ttl_hours=24,
        warmup_calendar_days=400,
    )

    sample_df = _make_sample_df(start="2024-11-01", periods=311)  # through 2026-01-09 (Fri)
    yahoo_stub = _StubProvider("yahoo", df=sample_df)
    eodhd_stub = _StubProvider(
        "eodhd",
        error=ProviderUnavailableError("no key", source="eodhd", reason="missing_api_key"),
    )
    repo = MarketDataRepository(
        settings=settings,
        yahoo_provider=yahoo_stub,
        eodhd_provider=eodhd_stub,
    )

    req_start = date(2025, 12, 10)
    req_end = date(2026, 1, 10)
    expected_fetch_start = req_start - timedelta(days=400)

    # 1. Live fetch populates cache and respects 400D warmup
    live_res = repo.get_ohlcv("^STOXX50E", "yahoo", req_start, req_end)
    assert live_res.data_status == "live"
    assert live_res.notice is None
    assert yahoo_stub.calls == [("^STOXX50E", expected_fetch_start, req_end)]
    assert repo.list_cached_tickers() == ["^STOXX50E"]

    # 2. Repeat call (even with weekend/holiday +2d end_date) hits cache without calling provider
    cache_res = repo.get_ohlcv("^STOXX50E", "yahoo", req_start, req_end + timedelta(days=2))
    assert cache_res.data_status == "cache"
    assert cache_res.notice is None
    assert len(yahoo_stub.calls) == 1

    # 3. Expire cache TTL and ask for wider start -> triggers live call
    meta_path = settings.cache_dir / "yahoo" / "_STOXX50E.meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["fetched_at"] = (datetime.now(UTC) - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta_path.write_text(json.dumps(meta), encoding="utf-8")

    live_res2 = repo.get_ohlcv("^STOXX50E", "yahoo", req_start - timedelta(days=30), req_end)
    assert live_res2.data_status == "live"
    assert len(yahoo_stub.calls) == 2

    # 4. EODHD unavailable -> falls back to newer snapshot over stale cache, with French notice
    stale_cache_dir = settings.cache_dir / "eodhd"
    stale_cache_dir.mkdir(parents=True, exist_ok=True)
    older_df = _make_sample_df(start="2025-11-03", periods=5, base=50.0)
    older_df.to_parquet(stale_cache_dir / "S92.DE.parquet", engine="pyarrow")

    snap_dir = settings.snapshot_dir / "eodhd"
    snap_dir.mkdir(parents=True, exist_ok=True)
    newer_snap_df = _make_sample_df(start="2025-11-10", periods=5, base=75.0)
    newer_snap_df.to_parquet(snap_dir / "S92.DE.parquet", engine="pyarrow")
    manifest = {
        "generated_at": "2026-11-27T04:00:00Z",
        "yahoo": {},
        "eodhd": {
            "S92.DE": {
                "symbol": "S92.DE",
                "safe_symbol": "S92.DE",
                "fetched_at": "2026-11-27T04:00:00Z",
            }
        },
    }
    (settings.snapshot_dir / "manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )

    fallback_res = repo.get_ohlcv("S92.DE", "eodhd", date(2025, 11, 10), date(2025, 11, 20))
    assert fallback_res.data_status == "snapshot"
    assert fallback_res.as_of_date == newer_snap_df.index.max().strftime("%Y-%m-%d")
    assert fallback_res.notice is not None
    assert "Mode snapshot actif" in fallback_res.notice
    assert "clé API EODHD non configurée" in fallback_res.notice
    assert fallback_res.df.iloc[0]["close"] == pytest.approx(75.0)

    assert repo.list_snapshot_tickers() == {"yahoo": [], "eodhd": ["S92.DE"]}
    assert repo.latest_snapshot_at() == "2026-11-27T04:00:00Z"
