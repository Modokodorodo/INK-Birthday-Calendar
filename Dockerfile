# syntax=docker/dockerfile:1

# ---- 1. Build the web interface ------------------------------------------
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- 2. Runtime: FastAPI + headless Chromium -----------------------------
FROM python:3.12-slim-bookworm AS app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    INK_DATA_DIR=/data \
    INK_FRONTEND_DIST=/app/frontend/dist

WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt \
 && python -m playwright install --with-deps chromium-headless-shell \
 && rm -rf /var/lib/apt/lists/*

COPY backend/ ./
COPY --from=web /web/dist /app/frontend/dist

RUN useradd --create-home --uid 1000 ink \
 && mkdir -p /data && chown ink:ink /data
USER ink
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=60s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]

# ---- 3. Home Assistant add-on (built by .github/workflows/addon.yml) --------
# Supervisor mounts /data owned by root, so the add-on runs as root inside its
# container. Chromium stops sooner when idle to keep the add-on's memory low.
FROM app AS addon
USER root
ENV INK_BROWSER_IDLE_SECONDS=60 \
    MALLOC_ARENA_MAX=2
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--no-access-log", "--timeout-graceful-shutdown", "5"]
