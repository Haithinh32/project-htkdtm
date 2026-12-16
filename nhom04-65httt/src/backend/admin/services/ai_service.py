"""Thử API AI ngay trên cổng: bóc tách tin đăng và chấm Owner Score (gọi nội bộ, trình duyệt không cần mở API AI).

Chấm Owner Score theo đúng thứ tự quyền quyết định của pipeline (etl/owner_decision.py):
API AI đã nạp Logistic Regression thì dùng API; chưa có thì dùng Gemini (cùng prompt, cùng đặc trưng
như etl/owner_gemini.py chấm lead). Chỉ khi không có cả hai mới trả kết quả baseline từ khóa, kèm ghi chú.
"""
from __future__ import annotations

import logging

import httpx
from starlette.concurrency import run_in_threadpool

from admin.config import admin_settings
from admin.exceptions import ServiceUnavailableError, ValidationError
from admin.schemas.ai import ExtractIn, ExtractOut, ScoreIn, ScoreOut
from etl.owner_decision import BROKER_MIN_LISTINGS, BROKER_MIN_LOCATIONS
from etl.owner_gemini import GEMINI_MODEL_NAME, UNKNOWN, GeminiClient, QuotaExhausted, parse_items, poster_payload

log = logging.getLogger(__name__)

TIMEOUT_SECONDS = 60
# poster_key chỉ để API ghi log, mô hình không dùng; trên cổng là người đăng giả định
DEMO_POSTER_KEY = 1
BASELINE_NOTE = "Chưa có mô hình AI (Logistic Regression hoặc Gemini): đây là kết quả baseline từ khóa"
GUARD_NOTE = (f"Đăng >= {BROKER_MIN_LISTINGS} tin hoặc ở >= {BROKER_MIN_LOCATIONS} phường: "
              "hệ thống không đưa người này vào lead chính chủ")


async def _request(method: str, path: str, body: dict | None = None) -> dict:
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            resp = await client.request(method, f"{admin_settings.ai_url}{path}", json=body)
    except httpx.HTTPError as exc:
        raise ServiceUnavailableError(f"Không kết nối được API AI ({type(exc).__name__})") from exc
    if resp.status_code == 422:
        raise ValidationError("API AI không nhận dữ liệu này, kiểm tra lại các ô nhập")
    if resp.status_code >= 400:
        raise ServiceUnavailableError(f"API AI trả lỗi HTTP {resp.status_code}")
    return resp.json()


async def _post(path: str, body: dict) -> dict:
    return await _request("POST", path, body)


async def extract(body: ExtractIn) -> ExtractOut:
    data = await _post("/extract", {"source": body.source.value, "title": body.title, "text": body.text})
    return ExtractOut(**data)


def _gemini_score(body: ScoreIn, client: GeminiClient) -> ScoreOut:
    """Hỏi Gemini cho 1 người đăng: chỉ đặc trưng hành vi và tiêu đề đã che SĐT."""
    row = body.model_dump(include={"n_listings", "n_locations", "n_property_types", "source_active_ads",
                                   "is_company_ad"})
    row["source"] = body.source.value
    row["titles"] = [t for t in body.texts if t.strip()]
    data, model = client.classify([poster_payload(0, row)])
    res = parse_items(data, 1).get(0)
    if res is None:
        raise ServiceUnavailableError("Gemini trả kết quả không đúng định dạng, thử lại")
    group = UNKNOWN if res["group"] == "chua_ro" else res["group"]
    reasons = [res["reason"]] if res["reason"] else []
    if (body.n_listings or 0) >= BROKER_MIN_LISTINGS or (body.n_locations or 0) >= BROKER_MIN_LOCATIONS:
        reasons.append(GUARD_NOTE)
    return ScoreOut(predicted_group=group, owner_score=res["owner_score"], reasons=reasons,
                    model_name=GEMINI_MODEL_NAME, model_version=model)


async def score(body: ScoreIn) -> ScoreOut:
    health = await _request("GET", "/health")
    if not health.get("trained_model_loaded"):
        client = GeminiClient(min_interval=0)
        if client.enabled:
            try:
                return await run_in_threadpool(_gemini_score, body, client)
            except QuotaExhausted as exc:
                raise ServiceUnavailableError(f"{exc}, thử lại sau") from exc
            except httpx.HTTPError as exc:
                log.warning("Gemini chấm Owner Score lỗi: %s", type(exc).__name__)
                raise ServiceUnavailableError("Không gọi được Gemini, thử lại sau") from exc
            finally:
                client._client.close()
    features = body.model_dump(include={"n_listings", "n_locations", "n_property_types", "source_active_ads",
                                         "is_company_ad"})
    data = await _post("/score", {"poster_key": DEMO_POSTER_KEY, "source": body.source.value,
                                  "features": features, "texts": [t for t in body.texts if t.strip()]})
    out = ScoreOut(**data)
    if not health.get("trained_model_loaded"):
        out.reasons.append(BASELINE_NOTE)
    return out
