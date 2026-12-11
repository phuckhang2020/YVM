# YVM image: web app + API + download worker in one image.
#   docker compose up -d --build

# ---- 1. Build the web app -------------------------------------------------
FROM node:22-bookworm-slim AS web
WORKDIR /src/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY docs/openapi.json /src/docs/openapi.json
COPY web/ ./
RUN npm run build

# ---- 2. Deno (JavaScript runtime that yt-dlp needs for YouTube) -----------
FROM denoland/deno:bin AS deno

# ---- 3. Runtime ------------------------------------------------------------
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    YVM_DATA_DIR=/data \
    YVM_DB_DIR=/db \
    YVM_MEDIA_DIR=/media \
    YVM_WEB_DIR=/app/web/dist

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=deno /deno /usr/local/bin/deno

WORKDIR /app/backend
COPY backend/pyproject.toml backend/alembic.ini ./
COPY backend/app ./app
COPY backend/alembic ./alembic
RUN pip install -e . && pip install --upgrade "yt-dlp[default]"

COPY --from=web /src/web/dist /app/web/dist

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/v1/health', timeout=4)" || exit 1

ENTRYPOINT ["python", "-m", "app.run"]
CMD ["api"]
