"""Phiên đăng nhập: cookie HttpOnly chứa token ký HMAC-SHA256 (không lưu mật khẩu)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

from fastapi import Request

from admin.config import SESSION_COOKIE, SESSION_HOURS, admin_settings
from admin.enums import UserRole
from admin.exceptions import ForbiddenError, UnauthorizedError
from admin.schemas.auth import CurrentUser


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: str) -> str:
    return _b64(hmac.new(admin_settings.secret_key.encode(), payload.encode(), hashlib.sha256).digest())


def create_token(user: CurrentUser) -> str:
    payload = _b64(json.dumps({**user.model_dump(mode="json"),
                               "exp": int(time.time()) + SESSION_HOURS * 3600}).encode())
    return f"{payload}.{_sign(payload)}"


def read_token(token: str) -> CurrentUser | None:
    payload, _, signature = token.partition(".")
    if not payload or not hmac.compare_digest(signature, _sign(payload)):
        return None
    try:
        data = json.loads(_unb64(payload))
    except (ValueError, json.JSONDecodeError):
        return None
    if data.pop("exp", 0) < time.time():
        return None
    return CurrentUser(**data)


async def get_current_user(request: Request) -> CurrentUser:
    user = read_token(request.cookies.get(SESSION_COOKIE, ""))
    if user is None:
        raise UnauthorizedError("Chưa đăng nhập hoặc phiên đã hết hạn")
    return user


async def require_admin(request: Request) -> CurrentUser:
    user = await get_current_user(request)
    if user.role != UserRole.ADMIN:
        raise ForbiddenError("Chỉ quản trị viên được dùng chức năng này")
    return user
