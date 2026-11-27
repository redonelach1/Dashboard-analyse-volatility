"""Pytest fixtures and fail-fast readiness / quota guards for Volatility Desk E2E suite."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlparse

import httpx
import pytest
from playwright.sync_api import Browser, Page, Route, sync_playwright

if TYPE_CHECKING:
    from playwright.sync_api import ConsoleMessage, Request, Response

FORBIDDEN_EXTERNAL_DOMAINS = ("eodhd.com", "finance.yahoo.com")
REGISTRY_SYMBOLS_UPPER = (
    "S92.DE",
    "ENR.DE",
    "SU.PA",
    "SAP.DE",
    "TTE.PA",
    "^STOXX50E",
    "^GDAXI",
)

WINDOWS_EDGE_PATHS = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
)

WINDOWS_CHROME_PATHS = (
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
)


def _detect_browser_channel() -> str | None:
    env_channel = os.getenv("E2E_BROWSER_CHANNEL", "").strip()
    if env_channel:
        return env_channel
    for path in WINDOWS_EDGE_PATHS:
        if path.exists():
            return "msedge"
    for path in WINDOWS_CHROME_PATHS:
        if path.exists():
            return "chrome"
    return None


@pytest.fixture(scope="session")
def backend_url() -> str:
    return os.getenv("E2E_BACKEND_URL", "http://localhost:8000").rstrip("/")


@pytest.fixture(scope="session")
def frontend_url() -> str:
    return os.getenv("E2E_FRONTEND_URL", "http://localhost:3000").rstrip("/")


@pytest.fixture(scope="session")
def browser_channel() -> str | None:
    return _detect_browser_channel()


@pytest.fixture(scope="session", autouse=True)
def verify_backend_ready(backend_url: str) -> None:
    """Fail immediately if the backend API is unreachable or unhealthy."""
    health_url = f"{backend_url}/api/v1/health"
    try:
        resp = httpx.get(health_url, timeout=5.0)
    except httpx.HTTPError as exc:
        pytest.fail(
            f"Backend E2E indisponible sur {health_url}: {exc}. "
            "Démarrez le backend FastAPI ou configurez E2E_BACKEND_URL."
        )

    if resp.status_code != 200:
        pytest.fail(
            f"Backend healthcheck HTTP {resp.status_code} sur {health_url}: {resp.text[:300]}"
        )

    try:
        payload = resp.json()
    except ValueError as exc:
        pytest.fail(f"Réponse JSON invalide sur {health_url}: {exc}")

    if payload.get("status") != "ok":
        pytest.fail(f"Statut santé backend inattendu sur {health_url}: {payload!r}")


@pytest.fixture(scope="session")
def api_client(backend_url: str) -> Iterator[httpx.Client]:
    """HTTPX client bound to the target backend base URL."""
    with httpx.Client(base_url=backend_url, timeout=30.0) as client:
        yield client


@pytest.fixture(scope="session")
def browser(frontend_url: str, browser_channel: str | None) -> Iterator[Browser]:
    """Verify frontend readiness before launching headless Playwright Chromium/Edge/Chrome."""
    root_url = f"{frontend_url}/"
    try:
        resp = httpx.get(root_url, timeout=10.0, follow_redirects=True)
    except httpx.HTTPError as exc:
        pytest.fail(
            f"Frontend E2E indisponible sur {root_url}: {exc}. "
            "Démarrez Next.js ou configurez E2E_FRONTEND_URL."
        )

    if resp.status_code >= 400:
        pytest.fail(
            f"Frontend a retourné HTTP {resp.status_code} sur {root_url}. "
            "La suite UI ne peut pas démarrer."
        )

    with sync_playwright() as p:
        launch_kwargs: dict[str, object] = {"headless": True}
        if browser_channel:
            launch_kwargs["channel"] = browser_channel
        pw_browser = p.chromium.launch(**launch_kwargs)
        try:
            yield pw_browser
        finally:
            pw_browser.close()


@pytest.fixture(scope="function")
def page(browser: Browser, request: pytest.FixtureRequest) -> Iterator[Page]:
    """Isolated 1440x900 browser context with console, pageerror, 5xx, and quota monitors."""
    allow_http_errors = request.node.get_closest_marker("allow_http_errors") is not None
    allow_external_503 = request.node.get_closest_marker("allow_external_503") is not None

    context = browser.new_context(viewport={"width": 1440, "height": 900}, locale="fr-FR")
    context.set_default_timeout(15000)
    pw_page = context.new_page()

    console_errors: list[str] = []
    hydration_warnings: list[str] = []
    page_errors: list[str] = []
    server_5xx: list[str] = []
    forbidden_requests: list[str] = []

    def _is_allowed_external_503(url: str, status: int) -> bool:
        if not allow_external_503 or status != 503:
            return False
        path = urlparse(url).path
        marker = "/api/v1/volatility/"
        idx = path.lower().find(marker)
        if idx == -1:
            return False
        raw_after = path[idx + len(marker) :]
        symbol = unquote(raw_after).split("/", 1)[0].strip().upper()
        return bool(symbol) and symbol not in REGISTRY_SYMBOLS_UPPER

    def _on_console(msg: ConsoleMessage) -> None:
        text = msg.text
        lower = text.lower()
        if "hydration" in lower and msg.type in {"error", "warning"}:
            hydration_warnings.append(f"[{msg.type}] {text}")
        if msg.type == "error":
            if allow_http_errors and (
                "failed to load resource" in lower
                or "status of 404" in lower
                or "status of 422" in lower
            ):
                return
            if allow_external_503 and "status of 503" in lower:
                return
            console_errors.append(text)

    def _on_pageerror(exc: Exception) -> None:
        page_errors.append(repr(exc))

    def _on_response(resp: Response) -> None:
        if resp.status >= 500:
            if _is_allowed_external_503(resp.url, resp.status):
                return
            server_5xx.append(f"{resp.status} {resp.url}")

    def _on_request(req: Request) -> None:
        url_lower = req.url.lower()
        if any(domain in url_lower for domain in FORBIDDEN_EXTERNAL_DOMAINS):
            forbidden_requests.append(req.url)

    def _block_forbidden_external(route: Route) -> None:
        url_lower = route.request.url.lower()
        if any(domain in url_lower for domain in FORBIDDEN_EXTERNAL_DOMAINS):
            forbidden_requests.append(route.request.url)
            route.abort()
            return
        route.continue_()

    pw_page.on("console", _on_console)
    pw_page.on("pageerror", _on_pageerror)
    pw_page.on("response", _on_response)
    pw_page.on("request", _on_request)
    pw_page.route("**/*", _block_forbidden_external)

    try:
        yield pw_page
    finally:
        pw_page.close()
        context.close()

        failures: list[str] = []
        if forbidden_requests:
            failures.append(
                f"Requête(s) externe(s) interdite(s) vers EODHD/Yahoo depuis le navigateur: "
                f"{forbidden_requests}"
            )
        if server_5xx and not allow_http_errors:
            failures.append(f"Réponse(s) HTTP >= 500 détectée(s): {server_5xx}")
        if server_5xx and allow_http_errors:
            # Even negative 404 tests must never trigger HTTP 5xx
            failures.append(f"Erreur serveur HTTP >= 500 inattendue: {server_5xx}")
        if page_errors:
            failures.append(f"Exception(s) JS non interceptée(s): {page_errors}")
        if hydration_warnings:
            failures.append(f"Avertissement(s) d'hydratation React/Next.js: {hydration_warnings}")
        if console_errors:
            failures.append(f"Erreur(s) console navigateur: {console_errors}")

        if failures:
            pytest.fail(" | ".join(failures))
