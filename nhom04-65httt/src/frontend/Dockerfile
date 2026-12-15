# Cong quan tri: build giao dien React roi chay backend FastAPI (src/backend/admin) phuc vu ca hai.
# Build context la thu muc src/ (can ca backend va frontend), xem docker-compose.yml service admin.

FROM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PIP_NO_CACHE_DIR=1 \
    TZ=Asia/Ho_Chi_Minh

# Giu cau truc repo: config.py doc .env o /app, file SQL va ban luu du lieu o /app/src/database (mount)
WORKDIR /app/src/backend
COPY backend/requirements.txt .
RUN python -m pip install -r requirements.txt

RUN useradd --create-home --uid 10002 htkdtm
COPY --chown=htkdtm:htkdtm backend/ .
COPY --from=ui --chown=htkdtm:htkdtm /ui/dist /app/src/frontend/dist
USER htkdtm

EXPOSE 8090
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8090/api/health', timeout=3).close()"]
CMD ["python", "-m", "admin"]
