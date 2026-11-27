"""Disk-cached market data repository with automatic Parquet snapshot fallback."""

import json
import os
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal

import pandas as pd

from app.config import TICKER_REGISTRY, Settings, get_settings
from app.providers.base import (
    MarketDataProvider,
    ProviderFetchResult,
    ProviderUnavailableError,
    normalize_ohlcv,
)
from app.providers.eodhd import EODHDProvider
from app.providers.yahoo import YahooFinanceProvider


def safe_symbol(symbol: str) -> str:
    """Convert a ticker symbol into a filesystem-safe uppercase stem."""
    return re.sub(r"[^A-Z0-9._-]", "_", symbol.strip().upper())


_SAFE_SYMBOL_REVERSE_MAP: dict[str, str] = {
    safe_symbol(sym): sym for sym in TICKER_REGISTRY
}


def _parse_iso_utc(raw: object) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _file_mtime_utc(path: Path) -> datetime:
    return datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)


def _atomic_write_parquet(df: pd.DataFrame, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        df.to_parquet(tmp_path, engine="pyarrow", index=True)
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def _atomic_write_json(payload: dict[str, object], target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        tmp_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


class MarketDataRepository:
    """Coordinates live provider fetches, disk Parquet TTL cache, and snapshot fallback."""

    def __init__(
        self,
        settings: Settings | None = None,
        yahoo_provider: MarketDataProvider | None = None,
        eodhd_provider: MarketDataProvider | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.providers: dict[str, MarketDataProvider] = {
            "yahoo": yahoo_provider or YahooFinanceProvider(),
            "eodhd": eodhd_provider or EODHDProvider(api_key=self.settings.eodhd_api_key),
        }

    def _cache_parquet_path(self, source: str, symbol: str) -> Path:
        return self.settings.cache_dir / source / f"{safe_symbol(symbol)}.parquet"

    def _cache_meta_path(self, source: str, symbol: str) -> Path:
        return self.settings.cache_dir / source / f"{safe_symbol(symbol)}.meta.json"

    def _snapshot_parquet_path(self, source: str, symbol: str) -> Path:
        return self.settings.snapshot_dir / source / f"{safe_symbol(symbol)}.parquet"

    def _manifest_path(self) -> Path:
        return self.settings.snapshot_dir / "manifest.json"

    def _read_json_safe(self, path: Path) -> dict[str, object]:
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _read_parquet_safe(self, path: Path) -> pd.DataFrame | None:
        if not path.exists():
            return None
        try:
            raw = pd.read_parquet(path, engine="pyarrow")
            normalized = normalize_ohlcv(raw)
        except Exception:
            return None
        return normalized if not normalized.empty else None

    def _ttl_hours(self, source: Literal["yahoo", "eodhd"]) -> int:
        if source == "yahoo":
            return self.settings.yahoo_cache_ttl_hours
        return self.settings.eodhd_cache_ttl_hours

    def _build_snapshot_notice(
        self,
        source: Literal["yahoo", "eodhd"],
        exc: ProviderUnavailableError,
        as_of_date: str,
    ) -> str:
        reason_map = {
            "missing_api_key": "clé API EODHD non configurée",
            "quota_exceeded": "quota EODHD atteint",
            "unsupported_symbol": "symbole non pris en charge par EODHD",
            "unauthorized": "clé API EODHD invalide",
        }
        reason_fr = reason_map.get(
            exc.reason or "",
            "fournisseur temporairement indisponible",
        )
        source_label = "Yahoo Finance" if source == "yahoo" else "EODHD"
        return (
            f"Mode snapshot actif ({source_label} — {reason_fr}) ; "
            f"données arrêtées au {as_of_date}."
        )

    def _try_fresh_cache(
        self,
        clean_symbol: str,
        source: Literal["yahoo", "eodhd"],
        fetch_start: date,
        end_date: date,
    ) -> ProviderFetchResult | None:
        cache_path = self._cache_parquet_path(source, clean_symbol)
        meta_path = self._cache_meta_path(source, clean_symbol)
        if not cache_path.exists() or not meta_path.exists():
            return None

        meta = self._read_json_safe(meta_path)
        fetched_at = _parse_iso_utc(meta.get("fetched_at"))
        if fetched_at is None:
            return None

        now_utc = datetime.now(UTC)
        if (now_utc - fetched_at) >= timedelta(hours=self._ttl_hours(source)):
            return None

        df = self._read_parquet_safe(cache_path)
        if df is None or df.empty:
            return None

        meta_start_raw = meta.get("start_date")
        meta_end_raw = meta.get("end_date")
        try:
            meta_start = (
                date.fromisoformat(str(meta_start_raw)) if meta_start_raw is not None else None
            )
            meta_end = (
                date.fromisoformat(str(meta_end_raw)) if meta_end_raw is not None else None
            )
        except ValueError:
            meta_start = None
            meta_end = None

        data_min = df.index.min().date()
        data_max = df.index.max().date()

        start_covered = (
            (meta_start is not None and meta_start <= fetch_start)
            or (data_min <= fetch_start + timedelta(days=5))
        )
        end_covered = (
            (meta_end is not None and meta_end >= end_date)
            or (data_max >= end_date - timedelta(days=5))
        )
        if not (start_covered and end_covered):
            return None

        sliced = df.loc[pd.Timestamp(fetch_start) : pd.Timestamp(end_date)]
        if sliced.empty:
            return None

        as_of_date = sliced.index.max().strftime("%Y-%m-%d")
        return ProviderFetchResult(
            df=sliced,
            source=source,
            data_status="cache",
            as_of_date=as_of_date,
            notice=None,
        )

    def _fallback_snapshot_or_stale(
        self,
        clean_symbol: str,
        source: Literal["yahoo", "eodhd"],
        fetch_start: date,
        end_date: date,
        exc: ProviderUnavailableError,
    ) -> ProviderFetchResult:
        candidates: list[tuple[pd.Timestamp, datetime, pd.DataFrame]] = []

        cache_path = self._cache_parquet_path(source, clean_symbol)
        cache_df = self._read_parquet_safe(cache_path)
        if cache_df is not None and not cache_df.empty:
            meta = self._read_json_safe(self._cache_meta_path(source, clean_symbol))
            cache_ts = _parse_iso_utc(meta.get("fetched_at")) or _file_mtime_utc(cache_path)
            sliced_cache = cache_df.loc[pd.Timestamp(fetch_start) : pd.Timestamp(end_date)]
            selected_cache = sliced_cache if not sliced_cache.empty else cache_df
            candidates.append((selected_cache.index.max(), cache_ts, selected_cache))

        snapshot_path = self._snapshot_parquet_path(source, clean_symbol)
        snapshot_df = self._read_parquet_safe(snapshot_path)
        if snapshot_df is not None and not snapshot_df.empty:
            manifest = self._read_json_safe(self._manifest_path())
            source_manifest = manifest.get(source)
            snap_ts: datetime | None = None
            if isinstance(source_manifest, dict):
                entry = source_manifest.get(clean_symbol)
                if isinstance(entry, dict):
                    snap_ts = _parse_iso_utc(entry.get("fetched_at"))
            if snap_ts is None:
                snap_ts = _parse_iso_utc(manifest.get("generated_at"))
            if snap_ts is None:
                snap_ts = _file_mtime_utc(snapshot_path)

            sliced_snap = snapshot_df.loc[pd.Timestamp(fetch_start) : pd.Timestamp(end_date)]
            selected_snap = sliced_snap if not sliced_snap.empty else snapshot_df
            candidates.append((selected_snap.index.max(), snap_ts, selected_snap))

        if not candidates:
            raise exc

        candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
        selected_df = candidates[0][2]
        as_of_date = selected_df.index.max().strftime("%Y-%m-%d")
        notice = self._build_snapshot_notice(source, exc, as_of_date)

        return ProviderFetchResult(
            df=selected_df,
            source=source,
            data_status="snapshot",
            as_of_date=as_of_date,
            notice=notice,
        )

    def get_ohlcv(
        self,
        symbol: str,
        source: Literal["yahoo", "eodhd"],
        start_date: date,
        end_date: date,
        warmup_days: int | None = None,
    ) -> ProviderFetchResult:
        """Fetch canonical OHLCV history with warm-up buffer, TTL cache, and snapshot fallback."""
        if source not in ("yahoo", "eodhd"):
            raise ValueError(f"Unsupported data source: {source}")
        clean_symbol = symbol.strip().upper()
        if not clean_symbol:
            raise ValueError("Ticker symbol must not be empty")
        if start_date > end_date:
            raise ValueError("start_date must be less than or equal to end_date")

        effective_warmup = (
            self.settings.warmup_calendar_days if warmup_days is None else warmup_days
        )
        fetch_start = start_date - timedelta(days=effective_warmup)

        cached = self._try_fresh_cache(clean_symbol, source, fetch_start, end_date)
        if cached is not None:
            return cached

        try:
            raw_live = self.providers[source].fetch_history(clean_symbol, fetch_start, end_date)
            live_df = normalize_ohlcv(raw_live)
            if live_df.empty:
                raise ProviderUnavailableError(
                    f"Provider {source} returned empty normalized data for {clean_symbol}",
                    source=source,
                    reason="empty_after_normalize",
                )
        except ProviderUnavailableError as exc:
            return self._fallback_snapshot_or_stale(
                clean_symbol,
                source,
                fetch_start,
                end_date,
                exc,
            )

        now_utc = datetime.now(UTC)
        cache_path = self._cache_parquet_path(source, clean_symbol)
        meta_path = self._cache_meta_path(source, clean_symbol)
        _atomic_write_parquet(live_df, cache_path)
        _atomic_write_json(
            {
                "symbol": clean_symbol,
                "source": source,
                "fetched_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "start_date": fetch_start.isoformat(),
                "end_date": end_date.isoformat(),
                "data_start": live_df.index.min().strftime("%Y-%m-%d"),
                "data_end": live_df.index.max().strftime("%Y-%m-%d"),
                "row_count": int(len(live_df)),
            },
            meta_path,
        )

        sliced = live_df.loc[pd.Timestamp(fetch_start) : pd.Timestamp(end_date)]
        selected = sliced if not sliced.empty else live_df
        as_of_date = selected.index.max().strftime("%Y-%m-%d")

        return ProviderFetchResult(
            df=selected,
            source=source,
            data_status="live",
            as_of_date=as_of_date,
            notice=None,
        )

    def _recover_symbol_from_stem(self, stem: str) -> str:
        return _SAFE_SYMBOL_REVERSE_MAP.get(stem, stem)

    def list_cached_tickers(self) -> list[str]:
        """Return sorted unique ticker symbols currently present in disk cache."""
        tickers: set[str] = set()
        for source in ("yahoo", "eodhd"):
            source_dir = self.settings.cache_dir / source
            if not source_dir.exists():
                continue
            for pq_file in source_dir.glob("*.parquet"):
                meta_file = pq_file.with_suffix(".meta.json")
                meta = self._read_json_safe(meta_file)
                sym = meta.get("symbol")
                if isinstance(sym, str) and sym.strip():
                    tickers.add(sym.strip().upper())
                else:
                    tickers.add(self._recover_symbol_from_stem(pq_file.stem))
        return sorted(tickers)

    def list_snapshot_tickers(self) -> dict[str, list[str]]:
        """Return available snapshot ticker symbols grouped by provider."""
        manifest = self._read_json_safe(self._manifest_path())
        result: dict[str, list[str]] = {"yahoo": [], "eodhd": []}

        for source in ("yahoo", "eodhd"):
            source_dir = self.settings.snapshot_dir / source
            if not source_dir.exists():
                continue

            stem_to_symbol: dict[str, str] = {}
            source_manifest = manifest.get(source)
            if isinstance(source_manifest, dict):
                for sym, entry in source_manifest.items():
                    if isinstance(sym, str):
                        if isinstance(entry, dict) and isinstance(entry.get("safe_symbol"), str):
                            stem_to_symbol[entry["safe_symbol"]] = sym
                        else:
                            stem_to_symbol[safe_symbol(sym)] = sym

            symbols: set[str] = set()
            for pq_file in source_dir.glob("*.parquet"):
                sym = stem_to_symbol.get(pq_file.stem) or self._recover_symbol_from_stem(
                    pq_file.stem
                )
                symbols.add(sym)
            result[source] = sorted(symbols)

        return result

    def latest_snapshot_at(self) -> str | None:
        """Return ISO-8601 UTC timestamp of the newest snapshot generation."""
        manifest = self._read_json_safe(self._manifest_path())
        generated_at = manifest.get("generated_at")
        parsed = _parse_iso_utc(generated_at)
        if parsed is not None:
            return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")

        newest_mtime: datetime | None = None
        for source in ("yahoo", "eodhd"):
            source_dir = self.settings.snapshot_dir / source
            if not source_dir.exists():
                continue
            for pq_file in source_dir.glob("*.parquet"):
                mtime = _file_mtime_utc(pq_file)
                if newest_mtime is None or mtime > newest_mtime:
                    newest_mtime = mtime

        if newest_mtime is None:
            return None
        return newest_mtime.strftime("%Y-%m-%dT%H:%M:%SZ")
