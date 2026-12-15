"""Cấu hình cổng quản trị, đọc từ biến môi trường / .env của nhóm."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from config import ROOT_DIR, settings as etl_settings
from crm.settings import load_settings

SESSION_COOKIE = "htkdtm_admin"
SESSION_HOURS = 8


def _env(name: str, default: str) -> str:
    value = os.getenv(name)
    return value if value else default


@dataclass(frozen=True)
class AdminSettings:
    secret_key: str
    cookie_secure: bool
    static_dir: Path
    host: str
    port: int
    # Địa chỉ gọi nội bộ (trong Docker là tên service)
    espo_url: str
    superset_url: str
    ai_url: str
    # Địa chỉ EspoCRM cũ (cổng 8080) để sửa link chuyển hướng về /crm của cổng
    espo_public_url: str
    # Địa chỉ Superset trình duyệt tải khung dashboard nhúng
    superset_public_url: str
    admin_username: str | None
    admin_password: str | None


def load_admin_settings() -> AdminSettings:
    crm = load_settings()
    return AdminSettings(
        # Để trống thì sinh ngẫu nhiên mỗi lần khởi động (phiên đăng nhập mất khi khởi động lại)
        secret_key=_env("ADMIN_SECRET_KEY", secrets.token_urlsafe(32)),
        cookie_secure=_env("ADMIN_COOKIE_SECURE", "false").lower() == "true",
        static_dir=Path(_env("ADMIN_STATIC_DIR", str(ROOT_DIR / "src" / "frontend" / "dist"))),
        host=_env("ADMIN_HOST", "127.0.0.1"),
        port=int(_env("ADMIN_PORT", "8090")),
        espo_url=crm.espo_url,
        superset_url=crm.superset_url,
        ai_url=etl_settings.ai_api_url.rstrip("/"),
        espo_public_url=_env("ESPOCRM_PUBLIC_URL", f"http://localhost:{_env('ESPOCRM_PORT', '8080')}").rstrip("/"),
        superset_public_url=_env("SUPERSET_PUBLIC_URL",
                                 f"http://localhost:{_env('SUPERSET_PORT', '8088')}").rstrip("/"),
        admin_username=crm.espo_admin_user,
        admin_password=crm.espo_admin_password,
    )


admin_settings = load_admin_settings()
