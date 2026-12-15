"""Thử API AI ngay trên cổng: bóc tách tin đăng và chấm Owner Score (gọi nội bộ, trình duyệt không cần mở API AI)."""
from __future__ import annotations

import httpx

from admin.config import admin_settings
from admin.exceptions import ServiceUnavailableError, ValidationError
from admin.schemas.ai import ExtractIn, ExtractOut, ScoreIn, ScoreOut

TIMEOUT_SECONDS = 60
# poster_key chỉ để API ghi log, mô hình không dùng; trên cổng là người đăng giả định
DEMO_POSTER_KEY = 1


async def _post(path: str, body: dict) -> dict:
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            resp = await client.post(f"{admin_settings.ai_url}{path}", json=body)
    except httpx.HTTPError as exc:
        raise ServiceUnavailableError(f"Không kết nối được API AI ({type(exc).__name__})") from exc
    if resp.status_code == 422:
        raise ValidationError("API AI không nhận dữ liệu này, kiểm tra lại các ô nhập")
    if resp.status_code >= 400:
        raise ServiceUnavailableError(f"API AI trả lỗi HTTP {resp.status_code}")
    return resp.json()


async def extract(body: ExtractIn) -> ExtractOut:
    data = await _post("/extract", {"source": body.source.value, "title": body.title, "text": body.text})
    return ExtractOut(**data)


async def score(body: ScoreIn) -> ScoreOut:
    features = body.model_dump(include={"n_listings", "n_locations", "n_property_types", "source_active_ads",
                                         "is_company_ad"})
    data = await _post("/score", {"poster_key": DEMO_POSTER_KEY, "source": body.source.value,
                                  "features": features, "texts": [t for t in body.texts if t.strip()]})
    return ScoreOut(**data)
