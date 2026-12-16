"""Cấu hình phần CRM / BI / email, đọc từ biến môi trường hoặc file .env của nhóm.

Tên biến theo .env.example ở thư mục nhom04-65httt (POSTGRES_*, ESPOCRM_*, SUPERSET_*, PHONE_ENC_KEY,
SMTP_*...), dùng chung với docker-compose.yml. Tên cũ ESPO_API_KEY, ESPO_ADMIN_USER, ESPO_ADMIN_PASSWORD,
SUPERSET_ADMIN_USER vẫn được nhận để không làm hỏng file .env đã tạo trước đó.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote


def _load_dotenv() -> None:
    """Tìm .env ở các thư mục cha (gần nhất trước), không ghi đè biến đã có."""
    for parent in Path(__file__).resolve().parents:
        env = parent / ".env"
        if env.is_file():
            for line in env.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, _, value = line.partition("=")
                    os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
            return
        if (parent / "danhsachnhom.md").exists():   # không đi ra ngoài thư mục nhóm
            return


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def _env_any(*names: str, default: str | None = None) -> str | None:
    """Giá trị của tên đầu tiên có đặt (tên của nhóm trước, tên cũ sau)."""
    for name in names:
        value = _env(name)
        if value is not None:
            return value
    return default


def _list(name: str) -> list[str]:
    return [x.strip() for x in (_env(name, "") or "").split(",") if x.strip()]


@dataclass(frozen=True)
class Settings:
    dsn: str
    phone_enc_key: str | None
    espo_url: str
    espo_api_key: str | None
    espo_admin_user: str | None
    espo_admin_password: str | None
    superset_url: str
    superset_admin_user: str
    superset_admin_password: str | None
    superset_dw_uri: str
    smtp_host: str
    smtp_port: int
    smtp_user: str | None
    smtp_password: str | None
    smtp_starttls: bool
    mail_from: str
    alert_email_to: list[str] = field(default_factory=list)
    leader_email_to: list[str] = field(default_factory=list)
    mail_preview_dir: str | None = None
    new_lead_max_age_days: int = 14
    lead_retention_days: int = 90
    timezone: str = "Asia/Ho_Chi_Minh"
    # Địa chỉ người dùng mở trên trình duyệt (link trong email, khung dashboard nhúng).
    # Trong Docker, espo_url / superset_url là tên service (http://espocrm), trình duyệt không mở được.
    espo_public_url: str = ""
    superset_public_url: str = ""
    report_url: str = ""


def _public_urls(espo_url: str, superset_url: str) -> dict[str, str]:
    """ESPOCRM_SITE_URL (cổng 8090, .../crm) > ESPOCRM_PUBLIC_URL > espo_url; tương tự cho Superset.
    report_url: trang Báo cáo của cổng nếu chạy qua cổng, không thì Superset."""
    site = (_env("ESPOCRM_SITE_URL") or "").rstrip("/")
    espo_public = site or (_env("ESPOCRM_PUBLIC_URL") or espo_url).rstrip("/")
    superset_public = (_env("SUPERSET_PUBLIC_URL") or superset_url).rstrip("/")
    report = site[:-len("/crm")] + "/bao-cao" if site.endswith("/crm") else superset_public
    return {"espo_public_url": espo_public, "superset_public_url": superset_public, "report_url": report}


def load_settings() -> Settings:
    _load_dotenv()
    dsn = _env("DW_DSN") or (
        f"postgresql://{_env('POSTGRES_USER', 'htkdtm')}:{_env('POSTGRES_PASSWORD', '')}"
        f"@{_env('POSTGRES_HOST', 'localhost')}:{_env('POSTGRES_PORT', '5432')}/{_env('POSTGRES_DB', 'htkdtm')}"
    )
    smtp_port = int(_env("SMTP_PORT", "587"))
    espo_url = _env("ESPO_URL", f"http://localhost:{_env('ESPOCRM_PORT', '8080')}").rstrip("/")
    superset_url = _env("SUPERSET_URL", f"http://localhost:{_env('SUPERSET_PORT', '8088')}").rstrip("/")
    return Settings(
        dsn=dsn,
        phone_enc_key=_env("PHONE_ENC_KEY"),
        espo_url=espo_url,
        espo_api_key=_env_any("ESPOCRM_API_KEY", "ESPO_API_KEY"),
        espo_admin_user=_env_any("ESPOCRM_ADMIN_USERNAME", "ESPO_ADMIN_USER"),
        espo_admin_password=_env_any("ESPOCRM_ADMIN_PASSWORD", "ESPO_ADMIN_PASSWORD"),
        superset_url=superset_url,
        superset_admin_user=_env_any("SUPERSET_ADMIN_USERNAME", "SUPERSET_ADMIN_USER", default="admin"),
        superset_admin_password=_env("SUPERSET_ADMIN_PASSWORD"),
        # Superset chạy trong Docker nên gọi kho qua tên dịch vụ "postgres", cổng trong mạng compose
        superset_dw_uri=_env("SUPERSET_DW_URI") or (
            f"postgresql+psycopg2://{quote(_env('POSTGRES_USER', 'htkdtm'), safe='')}:"
            f"{quote(_env('POSTGRES_PASSWORD', ''), safe='')}@postgres:5432/{_env('POSTGRES_DB', 'htkdtm')}"),
        smtp_host=_env("SMTP_HOST", "localhost"),
        smtp_port=smtp_port,
        smtp_user=_env("SMTP_USER"),
        smtp_password=_env("SMTP_PASSWORD"),
        smtp_starttls=(_env("SMTP_STARTTLS") or str(smtp_port == 587)).lower() == "true",
        mail_from=_env("MAIL_FROM") or _env("SMTP_USER") or "htkdtm-nhom4@localhost",
        alert_email_to=_list("ALERT_EMAIL_TO"),
        leader_email_to=_list("LEADER_EMAIL_TO"),
        mail_preview_dir=_env("MAIL_PREVIEW_DIR"),
        new_lead_max_age_days=int(_env("NEW_LEAD_MAX_AGE_DAYS", "14")),
        lead_retention_days=int(_env("LEAD_RETENTION_DAYS", "90")),
        **_public_urls(espo_url, superset_url),
    )
