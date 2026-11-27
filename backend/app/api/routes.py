"""REST API endpoints under /api/v1 for Volatility Desk."""

from __future__ import annotations

import re
from datetime import date
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BeforeValidator

from app.analytics.reconciliation import compute_source_comparison
from app.analytics.volatility import compute_volatility_analysis
from app.config import (
    TICKER_REGISTRY,
    Settings,
    get_settings,
    get_ticker_metadata,
    map_yahoo_to_eodhd,
)
from app.models.schemas import (
    HealthResponse,
    SourceComparisonResponse,
    TickerInfo,
    TickersResponse,
    VolatilityMeta,
    VolatilityResponse,
)
from app.providers.base import ProviderUnavailableError
from app.providers.repository import MarketDataRepository

router = APIRouter()

_SYMBOL_PATTERN = re.compile(r"^[A-Z0-9^._-]{1,20}$")


def _coerce_int(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        try:
            return int(stripped)
        except ValueError:
            return value
    return value


VolatilityWindow = Annotated[Literal[20, 60, 252], BeforeValidator(_coerce_int)]
ComparisonWindow = Annotated[Literal[20, 60], BeforeValidator(_coerce_int)]


def get_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> MarketDataRepository:
    """Provide a MarketDataRepository wired with the active Settings."""
    return MarketDataRepository(settings=settings)


def _normalize_and_validate_symbol(symbol: str) -> str:
    clean = symbol.strip().upper()
    if not clean or ".." in clean or not _SYMBOL_PATTERN.fullmatch(clean):
        raise HTTPException(
            status_code=422,
            detail=(
                "Symbole boursier invalide. Utilisez un ticker Yahoo Finance valide "
                "(ex. S92.DE, ENR.DE, ^STOXX50E)."
            ),
        )
    return clean


def _subtract_period(anchor: date, period: Literal["6m", "1y", "3y", "5y"]) -> date:
    ts = pd.Timestamp(anchor)
    if period == "6m":
        return (ts - pd.DateOffset(months=6)).date()
    if period == "1y":
        return (ts - pd.DateOffset(years=1)).date()
    if period == "3y":
        return (ts - pd.DateOffset(years=3)).date()
    return (ts - pd.DateOffset(years=5)).date()


@router.get("/health", response_model=HealthResponse)
def get_health(
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[MarketDataRepository, Depends(get_repository)],
) -> HealthResponse:
    """Return service health, EODHD configuration state, and cache/snapshot inventory."""
    return HealthResponse(
        status="ok",
        service="Volatility Desk API",
        eodhd_configured=settings.is_eodhd_configured,
        cached_tickers=repo.list_cached_tickers(),
        snapshot_tickers=repo.list_snapshot_tickers(),
        latest_snapshot_at=repo.latest_snapshot_at(),
    )


@router.get("/tickers", response_model=TickersResponse)
def get_tickers() -> TickersResponse:
    """Return pre-configured European equities and benchmark indices."""
    equities: list[TickerInfo] = []
    benchmarks: list[TickerInfo] = []
    for meta in TICKER_REGISTRY.values():
        item = TickerInfo(
            symbol=meta.symbol,
            eodhd_symbol=meta.eodhd_symbol,
            name=meta.name,
            sector=meta.sector,
            currency=meta.currency,
            kind=meta.kind,
            is_default=meta.is_default,
        )
        if meta.kind == "equity":
            equities.append(item)
        else:
            benchmarks.append(item)
    return TickersResponse(equities=equities, benchmarks=benchmarks)


@router.get("/volatility/{symbol}", response_model=VolatilityResponse)
def get_volatility(
    symbol: str,
    repo: Annotated[MarketDataRepository, Depends(get_repository)],
    period: Annotated[Literal["6m", "1y", "3y", "5y"], Query()] = "3y",
    window: Annotated[VolatilityWindow, Query()] = 20,
    source: Annotated[Literal["yahoo", "eodhd"], Query()] = "yahoo",
    benchmark: Annotated[Literal["^STOXX50E", "^GDAXI", "none"], Query()] = "^STOXX50E",
) -> VolatilityResponse:
    """Compute realized/Parkinson volatility, regime, distribution, and relative risk."""
    clean_symbol = _normalize_and_validate_symbol(symbol)

    effective_period: Literal["6m", "1y", "3y", "5y"] = (
        "1y" if (source == "eodhd" and period in ("3y", "5y")) else period
    )
    today = date.today()
    requested_start = _subtract_period(today, effective_period)

    try:
        stock_result = repo.get_ohlcv(clean_symbol, source, requested_start, today)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Paramètres invalides pour le symbole {clean_symbol}.",
        ) from exc
    except ProviderUnavailableError as exc:
        if exc.reason in {
            "empty",
            "empty_after_normalize",
            "empty_payload",
            "unsupported_symbol",
            "missing_close",
        }:
            raise HTTPException(
                status_code=404,
                detail=(
                    f"Données introuvables pour le symbole {clean_symbol} "
                    f"sur la source {source}."
                ),
            ) from exc
        raise HTTPException(
            status_code=503,
            detail=(
                f"Source de données {source} temporairement indisponible pour le symbole "
                f"{clean_symbol}, sans snapshot de secours."
            ),
        ) from exc

    data_max_date = stock_result.df.index.max().date()
    display_end = min(today, data_max_date)
    display_start = _subtract_period(display_end, effective_period)

    bench_df: pd.DataFrame | None = None
    bench_notice: str | None = None
    if benchmark != "none":
        try:
            bench_result = repo.get_ohlcv(benchmark, source, display_start, today)
            bench_df = bench_result.df
        except ProviderUnavailableError:
            bench_df = None
            bench_notice = (
                f"Indice de référence {benchmark} indisponible sur {source} ; "
                "indicateurs relatifs désactivés."
            )

    ticker_meta = get_ticker_metadata(clean_symbol)
    stock_name = ticker_meta.name if ticker_meta is not None else clean_symbol
    sector = ticker_meta.sector if ticker_meta is not None else "Titre personnalisé"
    currency = ticker_meta.currency if ticker_meta is not None else "EUR"

    try:
        analysis = compute_volatility_analysis(
            stock_result.df,
            display_start=display_start,
            display_end=display_end,
            window=window,
            bench_df=bench_df,
            benchmark_name=benchmark,
            stock_name=stock_name,
            period_label=effective_period,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Impossible de calculer la volatilité pour {clean_symbol} : {exc}",
        ) from exc

    notices: list[str] = []
    if source == "eodhd" and period in ("3y", "5y"):
        notices.append(
            "Source EODHD bridée à 1 an (limite de l'offre gratuite) ; "
            "période effective ajustée à 1 an."
        )
    if stock_result.notice:
        notices.append(stock_result.notice)
    if bench_notice:
        notices.append(bench_notice)

    meta = VolatilityMeta(
        symbol=clean_symbol,
        name=stock_name,
        sector=sector,
        currency=currency,
        source=source,
        data_status=stock_result.data_status,
        as_of_date=stock_result.as_of_date,
        period=period,
        effective_period=effective_period,
        window=window,
        benchmark=benchmark,
        trading_days=analysis["trading_days"],
        notice=" ".join(notices) if notices else None,
    )

    return VolatilityResponse(
        meta=meta,
        kpis=analysis["kpis"],
        summary_text=analysis["summary_text"],
        series=analysis["series"],
        distribution=analysis["distribution"],
    )


