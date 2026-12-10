"""Phase 7 (Lộc): email cảnh báo cho quản trị viên.

- Nguồn bị chặn (403, 429, captcha): ops.crawl_run.status = 'blocked'
- Lượt thu thập lỗi:                  ops.crawl_run.status = 'failed'
- Tỉ lệ thiếu trường tăng bất thường: ops.quality_log, so lượt ETL mới với lượt trước
  của cùng nguồn + trường (tăng >= MISSING_JUMP và vượt MISSING_MIN)

Chỉ báo những dòng mới kể từ lần trước (mốc id trong ops.job_state), nên chạy
dày (vd 15 phút/lần) không bị gửi lặp. Gửi lỗi thì không dời mốc, lần sau gửi lại.

Scheduler gọi: `from jobs import alert; alert.run()`
Chạy tay:      python -m jobs.alert   (trong thư mục src/backend)
"""
from __future__ import annotations

import logging
import sys

from crm import db
from crm.settings import Settings, load_settings
from notify import mailer
from notify.mailer import esc

log = logging.getLogger(__name__)

MISSING_JUMP = 0.20      # tăng từ 20 điểm % trở lên
MISSING_MIN = 0.30       # và tỉ lệ thiếu mới >= 30%

CRAWL_SQL = """
SELECT run_id, source, started_at, finished_at, status, items_fetched, http_errors, last_http_code, error_message
FROM ops.crawl_run
WHERE run_id > %s AND run_id <= %s AND status IN ('blocked', 'failed')
ORDER BY run_id
"""

QUALITY_SQL = """
SELECT q.id, q.etl_run_at, q.source, q.field_name, q.n_total, q.n_missing, q.missing_rate,
       prev.missing_rate AS prev_rate
FROM ops.quality_log q
LEFT JOIN LATERAL (
    SELECT p.missing_rate FROM ops.quality_log p
    WHERE p.source = q.source AND p.field_name = q.field_name AND p.etl_run_at < q.etl_run_at
    ORDER BY p.etl_run_at DESC LIMIT 1
) prev ON TRUE
WHERE q.id > %(last)s AND q.id <= %(max)s
  AND q.missing_rate >= %(min)s
  AND q.missing_rate - coalesce(prev.missing_rate, 0) >= %(jump)s
ORDER BY q.id
"""


def pct(value) -> str:
    return "" if value is None else f"{float(value) * 100:.0f}%"


def render(crawl_rows: list[dict], quality_rows: list[dict]) -> str:
    sections = []
    if crawl_rows:
        sections.append("<h2>Lượt thu thập bị chặn / lỗi</h2>" + mailer.table(
            ["Nguồn", "Bắt đầu", "Trạng thái", "HTTP", "Số lỗi HTTP", "Chi tiết"],
            ([esc(r["source"]), esc(f"{r['started_at']:%d/%m %H:%M}"), esc(r["status"]),
              esc(r["last_http_code"]), esc(r["http_errors"]), esc(r["error_message"])] for r in crawl_rows),
            numeric={3, 4}))
        sections.append("<p>Crawler đã dừng nguồn bị chặn. Không vượt chặn; kiểm tra lại sau "
                        "hoặc giảm tần suất thu thập.</p>")
    if quality_rows:
        sections.append("<h2>Tỉ lệ thiếu trường tăng bất thường</h2>" + mailer.table(
            ["Nguồn", "Trường", "Lượt ETL", "Số bản ghi", "Thiếu", "Lượt trước"],
            ([esc(r["source"]), esc(r["field_name"]), esc(f"{r['etl_run_at']:%d/%m %H:%M}"),
              esc(r["n_total"]), pct(r["missing_rate"]), pct(r["prev_rate"])] for r in quality_rows),
            numeric={3, 4, 5}))
    return mailer.page("Cảnh báo hệ thống thu thập / ETL", sections)


def subject_for(crawl_rows: list[dict], quality_rows: list[dict]) -> str:
    blocked = sorted({r["source"] for r in crawl_rows if r["status"] == "blocked"})
    if blocked:
        return f"[HTKDTM] Cảnh báo: nguồn bị chặn ({', '.join(blocked)})"
    if crawl_rows:
        return f"[HTKDTM] Cảnh báo: {len(crawl_rows)} lượt thu thập lỗi"
    return f"[HTKDTM] Cảnh báo: {len(quality_rows)} trường dữ liệu thiếu bất thường"


def run(settings: Settings | None = None) -> int:
    settings = settings or load_settings()
    with db.connect(settings.dsn) as conn:
        last_run = int(db.get_state(conn, "alert_crawl_run") or 0)
        last_q = int(db.get_state(conn, "alert_quality_log") or 0)
        # Mốc dừng ngay trước lượt còn đang chạy sớm nhất (lượt đó có thể kết thúc là 'blocked')
        max_run = db.fetch_one(conn, """
            SELECT coalesce((SELECT min(run_id) - 1 FROM ops.crawl_run WHERE status = 'running' AND run_id > %s),
                            (SELECT max(run_id) FROM ops.crawl_run), 0) AS m
        """, (last_run,))["m"]
        crawl_rows = db.fetch_all(conn, CRAWL_SQL, (last_run, max_run))
        max_q = db.fetch_one(conn, "SELECT coalesce(max(id), 0) AS m FROM ops.quality_log")["m"]
        quality_rows = db.fetch_all(conn, QUALITY_SQL, {"last": last_q, "max": max_q, "min": MISSING_MIN, "jump": MISSING_JUMP})

        if crawl_rows or quality_rows:
            mailer.send(settings, settings.alert_email_to, subject_for(crawl_rows, quality_rows),
                        render(crawl_rows, quality_rows))
        db.set_state(conn, "alert_crawl_run", str(max(last_run, max_run)))
        db.set_state(conn, "alert_quality_log", str(max(last_q, max_q)))
    n = len(crawl_rows) + len(quality_rows)
    log.info("alert: %s cảnh báo", n)
    return n


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(f"{run()} cảnh báo")
