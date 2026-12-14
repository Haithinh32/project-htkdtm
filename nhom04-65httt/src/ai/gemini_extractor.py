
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

from evidence_validator import validate_evidence


# ============================================================
# 1. SCHEMA DU LIEU DAU RA
# ============================================================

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


# ============================================================
# 2. XAC DINH CAC TRUONG CON THIEU
# ============================================================

def get_missing_fields(result):

    missing = []

    normalized = normalize_api_response(
        result
    )

    for field in ALLOWED_FIELDS:

        # Khong bo sung neu da co gia tri hop le
        if normalized[field] is not None:

            continue

        # Khong thay the gia tri noi bo da ton tai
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


# ============================================================
# 3. CHUAN BI YEU CAU CHO TANG 3
# ============================================================

def prepare_request(text, result):

    missing = get_missing_fields(
        result
    )

    # Chi tao payload tu cac cum thong tin
    # duoc phep trong privacy_filter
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


# ============================================================
# 4. CHUYEN MA API VE NHAN NOI BO
# ============================================================

PROPERTY_LABELS = {

    "nha_nguyen_can": "nhà nguyên căn",

    "chung_cu": "chung cư",

    "can_ho_mini": "chung cư mini",

    "phong_tro": "phòng trọ"
}


# ============================================================
# 5. HOP NHAT VA KIEM CHUNG KET QUA
# ============================================================

def merge_response(
    result,
    response,
    payload,
    *,
    text
):

    # Tao ban sao, khong thay doi ket qua goc
    merged = dict(result)

    added_fields = []

    missing = get_missing_fields(
        result
    )

    for field in ALLOWED_FIELDS:

        # Chi bo sung truong con thieu
        if field not in missing:

            continue

        # Chi bo sung truong da duoc yeu cau
        if field not in payload["missing_fields"]:

            continue

        value = getattr(
            response,
            field
        )

        # Khong bo sung gia tri null
        if value is None:

            continue

        evidence = response.evidence.get(
            field
        )

        allowed_evidence = payload[
            "evidence"
        ].get(field, [])

        # Commit 14 - Evidence Validation
        #
        # 1. Bang chung thuoc payload duoc phep
        # 2. Bang chung co trong van ban goc
        #    sau chuan hoa
        # 3. Gia tri phu hop voi bang chung
        # 4. Ngu canh hop le
        # 5. Khong co gia tri mau thuan
        if not validate_evidence(

            field=field,

            value=value,

            evidence=evidence,

            original_text=text,

            allowed_evidence=allowed_evidence
        ):

            continue

        # Chuyen ma API thanh nhan noi bo
        if field == "property_type":

            value = PROPERTY_LABELS[value]

        # Chi cap nhat sau khi kiem chung
        merged[field] = value

        added_fields.append(field)

    return merged, added_fields


# ============================================================
# 6. MOCK API DE KIEM THU OFFLINE
# ============================================================

class MockGeminiClient:

    def __init__(self, response=None):

        self.response = response or {}

        self.calls = 0

    def complete(
        self,
        payload,
        response_model
    ):

        self.calls += 1

        return response_model.model_validate(
            self.response
        )


# ============================================================
# 7. CHAY TANG 3 BANG MOCK API
# ============================================================

def apply_mock_fallback(
    text,
    result,
    mock_client
):

    # Giu nguyen ket qua tang 1 va tang 2
    original = dict(result)

    metadata = {

        "status": "skipped",

        "mock_calls": 0,

        "gemini_calls": 0,

        "added_fields": []
    }

    try:

        # Chuan bi payload da loc du lieu
        payload = prepare_request(
            text,
            result
        )

        # Khong goi mock neu khong co
        # truong nao du dieu kien
        if not payload["missing_fields"]:

            return original, metadata

        # Thong ke luot goi gia lap
        metadata["mock_calls"] = 1

        # Nhan phan hoi gia lap
        response = mock_client.complete(

            payload=payload,

            response_model=GeminiResponse
        )

        # Kiem tra schema phan hoi
        response = GeminiResponse.model_validate(
            response
        )

        # Commit 14:
        # Truyen van ban goc vao bo kiem chung
        merged, added_fields = merge_response(

            original,

            response,

            payload,

            text=text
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

        # Neu tang 3 loi, giu nguyen
        # ket qua Regex va Underthesea
        metadata["status"] = "error"

        # Chi ghi loai loi
        # Khong ghi payload hay du lieu ca nhan
        metadata["error_type"] = (
            type(error).__name__
        )

        return original, metadata


# ============================================================
# 8. PIPELINE BA TANG GIA LAP
# ============================================================

def extract_with_mock(
    text,
    mock_client,
    backend=None
):

    text = text or ""

    # Tang 1 - Regex
    # Tang 2 - Underthesea
    result = extract_with_nlp(

        text,

        backend=backend
    )

    # Tang 3 - Mock API
    # Ket hop Evidence Validation
    result, metadata = apply_mock_fallback(

        text,

        result,

        mock_client
    )

    return {

        **result,

        "llm_metadata": metadata
    }


# ============================================================
# 9. CHAY THU CHUONG TRINH
# ============================================================

if __name__ == "__main__":

    sample = (

        "Phòng trọ 25m2, "

        "giá ba triệu rưỡi, 1PN."
    )

    # --------------------------------------------------------
    # Truong hop 1:
    # Gia tri dung voi bang chung
    # --------------------------------------------------------

    valid_mock = MockGeminiClient({

        "price_vnd": 3500000,

        "evidence": {

            "price_vnd": "ba trieu ruoi"

        }
    })

    valid_result = extract_with_mock(

        sample,

        valid_mock
    )

    valid_output = {

        "api_result":
            normalize_api_response(
                valid_result
            ),

        "llm_metadata":
            valid_result["llm_metadata"]
    }

    print("=" * 60)

    print(
        "TEST 1 - GIA TRI HOP LE"
    )

    print("=" * 60)

    print(
        json.dumps(

            valid_output,

            ensure_ascii=False,

            indent=4
        )
    )

    # --------------------------------------------------------
    # Truong hop 2:
    # Gia tri sai so voi bang chung
    # --------------------------------------------------------

    invalid_mock = MockGeminiClient({

        "price_vnd": 5000000,

        "evidence": {

            "price_vnd": "ba trieu ruoi"

        }
    })

    invalid_result = extract_with_mock(

        sample,

        invalid_mock
    )

    invalid_output = {

        "api_result":
            normalize_api_response(
                invalid_result
            ),

        "llm_metadata":
            invalid_result["llm_metadata"]
    }

    print("=" * 60)

    print(
        "TEST 2 - GIA TRI KHONG HOP LE"
    )

    print("=" * 60)

    print(
        json.dumps(

            invalid_output,

            ensure_ascii=False,

            indent=4
        )
    )
