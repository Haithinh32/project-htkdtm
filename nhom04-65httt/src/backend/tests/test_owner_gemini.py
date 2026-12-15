"""Gemini phân loại người đăng: dữ liệu gửi đi không lộ danh tính, đọc kết quả an toàn."""
import json

import httpx
import pytest

from etl.owner_gemini import GeminiClient, QuotaExhausted, parse_items, poster_payload

ROW = {
    "poster_key": 123, "source": "chotot", "n_listings": 2, "n_locations": 1, "n_property_types": 1,
    "source_active_ads": 2, "is_company_ad": False, "display_name": "Nguyễn Văn A",
    "phone_hash": "ab" * 32,
    "titles": ["Chính chủ cho thuê phòng 25m2 gọi 0912345678", None, "x" * 500],
}


def test_payload_has_no_identity():
    p = poster_payload(0, ROW)
    text = json.dumps(p, ensure_ascii=False)
    assert p["id"] == 0
    assert "poster_key" not in p and "display_name" not in p and "phone_hash" not in p
    assert "0912345678" not in text and "[SĐT]" in text
    assert "Nguyễn Văn A" not in text
    assert len(p["titles"]) == 2 and len(p["titles"][1]) == 200


def test_parse_items_filters_invalid():
    data = {"items": [
        {"id": 0, "group": "chinh_chu", "owner_score": 140, "reason": "  ít tin \n một khu vực "},
        {"id": 0, "group": "moi_gioi", "owner_score": 5, "reason": "trùng id"},
        {"id": 1, "group": "khac", "owner_score": 5, "reason": "nhóm lạ"},
        {"id": 7, "group": "moi_gioi", "owner_score": 5, "reason": "id ngoài lô"},
        {"id": 2, "group": "chua_ro", "owner_score": "x", "reason": "điểm sai"},
        {"id": 3, "group": "chua_ro", "owner_score": 50, "reason": ""},
    ]}
    out = parse_items(data, 4)
    assert set(out) == {0, 3}
    assert out[0] == {"group": "chinh_chu", "owner_score": 100.0, "reason": "ít tin một khu vực"}
    assert out[3]["group"] == "chua_ro"


def _client(handler):
    return GeminiClient(api_key="k", model="m", fallback_model="", transport=httpx.MockTransport(handler),
                        min_interval=0)


def test_classify_reads_json_and_sends_key_in_header():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["key"] = str(req.url), req.headers.get("x-goog-api-key")
        body = {"items": [{"id": 0, "group": "chinh_chu", "owner_score": 90, "reason": "ít tin"}]}
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(body)}]}}]})

    out, model = _client(handler).classify([poster_payload(0, ROW)])
    assert out["items"][0]["group"] == "chinh_chu" and model == "m"
    assert seen["key"] == "k" and "key=" not in seen["url"]


def test_daily_quota_stops_run():
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text='{"error": {"details": [{"quotaId": "GenerateRequestsPerDayPerProject"}]}}')

    with pytest.raises(QuotaExhausted):
        _client(handler).classify([poster_payload(0, ROW)])


def test_overloaded_model_switches_to_fallback(monkeypatch):
    monkeypatch.setattr("etl.owner_gemini.time.sleep", lambda s: None)
    asked = []

    def handler(req: httpx.Request) -> httpx.Response:
        model = req.url.path.split("/")[-1].split(":")[0]
        asked.append(model)
        if model == "m":
            return httpx.Response(503, text="overloaded")
        body = {"items": [{"id": 0, "group": "moi_gioi", "owner_score": 5, "reason": "nhiều tin"}]}
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(body)}]}}]})

    client = GeminiClient(api_key="k", model="m", fallback_model="dp",
                          transport=httpx.MockTransport(handler), min_interval=0)
    _, model = client.classify([poster_payload(0, ROW)])
    assert model == "dp" and asked == ["m", "m", "dp"]


def test_disabled_without_key():
    assert not GeminiClient(api_key="").enabled
