"""EODHD REST API market data provider using httpx."""

from datetime import date
from typing import Literal

import httpx
import numpy as np
import pandas as pd

from app.config import map_yahoo_to_eodhd
from app.providers.base import (
    MarketDataProvider,
    ProviderUnavailableError,
    normalize_ohlcv,
)


class EODHDProvider(MarketDataProvider):
    """Adapter for daily adjusted OHLCV bars from the EODHD REST API."""

    source_name: Literal["yahoo", "eodhd"] = "eodhd"
    BASE_URL = "https://eodhd.com/api/eod"

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: float = 15.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key.strip() if isinstance(api_key, str) and api_key.strip() else None
        self.timeout_seconds = timeout_seconds
        self._client = client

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

        if not self.api_key:
            raise ProviderUnavailableError(
                "EODHD_API_KEY is not configured",
                source="eodhd",
                reason="missing_api_key",
            )

        eodhd_symbol = map_yahoo_to_eodhd(clean_symbol)
        if eodhd_symbol is None:
            raise ProviderUnavailableError(
                f"Symbol {clean_symbol} has no EODHD mapping",
                source="eodhd",
                reason="unsupported_symbol",
            )

        url = f"{self.BASE_URL}/{eodhd_symbol}"
        params = {
            "api_token": self.api_key,
            "fmt": "json",
            "from": start_date.isoformat(),
            "to": end_date.isoformat(),
        }

        try:
            if self._client is not None:
                resp = self._client.get(url, params=params)
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    resp = client.get(url, params=params)
        except httpx.TimeoutException as exc:
            raise ProviderUnavailableError(
                f"EODHD request timed out for {eodhd_symbol}",
                source="eodhd",
                reason="timeout",
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailableError(
                f"EODHD network error for {eodhd_symbol}",
                source="eodhd",
                reason="network_error",
            ) from exc

        if resp.status_code in (401, 403):
            raise ProviderUnavailableError(
                f"EODHD authorization failed for {eodhd_symbol} (HTTP {resp.status_code})",
                source="eodhd",
                reason="unauthorized",
                status_code=resp.status_code,
            )
        if resp.status_code in (402, 429):
            raise ProviderUnavailableError(
                f"EODHD quota or plan limit reached for {eodhd_symbol} (HTTP {resp.status_code})",
                source="eodhd",
                reason="quota_exceeded",
                status_code=resp.status_code,
            )
        if resp.status_code >= 400:
            raise ProviderUnavailableError(
                f"EODHD HTTP error {resp.status_code} for {eodhd_symbol}",
                source="eodhd",
                reason="http_error",
                status_code=resp.status_code,
            )

        try:
            payload = resp.json()
        except ValueError as exc:
            raise ProviderUnavailableError(
                f"EODHD returned invalid JSON for {eodhd_symbol}",
                source="eodhd",
                reason="invalid_json",
            ) from exc

        if not isinstance(payload, list) or len(payload) == 0:
            raise ProviderUnavailableError(
                f"EODHD returned empty payload for {eodhd_symbol}",
                source="eodhd",
                reason="empty_payload",
            )

        raw = pd.DataFrame(payload)
        if "adjusted_close" not in raw.columns:
            raise ProviderUnavailableError(
                f"EODHD response missing adjusted_close for {eodhd_symbol}",
                source="eodhd",
                reason="missing_adjusted_close",
            )

        raw = raw.rename(columns={"adjusted_close": "adj_close"})
        for col in ("open", "high", "low"):
            if col not in raw.columns:
                raw[col] = np.nan
        if "close" not in raw.columns:
            raw["close"] = np.nan
        if "volume" not in raw.columns:
            raw["volume"] = 0.0

        for col in ("open", "high", "low", "close", "adj_close", "volume"):
            raw[col] = pd.to_numeric(raw[col], errors="coerce").astype("float64")

        valid_scale = (
            raw["close"].notna()
            & raw["adj_close"].notna()
            & (raw["close"] > 0.0)
            & (raw["adj_close"] > 0.0)
        )
        factor = raw.loc[valid_scale, "adj_close"] / raw.loc[valid_scale, "close"]
        for col in ("open", "high", "low"):
            raw.loc[valid_scale, col] = raw.loc[valid_scale, col] * factor

        if "date" not in raw.columns:
            raise ProviderUnavailableError(
                f"EODHD response missing date field for {eodhd_symbol}",
                source="eodhd",
                reason="missing_date",
            )

        raw = raw.set_index("date")
        normalized = normalize_ohlcv(raw)
        sliced = normalized.loc[pd.Timestamp(start_date) : pd.Timestamp(end_date)]
        if sliced.empty:
            raise ProviderUnavailableError(
                f"EODHD returned no valid OHLCV rows for {eodhd_symbol}",
                source="eodhd",
                reason="empty_after_normalize",
            )
        return sliced
