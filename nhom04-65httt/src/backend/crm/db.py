"""Truy cập PostgreSQL (psycopg 3) cho phần CRM / BI / email."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row


@contextmanager
def connect(dsn: str) -> Iterator[psycopg.Connection]:
    # prepare_threshold=None: an toàn khi đi qua PgBouncer / pooler
    conn = psycopg.connect(dsn, row_factory=dict_row, prepare_threshold=None)
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_all(conn: psycopg.Connection, sql: str, params: Any = None) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def fetch_one(conn: psycopg.Connection, sql: str, params: Any = None) -> dict | None:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def execute(conn: psycopg.Connection, sql: str, params: Any = None) -> int:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.rowcount


def ensure_date_key(conn: psycopg.Connection, d) -> int:
    """Thêm ngày vào dw.dim_time nếu chưa có (như etl/load.py), trả về date_key yyyymmdd.
    Cần vì môi giới đổi trạng thái lead cả vào ngày ETL không chạy."""
    key = int(d.strftime("%Y%m%d"))
    execute(conn, """
        INSERT INTO dw.dim_time (date_key, full_date, day_of_week, iso_week, month, quarter, year, is_weekend)
        SELECT %(k)s, d, EXTRACT(ISODOW FROM d), EXTRACT(WEEK FROM d), EXTRACT(MONTH FROM d),
               EXTRACT(QUARTER FROM d), EXTRACT(YEAR FROM d), EXTRACT(ISODOW FROM d) IN (6, 7)
        FROM (SELECT %(d)s::DATE AS d) x
        ON CONFLICT DO NOTHING
    """, {"k": key, "d": d})
    return key


def get_state(conn: psycopg.Connection, job: str) -> str | None:
    row = fetch_one(conn, "SELECT last_value FROM ops.job_state WHERE job = %s", (job,))
    return row["last_value"] if row else None


def set_state(conn: psycopg.Connection, job: str, value: str) -> None:
    execute(conn, """
        INSERT INTO ops.job_state (job, last_value, updated_at) VALUES (%s, %s, now())
        ON CONFLICT (job) DO UPDATE SET last_value = EXCLUDED.last_value, updated_at = now()
    """, (job, value))
