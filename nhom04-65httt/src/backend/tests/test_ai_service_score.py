"""Trang Phân tích AI chấm Owner Score bằng Gemini khi API AI chưa nạp Logistic Regression."""
import json

import httpx

from admin.schemas.ai import ScoreIn
from admin.services import ai_service
from etl.owner_gemini import GeminiClient


def _client(item: dict, seen: list) -> GeminiClient:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        text = json.dumps({"items": [item]})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})
    return GeminiClient(api_key="k", model="m", fallback_model="", transport=httpx.MockTransport(handler),
                        min_interval=0)


def test_gemini_score_sends_only_features_and_masked_titles():
    seen: list = []
    body = ScoreIn(source="chotot", n_listings=1, n_locations=1, texts=["Chính chủ cho thuê, gọi 0912345678", " "])
    out = ai_service._gemini_score(body, _client({"id": 0, "group": "chinh_chu", "owner_score": 92,
                                                   "reason": "1 tin, tự đăng"}, seen))
    assert (out.predicted_group, out.owner_score, out.model_name) == ("chinh_chu", 92, "gemini_owner")
    sent = seen[0]["contents"][0]["parts"][0]["text"]
    assert "0912345678" not in sent and "Chính chủ cho thuê" in sent


def test_gemini_score_unclear_and_behavior_guard_note():
    body = ScoreIn(source="chotot", n_listings=12, n_locations=2, texts=["Cho thuê phòng"])
    out = ai_service._gemini_score(body, _client({"id": 0, "group": "chua_ro", "owner_score": 50,
                                                   "reason": ""}, []))
    assert out.predicted_group == "chua_xac_dinh"
    assert out.reasons == [ai_service.GUARD_NOTE]
