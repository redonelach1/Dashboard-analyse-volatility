"""Application settings, ticker registry, and European EODHD symbol mapping."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_DIR = Path(__file__).resolve().parent
BACKEND_DIR = APP_DIR.parent
REPO_ROOT = BACKEND_DIR.parent

EUROPEAN_EODHD_SUFFIX_MAP: dict[str, str] = {
    ".DE": ".XETRA",
    ".PA": ".PA",
    ".AS": ".AS",
    ".MC": ".MC",
    ".MI": ".MI",
    ".L": ".LSE",
    ".SW": ".SW",
}


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables and root/backend .env."""

    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    eodhd_api_key: str | None = None
    backend_cors_origins: str = "http://localhost:3000"
    cache_dir: Path = Field(default_factory=lambda: BACKEND_DIR / "data" / "cache")
    snapshot_dir: Path = Field(default_factory=lambda: BACKEND_DIR / "data" / "snapshots")
    yahoo_cache_ttl_hours: int = 12
    eodhd_cache_ttl_hours: int = 24
    warmup_calendar_days: int = 400

    @field_validator("eodhd_api_key", mode="before")
    @classmethod
    def _normalize_eodhd_api_key(cls, value: object) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return str(value).strip() or None

    @property
    def is_eodhd_configured(self) -> bool:
        return bool(self.eodhd_api_key)

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [item.strip() for item in self.backend_cors_origins.split(",") if item.strip()]
        return origins or ["http://localhost:3000"]


@dataclass(frozen=True)
class TickerMetadata:
    """Metadata describing a pre-configured equity or benchmark instrument."""

    symbol: str
    eodhd_symbol: str | None
    name: str
    sector: str
    currency: str
    kind: Literal["equity", "benchmark"]
    is_default: bool = False


TICKER_REGISTRY: dict[str, TickerMetadata] = {
    "S92.DE": TickerMetadata(
        symbol="S92.DE",
        eodhd_symbol="S92.XETRA",
        name="SMA Solar Technology",
        sector="Renewable Energy",
        currency="EUR",
        kind="equity",
        is_default=True,
    ),
    "ENR.DE": TickerMetadata(
        symbol="ENR.DE",
        eodhd_symbol="ENR.XETRA",
        name="Siemens Energy",
        sector="Energy Technology",
        currency="EUR",
        kind="equity",
        is_default=True,
    ),
    "SU.PA": TickerMetadata(
        symbol="SU.PA",
        eodhd_symbol="SU.PA",
        name="Schneider Electric",
        sector="Industrials",
        currency="EUR",
        kind="equity",
        is_default=False,
    ),
    "SAP.DE": TickerMetadata(
        symbol="SAP.DE",
        eodhd_symbol="SAP.XETRA",
        name="SAP SE",
        sector="Technology",
        currency="EUR",
        kind="equity",
        is_default=False,
    ),
    "TTE.PA": TickerMetadata(
        symbol="TTE.PA",
        eodhd_symbol="TTE.PA",
        name="TotalEnergies",
        sector="Energy",
        currency="EUR",
        kind="equity",
        is_default=False,
    ),
    "^STOXX50E": TickerMetadata(
        symbol="^STOXX50E",
        eodhd_symbol="STOXX50E.INDX",
        name="EURO STOXX 50",
        sector="European Index",
        currency="EUR",
        kind="benchmark",
        is_default=True,
    ),
    "^GDAXI": TickerMetadata(
        symbol="^GDAXI",
        eodhd_symbol="GDAXI.INDX",
        name="DAX",
        sector="German Index",
        currency="EUR",
        kind="benchmark",
        is_default=False,
    ),
}


def get_ticker_metadata(symbol: str) -> TickerMetadata | None:
    """Return registry metadata for a Yahoo symbol, or None if custom/unknown."""
    return TICKER_REGISTRY.get(symbol.strip().upper())


def map_yahoo_to_eodhd(symbol: str) -> str | None:
    """Map a Yahoo Finance symbol to its EODHD equivalent, or None if unsupported."""
    normalized = symbol.strip().upper()
    if not normalized:
        return None
    if normalized in TICKER_REGISTRY:
        return TICKER_REGISTRY[normalized].eodhd_symbol
    if normalized.startswith("^"):
        return None
    base, dot, suffix = normalized.rpartition(".")
    if not dot or not base:
        return None
    mapped_suffix = EUROPEAN_EODHD_SUFFIX_MAP.get(f".{suffix}")
    if mapped_suffix is None:
        return None
    return f"{base}{mapped_suffix}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
