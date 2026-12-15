"""Đọc cấu hình từ file .env ở thư mục gốc của nhóm (nhom04-65httt/.env)."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")


def _get(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None:
        raise RuntimeError(f"Thiếu biến môi trường {name} trong .env")
    return value


@dataclass(frozen=True)
class Settings:
    pg_host: str = _get("POSTGRES_HOST", "localhost")
    pg_port: int = int(_get("POSTGRES_PORT", "5432"))
    pg_user: str = _get("POSTGRES_USER", "htkdtm")
    pg_password: str = _get("POSTGRES_PASSWORD", "")
    pg_db: str = _get("POSTGRES_DB", "htkdtm")

    phone_enc_key: str = _get("PHONE_ENC_KEY", "")
    phone_hash_salt: str = _get("PHONE_HASH_SALT", "")

    user_agent: str = _get(
        "CRAWLER_USER_AGENT", "HTKDTM-Nhom4-AcademicBot/0.1 (do an hoc tap)"
    )
    crawl_delay: float = float(_get("CRAWLER_DELAY_SECONDS", "4"))

    ai_api_url: str = _get("AI_API_URL", "")
    # Gemini phân loại người đăng mà baseline từ khóa chưa xếp được (etl/owner_gemini.py)
    gemini_api_key: str = _get("GEMINI_API_KEY", "")
    gemini_model: str = _get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    gemini_fallback_model: str = _get("GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite")

    @property
    def dsn(self) -> str:
        return (
            f"host={self.pg_host} port={self.pg_port} dbname={self.pg_db} "
            f"user={self.pg_user} password={self.pg_password}"
        )


settings = Settings()
