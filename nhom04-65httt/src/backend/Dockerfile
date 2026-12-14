# Backend (crawler, ETL, CRM jobs) chay bang scheduler.py - phase 7
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PIP_NO_CACHE_DIR=1 \
    TZ=Asia/Ho_Chi_Minh

# Giu cau truc repo: config.py doc .env o /app, ban luu du lieu o /app/src/database/data
WORKDIR /app/src/backend

COPY requirements.txt .
RUN python -m pip install -r requirements.txt

RUN useradd --create-home --uid 10002 htkdtm
COPY --chown=htkdtm:htkdtm . .
USER htkdtm

CMD ["python", "scheduler.py"]
