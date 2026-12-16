"""Tầng 3 Gemini thật: client, xử lý lô, endpoint /extract/llm (HTTP giả, không gọi mạng)."""

import json

import pytest

from fastapi.testclient import TestClient

from gemini_extractor import (
    GeminiClient,
    GeminiQuotaExhausted,
    extract_llm_batch,
    prepare_request,
    to_response
)
from main import create_app


class FakeResponse:

    def __init__(self, status, body):
        self.status_code = status
        self._body = body
        self.text = json.dumps(body)

    def json(self):
        return self._body

    def raise_for_status(self):
        raise RuntimeError(self.status_code)


def ok(items):
    return FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": json.dumps(items)}]}}]})


class FakeHttp:

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def post(self, url, headers=None, json=None):
        self.requests.append({"url": url, "headers": headers, "json": json})
        return self.responses.pop(0)


def client(*responses):
    http = FakeHttp(*responses)
    return GeminiClient("k", "main-model", "backup-model", http=http, sleep=lambda s: None), http


# Tin thật (rút gọn): 2 mệnh đề cùng "2PN" -> tầng cục bộ không tự chốt
AMBIGUOUS = "Cho thuê căn hộ 2PN Feliz Homes - 10.5tr\nCho thuê 2PN - 10,5tr có điều hòa"


def test_payload_has_no_raw_text():

    payload = prepare_request(AMBIGUOUS, {})

    dumped = json.dumps(payload, ensure_ascii=False)

    assert "điều hòa" not in dumped and "dieu hoa" not in dumped


def test_key_in_header_and_schema_json():

    c, http = client(ok([]))

    c.complete_batch({"a": {"missing_fields": ["area_m2"], "evidence": {"area_m2": ["25m2"]}}})

    req = http.requests[0]

    assert req["headers"] == {"x-goog-api-key": "k"}

    assert "k" not in req["url"]

    assert req["json"]["generationConfig"]["responseMimeType"] == "application/json"


def test_per_minute_429_retries_then_succeeds():

    limited = FakeResponse(429, {"error": {"details": [{"retryDelay": "3s"}]}})

    c, http = client(limited, ok([{"id": "a", "area_m2": 25, "evidence": {"area_m2": "25m2"}}]))

    out = c.complete_batch({"a": {"missing_fields": ["area_m2"], "evidence": {"area_m2": ["25m2"]}}})

    assert out["a"].area_m2 == 25 and len(http.requests) == 2


def test_daily_quota_stops():

    c, _ = client(FakeResponse(429, {"error": {"message": "GenerateRequestsPerDayPerProjectPerModel"}}))

    with pytest.raises(GeminiQuotaExhausted):
        c.generate("x")


def test_overload_switches_to_fallback_model():

    busy = FakeResponse(503, {"error": {}})

    c, http = client(busy, busy, ok([]))

    c.generate("x")

    assert "backup-model" in http.requests[-1]["url"] and c.last_model == "backup-model"


def test_float_integer_and_bad_items():

    assert to_response({"price_vnd": 3500000.0}).price_vnd == 3500000

    c, _ = client(ok([{"id": "a", "price_vnd": -5}, {"id": "zzz"}, "rác"]))

    assert c.complete_batch({"a": {"missing_fields": [], "evidence": {}}}) == {}


def test_batch_keeps_only_evidence_backed_values():

    items = [
        {"id": "dung", "text": AMBIGUOUS},
        {"id": "bia", "text": AMBIGUOUS},
        {"id": "lech", "text": AMBIGUOUS},
        {"id": "khong_co", "text": "Phòng đẹp, gần chợ"},
    ]

    c, http = client(ok([
        {"id": "dung", "bedrooms": 2, "evidence": {"bedrooms": "2pn"}},
        # Cụm không có trong văn bản -> loại
        {"id": "bia", "bedrooms": 4, "evidence": {"bedrooms": "4pn"}},
        # Giá trị không khớp cụm bằng chứng -> loại
        {"id": "lech", "bedrooms": 3, "evidence": {"bedrooms": "2pn"}},
    ]))

    results, meta = extract_llm_batch(items, c, fields=["bedrooms"])

    assert results["dung"]["added"] == {"bedrooms": 2}

    assert results["bia"]["added"] == {} and results["lech"]["added"] == {}

    assert results["khong_co"]["status"] == "no_evidence"

    assert meta["sent_to_gemini"] == 3 and meta["gemini_calls"] == 1

    sent = http.requests[0]["json"]["contents"][0]["parts"][0]["text"]

    assert "điều hòa" not in sent and "dieu hoa" not in sent and "feliz" not in sent.lower()


def test_range_choice_rejected():

    from evidence_validator import validate_llm_choice

    assert not validate_llm_choice(field="bedrooms", value=3, evidence="3pn",
                                   original_text="Chung cư 2PN hoặc 3PN, giá 9tr",
                                   allowed_evidence=["2pn", "3pn"])


def test_deposit_is_not_rent():

    from evidence_validator import validate_llm_choice

    text = "Cho thuê phòng, tiền cọc 5tr, giá thuê 3tr5"

    allowed = ["5tr", "3tr5"]

    assert not validate_llm_choice(field="price_vnd", value=5000000, evidence="5tr",
                                   original_text=text, allowed_evidence=allowed)

    assert validate_llm_choice(field="price_vnd", value=3500000, evidence="3tr5",
                               original_text=text, allowed_evidence=allowed)


def test_nothing_missing_means_no_call():

    c, http = client()

    results, meta = extract_llm_batch([{"id": "x", "text": "Chung cư 2PN, giá 9tr"}], c, fields=["bedrooms"])

    assert meta["gemini_calls"] == 0 and not http.requests

    # Tầng 1-2 đã tự tìm được thì trả về luôn để ETL điền (không cần Gemini)
    assert results["x"]["status"] == "local" and results["x"]["local"] == {"bedrooms": 2}


def test_endpoint_disabled_without_key(monkeypatch):

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with TestClient(create_app()) as api:

        assert api.get("/health").json()["gemini_enabled"] is False

        r = api.post("/extract/llm", json={"items": [{"id": "1", "text": AMBIGUOUS}]})

        assert r.status_code == 503


def test_endpoint_with_client_masks_phone():

    c, http = client(ok([{"id": "1", "bedrooms": 2, "evidence": {"bedrooms": "2pn"}}]))

    with TestClient(create_app(gemini_client=c)) as api:

        assert api.get("/health").json()["gemini_enabled"] is True

        r = api.post("/extract/llm", json={"items": [
            {"id": "1", "title": "LH 0912345678", "text": AMBIGUOUS, "fields": ["bedrooms"]}
        ]})

    assert r.status_code == 200, r.text

    body = r.json()

    assert body["results"][0]["added"]["bedrooms"] == 2 and body["gemini_calls"] == 1

    assert "0912345678" not in json.dumps(http.requests)
