"""Tầng 3 bóc tách: payload gửi API AI, lọc giá trị, tắt khi API chưa bật Gemini."""
import httpx

from etl.extract_gemini import LlmApi, QuotaExhausted, item_payload, requested_fields, run, valid_area


def row(**kw):
    base = {"source_key": 1, "source_listing_id": "123", "source": "chotot", "title": "Căn hộ 2PN LH 0912345678",
            "description": "Gọi 0987654321, căn hộ 2PN", "need_area": True, "need_type": False, "need_bed": True}
    return {**base, **kw}


def test_requested_fields_only_missing():
    assert requested_fields(row()) == ["area_m2", "bedrooms"]
    assert requested_fields(row(need_area=False, need_bed=False)) == []


def test_payload_masks_phone_and_hides_listing_id():
    p = item_payload(3, row())
    assert p["id"] == "3" and "123" not in p["id"]
    assert "0912345678" not in p["title"] and "0987654321" not in p["text"]
    assert p["fields"] == ["area_m2", "bedrooms"]


def test_valid_area_bounds():
    assert valid_area(25) == 25.0 and valid_area(0) is None and valid_area("25") is None
    assert valid_area(10 ** 7) is None


def api_with(handler):
    return LlmApi("http://ai", transport=httpx.MockTransport(handler))


def test_disabled_when_gemini_off():
    api = api_with(lambda req: httpx.Response(200, json={"gemini_enabled": False}))
    assert "GEMINI_API_KEY" in run(api=api)["stopped"]


def test_disabled_without_url():
    assert "AI_API_URL" in run(api=LlmApi(""))["stopped"]


def test_quota_429_raises():
    api = api_with(lambda req: httpx.Response(429, json={"detail": "quota"}))
    try:
        api.extract([item_payload(0, row())])
    except QuotaExhausted:
        return
    raise AssertionError("phải dừng khi hết hạn mức")
