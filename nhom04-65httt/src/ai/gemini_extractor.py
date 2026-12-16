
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

from evidence_validator import validate_llm_choice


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

        # Kiem chung lua chon cua mo hinh:
        #
        # 1. Bang chung thuoc payload duoc phep
        # 2. Bang chung co trong van ban goc,
        #    dung ngu canh (khong phai tien coc...)
        # 3. Gia tri dung bang gia tri doc tu bang chung
        #
        # Khong dung validate_evidence o day: ham do tu choi
        # moi van ban co nhieu gia tri khac nhau, ma khi chi co
        # mot gia tri thi tang cuc bo M3 da tu dien, nen tang 3
        # khong bao gio bo sung duoc gi. Tang 3 ton tai chinh de
        # CHON giua nhieu ung vien.
        if not validate_llm_choice(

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
# 7B. GEMINI API THAT (TANG 3)
# ============================================================
#
# Chi gui payload cua build_safe_payload: danh sach truong con
# thieu + cac cum bang chung da khong dau (vd "ba trieu ruoi",
# "25 m2"). KHONG gui van ban tho, ten, SDT hay dia chi.
# Moi gia tri Gemini tra ve van phai qua validate_llm_choice
# trong merge_response truoc khi duoc dung.

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "{model}:generateContent"
)

LLM_FIELDS = ALLOWED_FIELDS

PROMPT = (
    "Bạn hỗ trợ bóc tách tin cho thuê nhà tại Hà Nội. Mỗi phần tử có "
    "'missing_fields' và 'evidence': các cụm chữ (đã bỏ dấu) trích từ tin. "
    "Với mỗi trường thiếu, chọn giá trị đúng CHỈ từ các cụm đã cho và chép "
    "nguyên văn cụm đó vào evidence. Không chắc hoặc các cụm mâu thuẫn thì để null.\n"
    "- price_vnd: giá thuê theo THÁNG, đơn vị đồng (vd '3tr5' = 3500000). "
    "Bỏ qua tiền cọc, phí dịch vụ, giá điện nước.\n"
    "- area_m2: diện tích m2 của căn/phòng cho thuê.\n"
    "- property_type: nha_nguyen_can | chung_cu | can_ho_mini | phong_tro "
    "(ccmn, chdv, studio = can_ho_mini).\n"
    "- bedrooms: số phòng ngủ.\n"
    "Trả về đúng một phần tử cho mỗi id.\n\n"
)

_EVIDENCE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        field: {"type": "STRING", "nullable": True}
        for field in LLM_FIELDS
    },
}

RESPONSE_SCHEMA = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "id": {"type": "STRING"},
            "price_vnd": {"type": "INTEGER", "nullable": True},
            "area_m2": {"type": "NUMBER", "nullable": True},
            "property_type": {
                "type": "STRING",
                "nullable": True,
                "enum": list(PROPERTY_LABELS),
            },
            "bedrooms": {"type": "INTEGER", "nullable": True},
            "evidence": _EVIDENCE_SCHEMA,
        },
        "required": ["id"],
    },
}


class GeminiQuotaExhausted(RuntimeError):
    """Het han muc trong ngay: dung, xep tin sang lan chay sau."""


def to_response(item):
    """Chuyen 1 phan tu JSON cua Gemini thanh GeminiResponse (strict)."""

    data = {}

    for field in LLM_FIELDS:

        value = item.get(field)

        # Gemini doi khi tra 3500000.0 cho so nguyen
        if (
            field in ("price_vnd", "bedrooms")
            and isinstance(value, float)
            and value.is_integer()
        ):
            value = int(value)

        data[field] = value

    data["evidence"] = {
        k: v
        for k, v in (item.get("evidence") or {}).items()
        if k in LLM_FIELDS and isinstance(v, str) and v
    }

    return GeminiResponse.model_validate(data)


