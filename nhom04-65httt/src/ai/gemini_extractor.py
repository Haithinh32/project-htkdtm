
import json

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field
)

from extraction_pipeline import extract_with_nlp

from api_contract import normalize_api_response

from privacy_filter import (
    ALLOWED_FIELDS,
    build_safe_payload
)


# 1. Schema du lieu dau ra
PropertyType = Literal[
    "nha_nguyen_can",
    "chung_cu",
    "can_ho_mini",
    "phong_tro"
]


class GeminiResponse(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    price_vnd: int | None = Field(
        default=None,
        gt=0
    )

    area_m2: float | None = Field(
        default=None,
        gt=0,
        allow_inf_nan=False
    )

    property_type: PropertyType | None = None

    bedrooms: int | None = Field(
        default=None,
        ge=0
    )

    # Bang chung cho tung truong duoc bo sung
    evidence: dict[str, str] = Field(
        default_factory=dict
    )


# 2. Xac dinh cac truong con thieu
def get_missing_fields(result):

    missing = []

    normalized = normalize_api_response(
        result
    )

    for field in ALLOWED_FIELDS:

        if normalized[field] is not None:
            continue

        # Khong thay the loai hinh ngoai hop dong
        if result.get(field) is not None:
            continue

        # Khong tu chuyen khoang gia
        # thanh gia co dinh
        if field == "price_vnd":

            if (
                result.get("price_min_vnd")
                is not None
                or
                result.get("price_max_vnd")
                is not None
            ):
                continue

        # Khong tu chuyen khoang dien tich
        # thanh dien tich co dinh
        if field == "area_m2":

            if (
                result.get("area_min_m2")
                is not None
                or
                result.get("area_max_m2")
                is not None
            ):
                continue

        missing.append(field)

    return missing


# 3. Chuan bi yeu cau cho tang 3
def prepare_request(text, result):

    missing = get_missing_fields(result)

    payload = build_safe_payload(
        text,
        missing
    )

    # Chi yeu cau cac truong co bang chung
    payload["missing_fields"] = [

        field

        for field in payload["missing_fields"]

        if field in payload["evidence"]
    ]

    return payload


# 4. Chuyen ma API ve nhan noi bo
PROPERTY_LABELS = {

    "nha_nguyen_can": "nhà nguyên căn",

    "chung_cu": "chung cư",

    "can_ho_mini": "chung cư mini",

    "phong_tro": "phòng trọ"
}


# 5. Hop nhat ket qua gia lap
def merge_response(result, response, payload):

    merged = dict(result)

    added_fields = []

    missing = get_missing_fields(
        result
    )

    for field in ALLOWED_FIELDS:

        if field not in missing:
            continue

        if field not in payload["missing_fields"]:
            continue

        value = getattr(
            response,
            field
        )

        if value is None:
            continue

        evidence = response.evidence.get(
            field
        )

        allowed_evidence = payload[
            "evidence"
        ].get(field, [])

        # Bang chung phai thuoc payload
        if evidence not in allowed_evidence:
            continue

        if field == "property_type":

            value = PROPERTY_LABELS[value]

        merged[field] = value

        added_fields.append(field)

    return merged, added_fields


# 6. Mock API de kiem thu offline
class MockGeminiClient:

    def __init__(self, response=None):

        self.response = response or {}

        self.calls = 0

    def complete(self, payload, response_model):

        self.calls += 1

        return response_model.model_validate(
            self.response
        )


# 7. Chay tang 3 bang Mock API
def apply_mock_fallback(
    text,
    result,
    mock_client
):

    original = dict(result)

    payload = prepare_request(
        text,
        result
    )

    metadata = {
        "status": "skipped",
        "mock_calls": 0,
        "gemini_calls": 0,
        "added_fields": []
    }

    if not payload["missing_fields"]:

        return original, metadata

    try:

        metadata["mock_calls"] = 1

        response = mock_client.complete(
            payload=payload,
            response_model=GeminiResponse
        )

        response = GeminiResponse.model_validate(
            response
        )

        merged, added_fields = merge_response(
            original,
            response,
            payload
        )

        metadata["added_fields"] = (
            added_fields
        )

        metadata["status"] = (
            "completed"
            if added_fields
            else "no_new_fields"
        )

        return merged, metadata

    except Exception as error:

        # Khong in payload hoac du lieu ca nhan
        metadata["status"] = "error"

        metadata["error_type"] = (
            type(error).__name__
        )

        return original, metadata


# 8. Pipeline ba tang gia lap
def extract_with_mock(
    text,
    mock_client,
    backend=None
):

    # Tang 1 va tang 2
    result = extract_with_nlp(
        text,
        backend=backend
    )

    # Tang 3 gia lap
    result, metadata = apply_mock_fallback(
        text,
        result,
        mock_client
    )

    return {

        **result,

        "llm_metadata": metadata
    }


# 9. Chay thu bang du lieu gia lap
if __name__ == "__main__":

    sample = (
        "Phòng trọ 25m2, "
        "giá ba triệu rưỡi, 1PN."
    )

    mock = MockGeminiClient({

        "price_vnd": 3500000,

        "evidence": {

            "price_vnd": "ba trieu ruoi"

        }
    })

    result = extract_with_mock(
        sample,
        mock
    )

    output = {

        "api_result":
            normalize_api_response(result),

        "llm_metadata":
            result["llm_metadata"]
    }

    print(
        json.dumps(
            output,
            ensure_ascii=False,
            indent=4
        )
    )
