"""Kết nối PostgreSQL (psycopg 3)."""
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from config import settings


@contextmanager
def connect(autocommit: bool = False):
    """Mở kết nối; commit khi thoát bình thường, rollback khi có lỗi."""
    conn = psycopg.connect(settings.dsn, row_factory=dict_row, autocommit=autocommit)
    try:
        yield conn
        if not autocommit:
            conn.commit()
    except Exception:
        if not autocommit:
            conn.rollback()
        raise
    finally:
        conn.close()