class GeminiClient:
    """Goi Gemini that, cung giao dien complete() voi MockGeminiClient."""

    def __init__(
        self,
        api_key,
        model="gemini-3.5-flash-lite",
        fallback_model=None,
        *,
        http=None,
        sleep=None,
        min_interval=6.0,
        max_retries=6,
        timeout=60.0
    ):

        import time

        import httpx

        if not api_key:
            raise ValueError("GEMINI_API_KEY is empty")

        self.api_key = api_key

        self.models = [model] + (
            [fallback_model]
            if fallback_model and fallback_model != model
            else []
        )

        self.http = http or httpx.Client(timeout=timeout)

        self.sleep = sleep or time.sleep

        self.clock = time.monotonic

        self.min_interval = min_interval

        self.max_retries = max_retries

        self.calls = 0

        self.last_model = None

        self._last_call = None

    # --------------------------------------------------------

    def _wait_turn(self):

        if self._last_call is not None:

            gap = self.clock() - self._last_call

            if gap < self.min_interval:
                self.sleep(self.min_interval - gap)

        self._last_call = self.clock()

    @staticmethod
    def _retry_delay(resp, attempt):

        try:
            for detail in resp.json()["error"].get("details", []):
                delay = detail.get("retryDelay")
                if delay:
                    return min(120.0, float(delay.rstrip("s")) + 1)
        except (ValueError, KeyError, TypeError, AttributeError):
            pass

        return min(120.0, 30.0 * (attempt + 1))

    @staticmethod
    def _per_day(resp):

        try:
            return "PerDay" in resp.text
        except AttributeError:
            return False

    def generate(self, prompt):
        """Goi generateContent, tra ve danh sach JSON."""

        model_index = 0

        overloads = 0

        for attempt in range(self.max_retries):

            model = self.models[model_index]

            self._wait_turn()

            self.calls += 1

            resp = self.http.post(

                GEMINI_URL.format(model=model),

                headers={"x-goog-api-key": self.api_key},

                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": 0,
                        "responseMimeType": "application/json",
                        "responseSchema": RESPONSE_SCHEMA,
                    },
                },
            )

            if resp.status_code == 200:

                self.last_model = model

                body = resp.json()

                text = body["candidates"][0]["content"]["parts"][0]["text"]

                data = json.loads(text)

                return data if isinstance(data, list) else []

            if resp.status_code == 429:

                if self._per_day(resp):
                    raise GeminiQuotaExhausted("Gemini daily quota exhausted")

                self.sleep(self._retry_delay(resp, attempt))

                continue

            if resp.status_code >= 500:

                overloads += 1

                # Qua tai lien tiep: chuyen sang model du phong
                if overloads >= 2 and model_index + 1 < len(self.models):
                    model_index += 1
                    overloads = 0

                self.sleep(min(60.0, 10.0 * (attempt + 1)))

                continue

            resp.raise_for_status()

        raise RuntimeError("Gemini unavailable after retries")

    def complete_batch(self, payloads):
        """payloads: {id: payload} -> {id: GeminiResponse}."""

        if not payloads:
            return {}

        prompt = PROMPT + json.dumps(

            [{"id": key, **payload} for key, payload in payloads.items()],

            ensure_ascii=False
        )

        out = {}

        for item in self.generate(prompt):

            key = item.get("id") if isinstance(item, dict) else None

            if key not in payloads or key in out:
                continue

            try:
                out[key] = to_response(item)

            except ValueError:
                # Sai schema: bo phan tu nay, giu ket qua cuc bo
                continue

        return out

    def complete(self, payload, response_model=GeminiResponse):

        return self.complete_batch({"0": payload}).get(
            "0",
            response_model()
        )


def client_from_env():
    """GeminiClient neu co GEMINI_API_KEY, nguoc lai None (tang 3 tat)."""

    import os

    key = os.getenv("GEMINI_API_KEY", "").strip()

    if not key:
        return None

    return GeminiClient(

        key,

        os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),

        os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite")
    )


def local_result(text):
    """Ket qua tang 1 + 2 (+ bo sung cuc bo M3) de biet truong nao con thieu."""

    from evaluate_extraction import predict_stages

    raw = extract_with_nlp(text)

    local = predict_stages(text)["M3_verified_local"]

    return raw, local


def extract_llm_batch(items, client, fields=None):
    """Tang 3 theo lo.

    items: [{"id", "text", "fields"?}] (text da che SDT).
    Chi hoi Gemini cac truong: con thieu sau tang 1-2-M3, co bang chung
    trong van ban, va (neu co) nam trong 'fields' ma kho dang thieu.
    Tra ve ({id: {"added": {field: value}, "status": ...}}, metadata).
    """

    results = {}

    payloads = {}

    contexts = {}

    locals_ = {}

    for item in items:

        key = str(item["id"])

        text = item.get("text") or ""

        raw, local = local_result(text)

        # Truong M3 da chot thi khong hoi lai
        known = {
            **raw,
            **{k: v for k, v in local.items() if v is not None}
        }

        payload = prepare_request(text, known)

        wanted = item.get("fields") or fields

        # Tang 1-2 (+M3) da tu tim duoc: tra ve luon, khong can Gemini
        local_found = {
            f: local[f]
            for f in (wanted or LLM_FIELDS)
            if local.get(f) is not None
        }

        if wanted:
            payload["missing_fields"] = [
                f for f in payload["missing_fields"] if f in wanted
            ]

        payload["evidence"] = {
            f: payload["evidence"][f] for f in payload["missing_fields"]
        }

        if not payload["missing_fields"]:

            results[key] = {
                "added": {},
                "local": local_found,
                "status": "local" if local_found else "no_evidence"
            }

            continue

        locals_[key] = local_found

        payloads[key] = payload

        contexts[key] = (text, known)

    metadata = {
        "items": len(items),
        "sent_to_gemini": len(payloads),
        "gemini_calls": 0,
        "model": None,
        "added_fields": 0,
    }

    if not payloads:
        return results, metadata

    before = client.calls

    responses = client.complete_batch(payloads)

    metadata["gemini_calls"] = client.calls - before

    metadata["model"] = getattr(client, "last_model", None)

    for key, payload in payloads.items():

        response = responses.get(key)

        if response is None:

            results[key] = {
                "added": {},
                "local": locals_[key],
                "status": "no_answer"
            }

            continue

        text, known = contexts[key]

        # Cung bo kiem chung voi ban mock (merge_response)
        _, added_fields = merge_response(
            known, response, payload, text=text
        )

        added = {f: getattr(response, f) for f in added_fields}

        metadata["added_fields"] += len(added)

        results[key] = {
            "added": added,
            "local": locals_[key],
            "status": "completed" if added else "rejected_or_null",
        }

    return results, metadata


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
