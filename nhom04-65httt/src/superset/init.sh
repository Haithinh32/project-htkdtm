#!/bin/bash
# Khởi tạo Superset ở lần chạy đầu, sau đó chạy web server.
set -e

superset db upgrade
superset fab create-admin \
    --username "${SUPERSET_ADMIN_USERNAME}" \
    --firstname Admin --lastname Nhom4 \
    --email admin@localhost \
    --password "${SUPERSET_ADMIN_PASSWORD}" || true
superset init

exec gunicorn --bind 0.0.0.0:8088 --workers 2 --timeout 120 \
    "superset.app:create_app()"
