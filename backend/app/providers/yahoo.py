"""Yahoo Finance market data provider using yfinance."""

from datetime import date, timedelta
from typing import Literal

import pandas as pd
import yfinance as yf

from app.providers.base import (
    MarketDataProvider,
    ProviderUnavailableError,
    normalize_ohlcv,
)

_OHLCV_FIELD_NAMES = {
    "open",
    "high",
    "low",
    "close",
    "adj close",
    "adj_close",
    "volume",
}


class YahooFinanceProvider(MarketDataProvider):
    """Adapter for daily adjusted OHLCV bars from Yahoo Finance."""

    source_name: Literal["yahoo", "eodhd"] = "yahoo"

    def fetch_history(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        clean_symbol = symbol.strip().upper()
        if not clean_symbol:
            raise ValueError("Ticker symbol must not be empty")
        if start_date > end_date:
            raise ValueError("start_date must be less than or equal to end_date")

        try:
            raw = yf.download(
                tickers=clean_symbol,
                start=start_date.isoformat(),
                end=(end_date + timedelta(days=1)).isoformat(),
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=False,
            )
        except Exception as exc:
            raise ProviderUnavailableError(
                f"Yahoo Finance request failed for {clean_symbol}: {exc}",
                source="yahoo",
                reason="request_failed",
            ) from exc

        if raw is None or raw.empty:
            raise ProviderUnavailableError(
                f"Yahoo Finance returned empty data for {clean_symbol}",
                source="yahoo",
                reason="empty",
            )

        work = raw.copy()
        if isinstance(work.columns, pd.MultiIndex):
            lvl0 = {str(col).strip().lower() for col in work.columns.get_level_values(0)}
            lvl1 = (
                {str(col).strip().lower() for col in work.columns.get_level_values(1)}
                if work.columns.nlevels > 1
                else set()
            )
            if lvl0 & _OHLCV_FIELD_NAMES:
                work.columns = work.columns.get_level_values(0)
            elif lvl1 & _OHLCV_FIELD_NAMES:
                work.columns = work.columns.get_level_values(1)
            else:
                work.columns = work.columns.get_level_values(0)
            work = work.loc[:, ~work.columns.duplicated()]

        renamed = {
            col: (
                "adj_close"
                if str(col).strip().lower() in ("adj close", "adj_close", "adjusted_close")
                else str(col).strip().lower().replace(" ", "_")
            )
            for col in work.columns
        }
        work = work.rename(columns=renamed)
        work = work.loc[:, ~work.columns.duplicated()]

        if "close" not in work.columns:
            raise ProviderUnavailableError(
                f"Yahoo Finance response missing close prices for {clean_symbol}",
                source="yahoo",
                reason="missing_close",
            )

        if "adj_close" not in work.columns or work["adj_close"].isna().all():
            work["adj_close"] = work["close"]
        if "volume" not in work.columns:
            work["volume"] = 0.0

        if isinstance(work.index, pd.DatetimeIndex) and work.index.tz is not None:
            work.index = work.index.tz_localize(None)

        normalized = normalize_ohlcv(work)
        sliced = normalized.loc[pd.Timestamp(start_date) : pd.Timestamp(end_date)]
        if sliced.empty:
            raise ProviderUnavailableError(
                f"Yahoo Finance returned no valid OHLCV rows for {clean_symbol}",
                source="yahoo",
                reason="empty_after_normalize",
            )
        return sliced
