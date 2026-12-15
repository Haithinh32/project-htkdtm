# Superset 6 có nền bản đồ OpenStreetMap cho deck.gl (DECKGL_BASE_MAP), không cần khóa Mapbox
FROM apache/superset:6.1.0

USER root
# Image 6.x chạy trong virtualenv /app/.venv (quản lý bằng uv)
RUN uv pip install --python /app/.venv/bin/python --no-cache psycopg2-binary==2.9.10
COPY superset_config.py /app/pythonpath/superset_config.py
COPY --chmod=755 init.sh /app/init.sh
USER superset

CMD ["/app/init.sh"]