@router.get("/compare-sources/{symbol}", response_model=SourceComparisonResponse)
def compare_sources(
    symbol: str,
    repo: Annotated[MarketDataRepository, Depends(get_repository)],
    window: Annotated[ComparisonWindow, Query()] = 20,
) -> SourceComparisonResponse:
    """Audit and reconcile Yahoo Finance vs EODHD histories for a given ticker."""
    clean_symbol = _normalize_and_validate_symbol(symbol)
    eodhd_symbol = map_yahoo_to_eodhd(clean_symbol)

    if eodhd_symbol is None:
        return SourceComparisonResponse(
            comparison_available=False,
            reason=(
                f"Le symbole {clean_symbol} ne dispose pas d'une correspondance EODHD "
                "européenne prise en charge pour l'audit multi-sources."
            ),
            meta=None,
            audit=None,
            series=[],
            top_discrepancies=[],
        )

    today = date.today()
    start_1y = _subtract_period(today, "1y")

    try:
        yahoo_res = repo.get_ohlcv(clean_symbol, "yahoo", start_1y, today)
    except ProviderUnavailableError:
        return SourceComparisonResponse(
            comparison_available=False,
            reason=(
                f"Comparaison indisponible : les données Yahoo Finance sont absentes "
                f"pour le symbole {clean_symbol}."
            ),
            meta=None,
            audit=None,
            series=[],
            top_discrepancies=[],
        )

    try:
        eodhd_res = repo.get_ohlcv(clean_symbol, "eodhd", start_1y, today)
    except ProviderUnavailableError:
        return SourceComparisonResponse(
            comparison_available=False,
            reason=(
                f"Comparaison indisponible : les données EODHD (ou snapshot local) sont "
                f"absentes pour le symbole {clean_symbol}."
            ),
            meta=None,
            audit=None,
            series=[],
            top_discrepancies=[],
        )

    comparison = compute_source_comparison(
        yahoo_res.df,
        eodhd_res.df,
        symbol=clean_symbol,
        yahoo_symbol=clean_symbol,
        eodhd_symbol=eodhd_symbol,
        yahoo_status=yahoo_res.data_status,
        eodhd_status=eodhd_res.data_status,
        window=window,
    )
    return SourceComparisonResponse(**comparison)
