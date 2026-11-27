"""Additional offline repository & provider resilience tests for Milestone M2."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx
import pytest

from app.config import BACKEND_DIR, TICKER_REGISTRY, Settings
from app.providers.base import ProviderUnavailableError
from app.providers.eodhd import EODHDProvider
from app.providers.repository import MarketDataRepository
from tests.conftest import FailingStubProvider


def test_bundled_snapshots_fallback_for_all_7_registry_tickers(tmp_path: Path) -> None:
    settings = Settings(
        eodhd_api_key=None,
        cache_dir=tmp_path / "cache",
        snapshot_dir=BACKEND_DIR / "data" / "snapshots",
    )
    repo = MarketDataRepository(
        settings=settings,
        yahoo_provider=FailingStubProvider("yahoo", reason="request_failed"),
        eodhd_provider=FailingStubProvider("eodhd", reason="missing_api_key"),
    )

    for symbol in TICKER_REGISTRY:
        y_res = repo.get_ohlcv(symbol, "yahoo", date(2025, 1, 1), date(2026, 11, 27))
        assert y_res.data_status == "snapshot"
        assert y_res.notice is not None and "Mode snapshot actif" in y_res.notice
        assert not y_res.df.empty

        e_res = repo.get_ohlcv(symbol, "eodhd", date(2025, 11, 27), date(2026, 11, 27))
        assert e_res.data_status == "snapshot"
        assert e_res.notice is not None and "clé API EODHD non configurée" in e_res.notice
        assert not e_res.df.empty


def test_unknown_ticker_without_cache_or_snapshot_reraises(tmp_path: Path) -> None:
    settings = Settings(
        eodhd_api_key=None,
        cache_dir=tmp_path / "cache",
        snapshot_dir=tmp_path / "empty_snapshots",
    )
    repo = MarketDataRepository(
        settings=settings,
        yahoo_provider=FailingStubProvider("yahoo", reason="empty"),
        eodhd_provider=FailingStubProvider("eodhd", reason="missing_api_key"),
    )

    with pytest.raises(ProviderUnavailableError) as exc_y:
        repo.get_ohlcv("UNKNOWN.DE", "yahoo", date(2025, 11, 1), date(2026, 11, 1))
    assert exc_y.value.reason == "empty"

    with pytest.raises(ProviderUnavailableError) as exc_e:
        repo.get_ohlcv("UNKNOWN.DE", "eodhd", date(2025, 11, 1), date(2026, 11, 1))
    assert exc_e.value.reason == "missing_api_key"


def test_eodhd_provider_handles_401_500_and_invalid_json_without_key_leak() -> None:
    secret_key = "dummy_test_secret_token"

    for status, expected_reason in [(401, "unauthorized"), (500, "http_error")]:
        client = httpx.Client(
            transport=httpx.MockTransport(lambda req, st=status: httpx.Response(st, text="err"))
        )
        provider = EODHDProvider(api_key=secret_key, client=client)
        with pytest.raises(ProviderUnavailableError) as exc_info:
            provider.fetch_history("S92.DE", date(2026, 1, 1), date(2026, 2, 1))
        assert exc_info.value.reason == expected_reason
        assert secret_key not in str(exc_info.value)

    bad_json_client = httpx.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, text="not-json"))
    )
    with pytest.raises(ProviderUnavailableError) as exc_json:
        EODHDProvider(api_key=secret_key, client=bad_json_client).fetch_history(
            "S92.DE", date(2026, 1, 1), date(2026, 2, 1)
        )
    assert exc_json.value.reason == "invalid_json"
