"""FastAPI application entrypoint for Volatility Desk."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_v1_router
from app.config import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the Volatility Desk FastAPI application."""
    active_settings = settings or get_settings()

    application = FastAPI(
        title="Volatility Desk API",
        description=(
            "API quantitative de suivi de la volatilité des actions européennes "
            "et d'audit multi-sources Yahoo Finance / EODHD."
        ),
        version="0.1.0",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
    )

    if settings is not None:
        application.dependency_overrides[get_settings] = lambda: active_settings

    application.include_router(api_v1_router, prefix="/api/v1")
    return application


app = create_app()
