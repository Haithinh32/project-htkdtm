"""Trang tổng quan: tình trạng dịch vụ và số liệu chính của hệ thống."""
from __future__ import annotations

import asyncio

import httpx
import psycopg

from admin import db
from admin.config import admin_settings
from admin.enums import ServiceName, ServiceStatus, UserRole
from admin.schemas.auth import CurrentUser
from admin.schemas.overview import CrawlSourceOut, OverviewOut, ServiceOut, StatOut
from jobs.runner import connect

STATS: list[tuple[str, str, str]] = [
    ("raw_listings", "Tin thô đã thu thập", "SELECT count(*) AS n FROM raw.listing_raw"),
    ("listings", "Tin trong kho", "SELECT count(*) AS n FROM dw.fact_listing"),
    ("posters", "Người đăng", "SELECT count(*) AS n FROM dw.dim_poster"),
    ("scored", "Người đăng đã chấm Owner Score", "SELECT count(DISTINCT poster_key) AS n FROM dw.fact_owner_score"),
    ("candidates", "Chủ nhà đủ điều kiện tạo lead", "SELECT count(*) AS n FROM ops.v_lead_candidates"),
    ("crm_leads", "Lead trong EspoCRM", "SELECT count(*) AS n FROM ops.crm_lead_map"),
    ("contacts", "SĐT đang lưu (mã hóa)", "SELECT count(*) AS n FROM ops.contact WHERE octet_length(phone_enc) > 0"),
]
LAST_CRAWL_SQL = """
SELECT DISTINCT ON (source) source, status, started_at, finished_at, items_fetched, items_new
FROM ops.crawl_run ORDER BY source, run_id DESC
"""


def _stats() -> list[StatOut]:
    out = []
    with connect() as conn:
        for key, title, sql in STATS:
            try:
                value = conn.execute(sql).fetchone()["n"]
            except psycopg.Error:      # bảng / view chưa có trên kho cũ
                value = None
            out.append(StatOut(key=key, title=title, value=value))
    return out


async def _http_check(name: ServiceName, title: str, url: str, path: str, ok_codes: set[int]) -> ServiceOut:
    if not url:
        return ServiceOut(name=name, title=title, status=ServiceStatus.NOT_CONFIGURED,
                          detail="Chưa cấu hình địa chỉ trong .env")
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(url + path)
        status = ServiceStatus.UP if resp.status_code in ok_codes else ServiceStatus.DOWN
        detail = "Đang chạy" if status == ServiceStatus.UP else f"HTTP {resp.status_code}"
    except httpx.HTTPError as exc:
        status, detail = ServiceStatus.DOWN, f"Không kết nối được ({type(exc).__name__})"
    return ServiceOut(name=name, title=title, status=status, detail=detail)


async def _postgres_check() -> ServiceOut:
    try:
        await db.fetch_one("SELECT 1 AS ok")
        status, detail = ServiceStatus.UP, "Đang chạy"
    except psycopg.Error as exc:
        status, detail = ServiceStatus.DOWN, type(exc).__name__
    return ServiceOut(name=ServiceName.POSTGRES, title="Kho dữ liệu PostgreSQL", status=status, detail=detail)


async def overview(user: CurrentUser) -> OverviewOut:
    st = admin_settings
    services = await asyncio.gather(
        _postgres_check(),
        _http_check(ServiceName.ESPOCRM, "EspoCRM (quản lý lead)", st.espo_url, "/api/v1/App/user", {200, 401}),
        _http_check(ServiceName.SUPERSET, "Superset (báo cáo)", st.superset_url, "/health", {200}),
        _http_check(ServiceName.AI, "API AI (bóc tách, Owner Score)", st.ai_url, "/health", {200}),
    )
    is_admin = user.role == UserRole.ADMIN
    stats = await asyncio.to_thread(_stats) if is_admin else []
    last_crawl = [CrawlSourceOut(**r) for r in await db.fetch_all(LAST_CRAWL_SQL)] if is_admin else []
    last_etl = await db.fetch_one("SELECT max(etl_run_at) AS at FROM ops.quality_log") if is_admin else None
    return OverviewOut(services=list(services), stats=stats, last_crawl=last_crawl,
                       last_etl_at=last_etl["at"] if last_etl else None)
