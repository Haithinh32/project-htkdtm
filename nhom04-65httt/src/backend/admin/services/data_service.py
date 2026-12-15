"""Nhật ký thu thập (ops.crawl_run) và chất lượng dữ liệu (ops.quality_log)."""
from __future__ import annotations

from admin import db
from admin.schemas.data import CrawlRunListOut, CrawlRunOut, QualityListOut, QualityOut

LATEST_QUALITY_SQL = """
WITH latest AS (   -- lượt ETL gần nhất có dữ liệu của mỗi nguồn (bỏ lượt không có bản ghi mới)
    SELECT source, max(etl_run_at) AS at FROM ops.quality_log
    WHERE field_name = '*' AND n_total > 0 GROUP BY source
)
SELECT q.source, q.field_name, q.etl_run_at, q.n_total, q.n_missing, q.n_invalid, q.missing_rate,
       prev.missing_rate AS prev_missing_rate
FROM ops.quality_log q
JOIN latest l ON l.source = q.source AND l.at = q.etl_run_at
LEFT JOIN LATERAL (
    SELECT p.missing_rate FROM ops.quality_log p
    WHERE p.source = q.source AND p.field_name = q.field_name AND p.etl_run_at < q.etl_run_at
    ORDER BY p.etl_run_at DESC LIMIT 1
) prev ON TRUE
ORDER BY q.source, q.field_name
"""


async def list_crawl_runs(limit: int, offset: int) -> CrawlRunListOut:
    rows = await db.fetch_all(
        "SELECT run_id, source, started_at, finished_at, status, items_fetched, items_new, http_errors, "
        "last_http_code, error_message FROM ops.crawl_run ORDER BY run_id DESC LIMIT %s OFFSET %s",
        (limit, offset))
    total = await db.fetch_one("SELECT count(*) AS n FROM ops.crawl_run")
    return CrawlRunListOut(items=[CrawlRunOut(**r) for r in rows], total=total["n"])


async def latest_quality() -> QualityListOut:
    rows = await db.fetch_all(LATEST_QUALITY_SQL)
    return QualityListOut(items=[QualityOut(**r) for r in rows], total=len(rows))
