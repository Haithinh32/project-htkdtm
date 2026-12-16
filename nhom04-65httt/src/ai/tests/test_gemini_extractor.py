
import pytest

from pydantic import ValidationError

from privacy_filter import build_safe_payload

from gemini_extractor import (
    GeminiResponse,
    MockGeminiClient,
    get_missing_fields,
    prepare_request,
    apply_mock_fallback
)


def empty_result():

    return {

        "price_vnd": None,

        "area_m2": None,

        "property_type": None,

        "bedrooms": None
    }


# 1. Kiem tra schema hop le
def test_valid_schema():

    result = GeminiResponse(
        price_vnd=3500000,
        area_m2=25.0,
        property_type="phong_tro",
        bedrooms=1
    )

    assert result.price_vnd == 3500000

    assert result.bedrooms == 1


# 2. Tu choi du lieu khong hop le
@pytest.mark.parametrize(
    "data",
    [
        {"price_vnd": -1},
        {"price_vnd": True},
        {"area_m2": 0},
        {"bedrooms": -2},
        {"property_type": "biet_thu"},
        {"phone": "1234567890"}
    ]
)
def test_invalid_schema(data):

    with pytest.raises(ValidationError):

        GeminiResponse.model_validate(
            data
        )


# 3. Khong dua du lieu ca nhan vao payload
def test_privacy_filter():

    text = (
        "Chủ nhà Nguyễn Văn A, "
        "SĐT 0900000000, "
        "email test@example.com, "
        "địa chỉ số 123 đường A, "
        "phòng trọ 25m2, "
        "giá ba triệu rưỡi."
    )

    payload = build_safe_payload(
        text,
        [
            "price_vnd",
            "area_m2",
            "property_type"
        ]
    )

    output = str(payload).lower()

    assert "nguyen van a" not in output

    assert "0900000000" not in output

    assert "example.com" not in output

    assert "123" not in output

    assert "25m2" in output


# 4. Xac dinh truong con thieu
def test_missing_fields():

    result = {

        "price_vnd": 3500000,

        "area_m2": None,

        "property_type": "phòng trọ",

        "bedrooms": None
    }

    assert get_missing_fields(result) == [
        "area_m2",
        "bedrooms"
    ]


# 5. Khong chuyen khoang gia thanh gia co dinh
def test_preserve_price_range():

    result = empty_result()

    result["price_min_vnd"] = 3000000

    result["price_max_vnd"] = 5000000

    assert (
        "price_vnd"
        not in get_missing_fields(result)
    )


# 6. Khong tao yeu cau neu thieu bang chung
def test_no_evidence():

    payload = prepare_request(
        "Cho thuê gấp",
        empty_result()
    )

    assert payload["missing_fields"] == []


# 7. Khong goi mock khi da day du
def test_skip_complete_result():

    result = {

        "price_vnd": 3500000,

        "area_m2": 25.0,

        "property_type": "phòng trọ",

        "bedrooms": 1
    }

    mock = MockGeminiClient()

    merged, metadata = apply_mock_fallback(
        "Phòng trọ 25m2",
        result,
        mock
    )

    assert merged == result

    assert mock.calls == 0

    assert metadata["status"] == "skipped"


# 8. Bo sung gia tri con thieu
def test_fill_missing_price():

    result = empty_result()

    mock = MockGeminiClient({

        "price_vnd": 3500000,

        "evidence": {

            "price_vnd": "ba trieu ruoi"
        }
    })

    merged, metadata = apply_mock_fallback(
        "Giá ba triệu rưỡi",
        result,
        mock
    )

    assert merged["price_vnd"] == 3500000

    assert result["price_vnd"] is None

    assert metadata["added_fields"] == [
        "price_vnd"
    ]

    assert mock.calls == 1


# 9. Khong ghi de ket qua Regex
def test_no_overwrite():

    result = empty_result()

    result["price_vnd"] = 3500000

    mock = MockGeminiClient({

        "price_vnd": 9000000,

        "area_m2": 25.0,

        "evidence": {

            "area_m2": "25m2"
        }
    })

    merged, metadata = apply_mock_fallback(
        "Phòng 25m2, giá 3tr5",
        result,
        mock
    )

    assert merged["price_vnd"] == 3500000

    assert merged["area_m2"] == 25.0

    assert metadata["added_fields"] == [
        "area_m2"
    ]


# 10. Tu choi bang chung khong ton tai
def test_reject_invalid_evidence():

    mock = MockGeminiClient({

        "price_vnd": 3500000,

        "evidence": {

            "price_vnd": "nam trieu"
        }
    })

    merged, metadata = apply_mock_fallback(
        "Giá ba triệu",
        empty_result(),
        mock
    )

    assert merged["price_vnd"] is None

    assert metadata["added_fields"] == []


# 11. Xu ly loi ma khong mat ket qua cu
def test_invalid_response_fallback():

    result = empty_result()

    mock = MockGeminiClient({

        "price_vnd": -100
    })

    merged, metadata = apply_mock_fallback(
        "Giá ba triệu",
        result,
        mock
    )

    assert merged == result

    assert metadata["status"] == "error"

    assert metadata["gemini_calls"] == 0


# 12. Tang 3 chon giua nhieu ung vien (truoc day luon bi tu choi)
def test_choose_among_candidates():

    text = "Cho thuê phòng, tiền cọc 5tr, giá thuê 3tr5"

    deposit = MockGeminiClient({
        "price_vnd": 5000000,
        "evidence": {"price_vnd": "5tr"}
    })

    merged, metadata = apply_mock_fallback(text, empty_result(), deposit)

    # Tien coc khong phai gia thue
    assert merged["price_vnd"] is None

    rent = MockGeminiClient({
        "price_vnd": 3500000,
        "evidence": {"price_vnd": "3tr5"}
    })

    merged, metadata = apply_mock_fallback(text, empty_result(), rent)

    assert merged["price_vnd"] == 3500000

    assert metadata["added_fields"] == ["price_vnd"]
