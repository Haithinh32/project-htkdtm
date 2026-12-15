"""Nhúng dashboard Superset vào cổng (Embedded SDK + guest token), không cần tài khoản Superset riêng.

Cổng quyết định ai xem dashboard nào theo vai trò (giống role MoiGioi / TruongNhom ở Superset):
môi giới xem 3 dashboard thị trường, trưởng nhóm và quản trị xem thêm dashboard lead và hiệu suất.
Guest token chỉ cấp cho đúng dashboard được xem, hết hạn sau vài phút (SDK tự xin lại).
"""
from __future__ import annotations

import asyncio
import os
import threading
import time

import requests

from admin.config import admin_settings
from admin.enums import UserRole
from admin.exceptions import ForbiddenError, ServiceUnavailableError
from admin.schemas.auth import CurrentUser
from admin.schemas.bi import EmbeddedDashboardListOut, EmbeddedDashboardOut, GuestTokenOut
from crm.settings import load_settings
from superset.bootstrap import Dashboard, Superset, dashboards

CLIENT_TTL_SECONDS = 600          # đăng nhập lại Superset sau 10 phút (access token mặc định 15 phút)

_lock = threading.Lock()
_client: tuple[Superset, float] | None = None
_embedded: dict[str, str] = {}    # slug -> uuid embedded


def _superset_roles(role: UserRole) -> set[str] | None:
    """Role Superset tương ứng vai trò cổng; None = xem mọi dashboard."""
    if role == UserRole.ADMIN:
        return None
    if role == UserRole.LEADER:
        return {os.environ.get("SUPERSET_ROLE_TRUONGNHOM", "TruongNhom")}
    return {os.environ.get("SUPERSET_ROLE_MOIGIOI", "MoiGioi")}


def allowed_dashboards(role: UserRole) -> list[Dashboard]:
    roles = _superset_roles(role)
    return [d for d in dashboards() if roles is None or roles & set(d.roles)]


def _superset() -> Superset:
    global _client
    if _client and time.time() - _client[1] < CLIENT_TTL_SECONDS:
        return _client[0]
    st = load_settings()
    if not st.superset_admin_password:
        raise ServiceUnavailableError("Thiếu SUPERSET_ADMIN_PASSWORD trong .env")
    try:
        client = Superset(admin_settings.superset_url, st.superset_admin_user, st.superset_admin_password)
    except requests.RequestException as exc:
        raise ServiceUnavailableError(f"Không đăng nhập được Superset ({type(exc).__name__})") from exc
    _client = (client, time.time())
    return client


def _call(fn):
    """Gọi Superset; lỗi mạng / API thì đăng nhập lại một lần rồi mới báo lỗi."""
    global _client
    for attempt in range(2):
        try:
            return fn(_superset())
        except (requests.RequestException, RuntimeError) as exc:
            _client = None
            if attempt == 1:
                raise ServiceUnavailableError(f"Superset báo lỗi: {str(exc)[:200]}") from exc
    return None


def _embedded_id(ss: Superset, slug: str) -> str | None:
    if slug in _embedded:
        return _embedded[slug]
    found = ss.find("dashboard", "slug", slug)
    if not found:
        return None
    try:
        uuid = ss.call("GET", f"dashboard/{found['id']}/embedded")["result"]["uuid"]
    except RuntimeError:     # chưa bật nhúng cho dashboard này -> bật (không giới hạn domain, chỉ chạy nội bộ)
        uuid = ss.call("POST", f"dashboard/{found['id']}/embedded", json={"allowed_domains": []})["result"]["uuid"]
    _embedded[slug] = uuid
    return uuid


def _list_sync(role: UserRole) -> list[EmbeddedDashboardOut]:
    with _lock:
        _embedded.clear()    # dashboard có thể vừa được tạo lại (Khởi tạo hệ thống trên máy mới)
        return _call(lambda ss: [EmbeddedDashboardOut(slug=d.slug, title=d.title, embedded_id=_embedded_id(ss, d.slug))
                                 for d in allowed_dashboards(role)])


async def list_dashboards(user: CurrentUser) -> EmbeddedDashboardListOut:
    items = await asyncio.to_thread(_list_sync, user.role)
    return EmbeddedDashboardListOut(items=items, total=len(items), superset_domain=admin_settings.superset_public_url)


def _token_sync(user: CurrentUser, embedded_id: str) -> str:
    with _lock:
        allowed = {_embedded.get(d.slug) for d in allowed_dashboards(user.role)}
        if embedded_id not in allowed:
            # cache có thể chưa có (cổng vừa khởi động lại): nạp lại rồi kiểm tra lần nữa
            allowed = set(_call(lambda ss: [_embedded_id(ss, d.slug) for d in allowed_dashboards(user.role)]))
        if embedded_id not in allowed:
            raise ForbiddenError("Bạn không được xem dashboard này")
        body = {"user": {"username": user.username, "first_name": user.name, "last_name": ""},
                "resources": [{"type": "dashboard", "id": embedded_id}], "rls": []}
        return _call(lambda ss: ss.call("POST", "security/guest_token/", json=body)["token"])


async def guest_token(user: CurrentUser, embedded_id: str) -> GuestTokenOut:
    return GuestTokenOut(token=await asyncio.to_thread(_token_sync, user, embedded_id))
