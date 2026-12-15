"""Đăng nhập một lần bằng tài khoản EspoCRM (đề cương mục 12.1) cho cả cổng, CRM và dashboard."""
from __future__ import annotations

import base64
import hmac

import httpx

from admin.config import admin_settings
from admin.enums import EspoScope, UserRole
from admin.exceptions import ServiceUnavailableError, UnauthorizedError
from admin.schemas.auth import CurrentUser, EspoAuthOut, LoginOut

ESPO_ADMIN_TYPES = {"admin", "super-admin"}
ESPO_LEADER_SCOPES = {EspoScope.TEAM, EspoScope.ALL}


def _role(data: dict) -> UserRole:
    user = data.get("user", {})
    if user.get("type") in ESPO_ADMIN_TYPES:
        return UserRole.ADMIN
    # Trưởng nhóm đọc được lead của cả nhóm, môi giới chỉ đọc lead của mình
    lead_acl = (data.get("acl", {}).get("table", {}) or {}).get("Lead") or {}
    read = lead_acl.get("read") if isinstance(lead_acl, dict) else None
    return UserRole.LEADER if read in ESPO_LEADER_SCOPES else UserRole.USER


def _is_env_admin(username: str, password: str) -> bool:
    st = admin_settings
    return bool(st.admin_username and st.admin_password
                and hmac.compare_digest(username, st.admin_username)
                and hmac.compare_digest(password, st.admin_password))


async def login(username: str, password: str) -> LoginOut:
    basic = base64.b64encode(f"{username}:{password}".encode()).decode()
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp: httpx.Response | None = await client.get(f"{admin_settings.espo_url}/api/v1/App/user",
                                                           headers={"Espo-Authorization": basic})
    except httpx.HTTPError:
        resp = None

    if resp is not None and resp.status_code == 200:
        data = resp.json()
        user = data.get("user", {})
        user_name = user.get("userName", username)
        token = data.get("token")
        return LoginOut(username=user_name, name=user.get("name") or user_name, role=_role(data),
                        espo_auth=EspoAuthOut(user_name=user_name, token=token) if token else None)

    # Tài khoản quản trị trong .env vẫn vào được khi EspoCRM chưa chạy (để bấm "Khởi tạo hệ thống")
    if _is_env_admin(username, password):
        return LoginOut(username=username, name="Quản trị hệ thống", role=UserRole.ADMIN)
    if resp is None:
        raise ServiceUnavailableError("Không kết nối được EspoCRM để kiểm tra đăng nhập")
    if resp.status_code in (401, 403):
        raise UnauthorizedError("Sai tên đăng nhập hoặc mật khẩu")
    raise ServiceUnavailableError(f"EspoCRM trả lỗi HTTP {resp.status_code}")


def to_current_user(user: LoginOut) -> CurrentUser:
    return CurrentUser(username=user.username, name=user.name, role=user.role)
