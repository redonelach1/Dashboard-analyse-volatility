FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_HTTP_TIMEOUT=300 \
    UV_CONCURRENT_DOWNLOADS=2 \
    PATH="/app/.venv/bin:$PATH"



COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project


# Copy application source, scripts, and committed Parquet snapshots
COPY app ./app
COPY scripts ./scripts
COPY data/snapshots ./data/snapshots

RUN mkdir -p /app/data/cache/yahoo /app/data/cache/eodhd

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health', timeout=3)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
