"""Strict Pydantic v2 contracts with recursive NaN/Inf -> None sanitization."""

from __future__ import annotations

import math
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator


def sanitize_json_numbers(value: Any) -> Any:
    """Recursively convert NaN/Inf/-Inf floats and NumPy scalars to JSON-safe Python values."""
    if value is None:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (float, np.floating)):
        numeric = float(value)
        if math.isnan(numeric) or math.isinf(numeric):
            return None
        return numeric
    if isinstance(value, dict):
        return {key: sanitize_json_numbers(val) for key, val in value.items()}
    if isinstance(value, list):
        return [sanitize_json_numbers(item) for item in value]
    if isinstance(value, tuple):
        return [sanitize_json_numbers(item) for item in value]
    return value


class _SanitizedBaseModel(BaseModel):
    """Base model that recursively sanitizes non-finite floats before validation."""

    model_config = ConfigDict(extra="forbid", ser_json_inf_nan="null")

    @model_validator(mode="before")
    @classmethod
    def _sanitize_input(cls, data: Any) -> Any:
        return sanitize_json_numbers(data)


class HealthResponse(_SanitizedBaseModel):
    status: Literal["ok"] = "ok"
    service: str = "Volatility Desk API"
    eodhd_configured: bool
    cached_tickers: list[str] = Field(default_factory=list)
    snapshot_tickers: dict[str, list[str]] = Field(default_factory=dict)
    latest_snapshot_at: str | None = None


class TickerInfo(_SanitizedBaseModel):
    symbol: str
    eodhd_symbol: str | None = None
    name: str
    sector: str
    currency: str
    kind: Literal["equity", "benchmark"]
    is_default: bool


class TickersResponse(_SanitizedBaseModel):
    equities: list[TickerInfo]
    benchmarks: list[TickerInfo]


class VolatilityMeta(_SanitizedBaseModel):
    symbol: str
    name: str
    sector: str
    currency: str
    source: Literal["yahoo", "eodhd"]
    data_status: Literal["live", "cache", "snapshot"]
    as_of_date: str
    period: Literal["6m", "1y", "3y", "5y"]
    effective_period: Literal["6m", "1y", "3y", "5y"]
    window: Literal[20, 60, 252]
    benchmark: Literal["^STOXX50E", "^GDAXI", "none"]
    trading_days: int
    notice: str | None = None


class VolatilityKPIs(_SanitizedBaseModel):
    current_vol: float | None = None
    current_parkinson_vol: float | None = None
    vol_20d: float | None = None
    vol_60d: float | None = None
    vol_252d: float | None = None
    percentile: float = Field(ge=0.0, le=100.0)
    z_score: float | None = None
    regime: Literal["Calm", "Normal", "Elevated", "Stress"]
    term_ratio: float | None = None
    term_trend: Literal["Expanding", "Compressing", "Stable"] | None = None
    vol_1m_change: float | None = None
    max_drawdown: float | None = None
    relative_vol: float | None = None
    beta_60d: float | None = None
    hist_min: float | None = None
    hist_median: float | None = None
    hist_max: float | None = None
    current_drawdown: float | None = None


class VolatilityPoint(_SanitizedBaseModel):
    date: str
    close: float
    log_return: float | None = None
    vol_primary: float | None = None
    vol_20d: float | None = None
    vol_60d: float | None = None
    vol_252d: float | None = None
    parkinson_vol: float | None = None
    drawdown: float
    bench_vol: float | None = None
    relative_vol: float | None = None
    beta_60d: float | None = None
    is_stress: bool = False


class DistributionBin(_SanitizedBaseModel):
    bin_start: float
    bin_end: float
    count: int
    regime: Literal["Calm", "Normal", "Elevated", "Stress"]


class VolatilityDistribution(_SanitizedBaseModel):
    p25: float | None = None
    p50: float | None = None
    p75: float | None = None
    p90: float | None = None
    current_value: float | None = None
    bins: list[DistributionBin] = Field(default_factory=list)


class VolatilityResponse(_SanitizedBaseModel):
    meta: VolatilityMeta
    kpis: VolatilityKPIs
    summary_text: str
    series: list[VolatilityPoint]
    distribution: VolatilityDistribution


class ComparisonMeta(_SanitizedBaseModel):
    symbol: str
    yahoo_symbol: str
    eodhd_symbol: str
    yahoo_status: Literal["live", "cache", "snapshot"]
    eodhd_status: Literal["live", "cache", "snapshot"]
    window: Literal[20, 60]
    overlap_start: str
    overlap_end: str
    scope_note: str


class ComparisonAudit(_SanitizedBaseModel):
    shared_days: int
    yahoo_only_dates: list[str] = Field(default_factory=list)
    eodhd_only_dates: list[str] = Field(default_factory=list)
    mean_abs_close_diff_bps: float
    max_abs_close_diff_bps: float
    return_correlation: float
    current_vol_diff_pp: float | None = None
    vol_rmse_pp: float | None = None


class ComparisonPoint(_SanitizedBaseModel):
    date: str
    yahoo_close: float
    eodhd_close: float
    close_diff_bps: float
    yahoo_vol: float | None = None
    eodhd_vol: float | None = None
    vol_diff_pp: float | None = None


class DiscrepancyItem(_SanitizedBaseModel):
    date: str
    yahoo_close: float
    eodhd_close: float
    close_diff_bps: float
    flag: Literal["Adjustment/Dividend Delta", "Rounding/Feed Spread"]


class SourceComparisonResponse(_SanitizedBaseModel):
    comparison_available: bool
    reason: str | None = None
    meta: ComparisonMeta | None = None
    audit: ComparisonAudit | None = None
    series: list[ComparisonPoint] = Field(default_factory=list)
    top_discrepancies: list[DiscrepancyItem] = Field(default_factory=list)
