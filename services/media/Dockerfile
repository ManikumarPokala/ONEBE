# syntax=docker/dockerfile:1
# ONEBE media worker image (Manim CE, FFmpeg CLI, python-pptx, ReportLab).
# Build context: repository root (.). Zero TTS model weights are baked into the image (B-007).
FROM ghcr.io/astral-sh/uv:0.11.26 AS uv

FROM python:3.12-slim AS build
COPY --from=uv /uv /bin/uv
RUN apt-get update && apt-get install --yes --no-install-recommends \
    gcc \
    libcairo2-dev \
    libpango1.0-dev \
    pkg-config \
  && rm -rf /var/lib/apt/lists/*
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON_DOWNLOADS=never
WORKDIR /src
COPY services/media/pyproject.toml services/media/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY services/media/src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim AS runtime
RUN apt-get update && apt-get install --yes --no-install-recommends \
    espeak-ng \
    ffmpeg \
    fontconfig \
    libcairo2 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
  && rm -rf /var/lib/apt/lists/* \
  && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin onebe
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY design ./design
COPY contracts/schemas ./contracts/schemas
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ONEBE_REPO_ROOT=/app \
    ONEBE_MEDIA_CACHE=/tmp/onebe-media-cache
USER onebe
CMD ["python", "-c", "import onebe_media.theme as t; t.load_theme(); print('onebe-media ready')"]
