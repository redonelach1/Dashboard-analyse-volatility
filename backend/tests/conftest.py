"""Shared pytest fixtures and Windows-safe tmp_path override for backend tests."""

from __future__ import annotations

import tempfile
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from app.providers.base import MarketDataProvider, ProviderUnavailableError


@pytest.fixture
def tmp_path() -> Iterator[Path]:
    """Use TemporaryDirectory directly to avoid Windows symlink_to hangs in pytest tmpdir."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        yield Path(tmp_dir)


class FailingStubProvider(MarketDataProvider):
    """Offline stub provider that always raises ProviderUnavailableError."""

    def __init__(self, source_name: str, reason: str = "network_error") -> None:
        self.source_name = source_name  # type: ignore[assignment]
        self.reason = reason
        self.calls: list[tuple[str, date, date]] = []

    def fetch_history(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        self.calls.append((symbol, start_date, end_date))
        raise ProviderUnavailableError(
            f"{self.source_name} unavailable ({self.reason})",
            source=self.source_name,
            reason=self.reason,
        )


def make_ohlcv_df(
    dates: pd.DatetimeIndex,
    adj_closes: list[float],
    *,
    highs: list[float] | None = None,
    lows: list[float] | None = None,
) -> pd.DataFrame:
    """Build a canonical tz-naive OHLCV DataFrame for deterministic unit tests."""
    n = len(dates)
    assert len(adj_closes) == n
    hi = highs if highs is not None else [p * 1.01 for p in adj_closes]
    lo = lows if lows is not None else [p * 0.99 for p in adj_closes]
    return pd.DataFrame(
        {
            "open": adj_closes,
            "high": hi,
            "low": lo,
            "close": adj_closes,
            "adj_close": adj_closes,
            "volume": [100_000.0] * n,
        },
        index=pd.DatetimeIndex(dates, name="date"),
        dtype="float64",
    )
