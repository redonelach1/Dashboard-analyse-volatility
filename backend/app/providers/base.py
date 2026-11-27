"""Canonical OHLCV contract, exceptions, and provider abstract interface."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from typing import Literal

import pandas as pd

CANONICAL_COLUMNS: tuple[str, ...] = ("open", "high", "low", "close", "adj_close", "volume")

_COLUMN_ALIASES: dict[str, str] = {
    "open": "open",
    "high": "high",
    "low": "low",
    "close": "close",
    "adj close": "adj_close",
    "adj_close": "adj_close",
    "adjusted_close": "adj_close",
    "adjusted close": "adj_close",
    "volume": "volume",
    "date": "date",
}


class ProviderUnavailableError(Exception):
    """Raised when a market data provider fails, is unconfigured, or returns no data."""

    def __init__(
        self,
        message: str,
        *,
        source: str | None = None,
        reason: str | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.source = source
        self.reason = reason
        self.status_code = status_code


@dataclass
class ProviderFetchResult:
    """Normalized market data result along with provenance metadata."""

    df: pd.DataFrame
    source: Literal["yahoo", "eodhd"]
    data_status: Literal["live", "cache", "snapshot"]
    as_of_date: str
    notice: str | None = None


def _empty_canonical_df() -> pd.DataFrame:
    return pd.DataFrame(
        {col: pd.Series(dtype="float64") for col in CANONICAL_COLUMNS},
        index=pd.DatetimeIndex([], name="date"),
    )


def _to_naive_timestamp(val: object) -> pd.Timestamp:
    if val is None:
        return pd.NaT
    try:
        if pd.isna(val):
            return pd.NaT
        ts = pd.Timestamp(val)
    except (ValueError, TypeError):
        return pd.NaT
    if pd.isna(ts):
        return pd.NaT
    if ts.tzinfo is not None:
        return ts.tz_localize(None)
    return ts


def _to_naive_datetime_index(index: pd.Index) -> pd.DatetimeIndex:
    if isinstance(index, pd.DatetimeIndex):
        return index.tz_localize(None) if index.tz is not None else index
    try:
        converted = pd.to_datetime(index, errors="raise")
        if isinstance(converted, pd.DatetimeIndex):
            return converted.tz_localize(None) if converted.tz is not None else converted
    except (ValueError, TypeError):
        pass
    return pd.DatetimeIndex([_to_naive_timestamp(val) for val in index])


def normalize_ohlcv(df: pd.DataFrame | None) -> pd.DataFrame:
    """Normalize an OHLCV DataFrame to the canonical tz-naive float64 contract."""
    if df is None or df.empty:
        return _empty_canonical_df()

    work = df.copy()
    renamed: dict[object, str] = {}
    for col in work.columns:
        key = str(col).strip().lower()
        renamed[col] = _COLUMN_ALIASES.get(key, key.replace(" ", "_"))
    work = work.rename(columns=renamed)
    work = work.loc[:, ~work.columns.duplicated()]

    if not isinstance(work.index, pd.DatetimeIndex) and "date" in work.columns:
        work = work.set_index("date")

    idx = _to_naive_datetime_index(work.index)
    valid_idx = idx.notna()
    work = work.loc[valid_idx].copy()
    if work.empty:
        return _empty_canonical_df()

    work.index = idx[valid_idx].normalize()
    work.index.name = "date"

    required_cols = ("open", "high", "low", "close", "adj_close")
    missing = [col for col in required_cols if col not in work.columns]
    if missing:
        raise ValueError(f"Missing required OHLCV columns: {missing}")

    if "volume" not in work.columns:
        work["volume"] = 0.0

    work = work[list(CANONICAL_COLUMNS)].copy()
    for col in CANONICAL_COLUMNS:
        work[col] = pd.to_numeric(work[col], errors="coerce").astype("float64")
    work["volume"] = work["volume"].fillna(0.0).astype("float64")

    valid_rows = (
        work["close"].notna()
        & work["adj_close"].notna()
        & (work["close"] > 0.0)
        & (work["adj_close"] > 0.0)
    )
    work = work.loc[valid_rows]
    if work.empty:
        return _empty_canonical_df()

    work = work.sort_index(ascending=True)
    work = work[~work.index.duplicated(keep="last")]
    work.index.name = "date"
    for col in CANONICAL_COLUMNS:
        work[col] = work[col].astype("float64")
    return work


class MarketDataProvider(ABC):
    """Abstract base class for market data providers."""

    source_name: Literal["yahoo", "eodhd"]

    @abstractmethod
    def fetch_history(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        """Fetch and return canonical OHLCV history covering [start_date, end_date]."""
