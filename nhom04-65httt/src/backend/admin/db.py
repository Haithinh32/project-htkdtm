"""Truy vấn PostgreSQL cho cổng quản trị: psycopg đồng bộ chạy trong thread để không chặn event loop."""
from __future__ import annotations

import asyncio
from typing import Any

from jobs.runner import connect


def _fetch_all(sql: str, params: Any) -> list[dict]:
    with connect() as conn:
        return conn.execute(sql, params).fetchall()


def _fetch_one(sql: str, params: Any) -> dict | None:
    with connect() as conn:
        return conn.execute(sql, params).fetchone()


async def fetch_all(sql: str, params: Any = None) -> list[dict]:
    return await asyncio.to_thread(_fetch_all, sql, params)


async def fetch_one(sql: str, params: Any = None) -> dict | None:
    return await asyncio.to_thread(_fetch_one, sql, params)
