"""Ghi dữ liệu thô vào schema raw và nhật ký lượt chạy vào ops.crawl_run.

Dùng chung cho mọi crawler. Nguyên tắc:
- Chỉ ghi phiên bản mới khi nội dung đổi (payload_hash).
- Mỗi lần thấy tin thì cập nhật raw.listing_seen.
- Gặp 403/429/captcha thì dừng nguồn, ghi status = 'blocked'.
"""
import hashlib
import json

from psycopg.types.json import Jsonb

BLOCK_STATUS_CODES = {403, 429}
BLOCK_MARKERS = ("captcha", "cf-challenge", "just a moment...", "attention required")


class BlockedError(Exception):
    """Nguồn chặn truy cập; crawler phải dừng nguồn này ngay."""

    def __init__(self, http_code: int | None, reason: str = ""):
        self.http_code = http_code
        super().__init__(f"Bị chặn (HTTP {http_code}) {reason}".strip())


def check_blocked(status_code: int, body: str = "") -> None:
    if status_code in BLOCK_STATUS_CODES:
        raise BlockedError(status_code)
    head = body[:5000].lower()
    for marker in BLOCK_MARKERS:
        if marker in head:
            raise BlockedError(status_code, f"phát hiện '{marker}'")


def payload_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def is_known(conn, source: str, source_id: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM raw.listing_seen WHERE source = %s AND source_id = %s",
        (source, source_id),
    ).fetchone()
    return row is not None


def save_listing(conn, run_id, source, source_id, payload, url=None, html=None) -> bool:
    """Lưu tin; trả về True nếu là tin/phiên bản mới."""
    conn.execute(
        """
        INSERT INTO raw.listing_seen (source, source_id) VALUES (%s, %s)
        ON CONFLICT (source, source_id) DO UPDATE SET last_seen_at = now()
        """,
        (source, source_id),
    )
    row = conn.execute(
        """
        INSERT INTO raw.listing_raw (source, source_id, url, payload, html, payload_hash, run_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (source, source_id, payload_hash) DO NOTHING
        RETURNING raw_id
        """,
        (source, str(source_id), url, Jsonb(payload), html, payload_hash(payload), run_id),
    ).fetchone()
    return row is not None


def save_poster(conn, run_id, source, source_poster_id, payload) -> bool:
    row = conn.execute(
        """
        INSERT INTO raw.poster_raw (source, source_poster_id, payload, payload_hash, run_id)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (source, source_poster_id, payload_hash) DO NOTHING
        RETURNING raw_id
        """,
        (source, str(source_poster_id), Jsonb(payload), payload_hash(payload), run_id),
    ).fetchone()
    return row is not None


class CrawlRun:
    """Ghi một dòng ops.crawl_run cho mỗi lượt chạy.

    with CrawlRun(conn, "chotot") as run:
        run.fetched += 1; run.new += 1
    Kết thúc: success; BlockedError -> blocked (không ném lại); lỗi khác -> failed.
    """

    def __init__(self, conn, source: str):
        self.conn = conn
        self.source = source
        self.fetched = 0
        self.new = 0
        self.http_errors = 0
        self.run_id = None

    def __enter__(self):
        # Lượt trước của cùng nguồn bị ngắt (tắt máy, kill tiến trình) thì vẫn kẹt 'running'.
        # jobs.alert dừng mốc trước lượt 'running' sớm nhất, nên phải đóng lại để không chặn cảnh báo.
        self.conn.execute(
            """
            UPDATE ops.crawl_run
            SET status = 'failed', finished_at = now(),
                error_message = 'Lượt chạy bị ngắt giữa chừng (tiến trình dừng trước khi kết thúc)'
            WHERE source = %s AND status = 'running'
            """,
            (self.source,),
        )
        self.run_id = self.conn.execute(
            "INSERT INTO ops.crawl_run (source) VALUES (%s) RETURNING run_id", (self.source,)
        ).fetchone()["run_id"]
        self.conn.commit()
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            status, code, msg = "success", None, None
        elif issubclass(exc_type, BlockedError):
            status, code, msg = "blocked", exc.http_code, str(exc)
        else:
            status, code, msg = "failed", None, f"{exc_type.__name__}: {exc}"
        if exc_type is not None:
            # Giữ lại các bản ghi đã lưu trước khi lỗi; nếu giao dịch hỏng thì bỏ
            try:
                self.conn.commit()
            except Exception:
                self.conn.rollback()
        self.conn.execute(
            """
            UPDATE ops.crawl_run
            SET finished_at = now(), status = %s, items_fetched = %s, items_new = %s,
                http_errors = %s, last_http_code = %s, error_message = %s
            WHERE run_id = %s
            """,
            (status, self.fetched, self.new, self.http_errors, code, msg, self.run_id),
        )
        self.conn.commit()
        print(f"[{self.source}] run {self.run_id}: {status}, {self.fetched} tin, {self.new} mới")
        return exc_type is not None and issubclass(exc_type, BlockedError)
