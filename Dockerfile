# syntax=docker/dockerfile:1
# Two stages: build the virtual environment with uv, then copy only it into a slim runtime
# that runs as a non-root user. The image carries the optional `local` extra (fastembed) so
# the demo answers with the bilingual models and no API key; the model files download on
# first start into FASTEMBED_CACHE_PATH, which should be a volume (about 1 GB).
#
# Build:  docker build -t navigator:dev .
# Run:    docker run --rm -p 7860:7860 -e NAVIGATOR_DATABASE_URL=... navigator:dev

FROM python:3.12-slim-bookworm AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0
WORKDIR /app

# Dependencies first, so this layer is cached until pyproject.toml or uv.lock change.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project --extra local

# Then the project itself, installed non-editable so the runtime stage needs no source tree.
COPY src ./src
COPY README.md LICENSE ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable --extra local


FROM python:3.12-slim-bookworm AS runtime
RUN groupadd --system app \
    && useradd --system --gid app --create-home --home-dir /home/app app
WORKDIR /app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --chown=app:app sources ./sources
COPY --chown=app:app rules ./rules

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    FASTEMBED_CACHE_PATH=/home/app/.cache/fastembed \
    NAVIGATOR_STORE=postgres \
    NAVIGATOR_EMBEDDER=local \
    NAVIGATOR_RERANKER=cosine

USER app
# 7860 is the port Hugging Face Spaces expects; any other host just maps it.
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s --start-period=180s --retries=3 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:7860/healthz', timeout=3).status == 200 else 1)"]
CMD ["navigator", "serve", "--host", "0.0.0.0", "--port", "7860"]
