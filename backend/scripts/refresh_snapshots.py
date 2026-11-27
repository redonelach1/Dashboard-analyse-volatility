"""Quota-safe CLI script to populate offline Parquet snapshots for all registry tickers."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import TICKER_REGISTRY, get_settings  # noqa: E402
from app.providers.base import ProviderUnavailableError, normalize_ohlcv  # noqa: E402
from app.providers.eodhd import EODHDProvider  # noqa: E402
from app.providers.repository import (  # noqa: E402
    _atomic_write_json,
    _atomic_write_parquet,
    _file_mtime_utc,
    _parse_iso_utc,
    safe_symbol,
)
from app.providers.yahoo import YahooFinanceProvider  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Populate offline Yahoo Finance and EODHD Parquet snapshots."
    )
    parser.add_argument(
        "--source",
        choices=("all", "yahoo", "eodhd"),
        default="all",
        help="Provider source to refresh (default: all).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Bypass the 24h freshness skip and re-fetch snapshots.",
    )
    parser.add_argument(
        "--tickers",
        nargs="+",
        default=None,
        help="Optional subset of ticker symbols (defaults to all TICKER_REGISTRY keys).",
    )
    parser.add_argument(
        "--yahoo-years",
        type=int,
        default=6,
        help="Number of years of Yahoo Finance history to fetch (default: 6).",
    )
    parser.add_argument(
        "--eodhd-days",
        type=int,
        default=365,
        help="Number of calendar days of EODHD history to fetch (default: 365).",
    )
    return parser.parse_args(argv)


def _load_manifest(manifest_path: Path) -> dict[str, object]:
    if not manifest_path.exists():
        return {"yahoo": {}, "eodhd": {}}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"yahoo": {}, "eodhd": {}}
    if not isinstance(data, dict):
        return {"yahoo": {}, "eodhd": {}}
    data.setdefault("yahoo", {})
    data.setdefault("eodhd", {})
    return data


def _is_fresh_snapshot(
    snapshot_path: Path,
    manifest_entry: object,
    now_utc: datetime,
) -> bool:
    if not snapshot_path.exists() or snapshot_path.stat().st_size == 0:
        return False
    ts: datetime | None = None
    if isinstance(manifest_entry, dict):
        ts = _parse_iso_utc(manifest_entry.get("fetched_at"))
    if ts is None:
        ts = _file_mtime_utc(snapshot_path)
    return (now_utc - ts) < timedelta(hours=24)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    settings = get_settings()

    symbols = (
        [sym.strip().upper() for sym in args.tickers if sym.strip()]
        if args.tickers
        else list(TICKER_REGISTRY.keys())
    )
    sources = ["yahoo", "eodhd"] if args.source == "all" else [args.source]

    manifest_path = settings.snapshot_dir / "manifest.json"
    manifest = _load_manifest(manifest_path)

    today = date.today()
    now_utc = datetime.now(UTC)
    yahoo_start = today - timedelta(days=args.yahoo_years * 365 + 10)
    eodhd_start = today - timedelta(days=args.eodhd_days)

    yahoo_provider = YahooFinanceProvider()
    eodhd_provider = EODHDProvider(api_key=settings.eodhd_api_key)

    any_updated = False
    failures: list[str] = []

    for source in sources:
        if source == "eodhd" and not settings.is_eodhd_configured:
            print("[eodhd] Skipping: EODHD_API_KEY is not configured.")
            continue

        source_manifest = manifest.setdefault(source, {})
        if not isinstance(source_manifest, dict):
            source_manifest = {}
            manifest[source] = source_manifest

        for symbol in symbols:
            safe_sym = safe_symbol(symbol)
            snap_path = settings.snapshot_dir / source / f"{safe_sym}.parquet"
            existing_entry = source_manifest.get(symbol)

            if not args.force and _is_fresh_snapshot(snap_path, existing_entry, now_utc):
                print(f"[{source}] {symbol}: fresh (<24h), skipping.")
                continue

            try:
                if source == "yahoo":
                    raw_df = yahoo_provider.fetch_history(symbol, yahoo_start, today)
                else:
                    raw_df = eodhd_provider.fetch_history(symbol, eodhd_start, today)

                df = normalize_ohlcv(raw_df)
                if df.empty:
                    raise ProviderUnavailableError(
                        f"Empty normalized DataFrame for {symbol}",
                        source=source,
                        reason="empty_after_normalize",
                    )

                _atomic_write_parquet(df, snap_path)
                readback = pd.read_parquet(snap_path, engine="pyarrow")
                if readback.empty:
                    raise RuntimeError(f"Parquet read-back empty for {snap_path}")

                fetched_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                data_start = df.index.min().strftime("%Y-%m-%d")
                data_end = df.index.max().strftime("%Y-%m-%d")
                source_manifest[symbol] = {
                    "symbol": symbol,
                    "safe_symbol": safe_sym,
                    "file": f"{source}/{safe_sym}.parquet",
                    "fetched_at": fetched_iso,
                    "data_start": data_start,
                    "data_end": data_end,
                    "row_count": int(len(df)),
                }
                any_updated = True
                print(
                    f"[{source}] {symbol}: saved {len(df)} rows "
                    f"({data_start} -> {data_end}) to {snap_path.name}."
                )

            except ProviderUnavailableError as exc:
                msg = f"[{source}] {symbol}: failed ({exc.reason or 'unavailable'}): {exc}"
                print(msg, file=sys.stderr)
                failures.append(msg)
                if source == "eodhd" and exc.reason in (
                    "quota_exceeded",
                    "unauthorized",
                    "missing_api_key",
                ):
                    print(
                        "[eodhd] Stopping remaining EODHD fetches to protect API quota.",
                        file=sys.stderr,
                    )
                    break
            except Exception as exc:
                msg = f"[{source}] {symbol}: unexpected error: {exc}"
                print(msg, file=sys.stderr)
                failures.append(msg)

    if any_updated or not manifest_path.exists():
        manifest["generated_at"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        _atomic_write_json(manifest, manifest_path)
        print(f"Updated manifest at {manifest_path}")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(os.sys.argv[1:]))
