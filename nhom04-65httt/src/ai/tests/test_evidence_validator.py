
import pytest

from evidence_validator import (
    parse_evidence,
    get_verified_evidence,
    validate_evidence
)

from gemini_extractor import (
    MockGeminiClient,
    apply_mock_fallback
)


# ============================================================
# 1. KIEM TRA CHUAN HOA BANG CHUNG (13 TEST)
# ============================================================

@pytest.mark.parametrize(
    "field, evidence, expected",
    [
        ("price_vnd", "ba trieu ruoi", 3500000),
        ("price_vnd", "7tr5", 7500000),
        ("price_vnd", "3,5 trieu", 3500000),
        ("price_vnd", "800k", 800000),
        ("price_vnd", "hai trieu", 2000000),
        ("area_m2", "25m2", 25.0),
        ("area_m2", "35,5 met vuong", 35.5),
        ("bedrooms", "hai phong ngu", 2),
        ("bedrooms", "3pn", 3),
        ("bedrooms", "1,5 phong ngu", None),
        ("property_type", "ccmn", "can_ho_mini"),
        ("property_type", "phong tro", "phong_tro"),
        ("property_type", "duplex", None)
    ]
)
def test_parse_evidence(
    field,
    evidence,
    expected
):

    assert parse_evidence(
        field,
        evidence
    ) == expected


# ============================================================
# 2. KIEM CHUNG VAN BAN GOC (17 TEST)
# ============================================================

@pytest.mark.parametrize(
    "field, text, evidence, value, expected",
    [
        (
            "price_vnd",
            "Giá ba triệu rưỡi",
            "ba trieu ruoi",
            3500000,
            True
        ),
        (
            "price_vnd",
            "Giá ba triệu rưỡi",
            "ba trieu ruoi",
            5000000,
            False
        ),
        (
            "price_vnd",
            "Tiền cọc ba triệu",
            "ba trieu",
            3000000,
            False
        ),
        (
            "price_vnd",
            "Giá 3-5 triệu",
            "5 trieu",
            5000000,
            False
        ),
        (
            "price_vnd",
            "Giá từ 3 triệu",
            "3 trieu",
            3000000,
            False
        ),
        (
            "price_vnd",
            "Giá 800k/ngày",
            "800k",
            800000,
            False
        ),
        (
            "price_vnd",
            "Giá 3tr; giá 4tr",
            "3tr",
            3000000,
            False
        ),
        (
            "area_m2",
            "Diện tích 25m2",
            "25m2",
            25.0,
            True
        ),
        (
            "area_m2",
            "Diện tích 25m2",
            "25m2",
            30.0,
            False
        ),
        (
            "area_m2",
            "Diện tích 25-30m2",
            "30m2",
            30.0,
            False
        ),
        (
            "bedrooms",
            "Căn hộ hai phòng ngủ",
            "hai phong ngu",
            2,
            True
        ),
        (
            "bedrooms",
            "Căn hộ hai phòng ngủ",
            "hai phong ngu",
            3,
            False
        ),
        (
            "bedrooms",
            "2-3 phòng ngủ",
            "3 phong ngu",
            3,
            False
        ),
        (
            "property_type",
            "Cho thuê phòng trọ",
            "phong tro",
            "phong_tro",
            True
        ),
        (
            "property_type",
            "Gần chung cư",
            "chung cu",
            "chung_cu",
            False
        ),
        (
            "property_type",
            "Nhà nguyên căn hoặc phòng trọ",
            "phong tro",
            "phong_tro",
            False
        ),
        (
            "price_vnd",
            "Cho thuê gấp",
            "ba trieu",
            3000000,
            False
        )
    ]
)
def test_validate_evidence(
    field,
    text,
    evidence,
    value,
    expected
):

    assert validate_evidence(
        field=field,
        value=value,
        evidence=evidence,
        original_text=text,
        allowed_evidence=[evidence]
    ) == expected


# ============================================================
# 3. TU CHOI BANG CHUNG NGOAI PAYLOAD
# ============================================================

def test_evidence_not_allowed():

    assert not validate_evidence(
        field="price_vnd",
        value=3000000,
        evidence="ba trieu",
        original_text="Giá ba triệu",
        allowed_evidence=[]
    )


# ============================================================
# 4. KIEM TRA KIEU DU LIEU BOOLEAN
# ============================================================

def test_reject_boolean():

    assert not validate_evidence(
        field="bedrooms",
        value=True,
        evidence="1pn",
        original_text="1PN",
        allowed_evidence=["1pn"]
    )


# ============================================================
# 5. KIEM TRA BANG CHUNG TRUNG LAP
# ============================================================

def test_duplicate_consistent_evidence():

    result = get_verified_evidence(
        "Giá 3tr; giá 3tr",
        "price_vnd"
    )

    assert result == {
        "3tr": 3000000
    }


# ============================================================
# 6. TU CHOI GIA TRI MOCK KHONG CHINH XAC
# ============================================================

def test_reject_wrong_mock_value():

    original = {
        "price_vnd": None
    }

    mock = MockGeminiClient({

        "price_vnd": 5000000,

        "evidence": {

            "price_vnd": "ba trieu ruoi"

        }
    })

    merged, metadata = apply_mock_fallback(
        "Giá ba triệu rưỡi",
        original,
        mock
    )

    assert merged["price_vnd"] is None

    assert metadata["added_fields"] == []

    assert metadata["status"] == "no_new_fields"


# ============================================================
# 7. CHAP NHAN GIA TRI MOCK HOP LE
# ============================================================

def test_accept_verified_mock_value():

    original = {
        "price_vnd": None
    }

    mock = MockGeminiClient({

        "price_vnd": 3500000,

        "evidence": {

            "price_vnd": "ba trieu ruoi"

        }
    })

    merged, metadata = apply_mock_fallback(
        "Giá ba triệu rưỡi",
        original,
        mock
    )

    assert merged["price_vnd"] == 3500000

    assert metadata["added_fields"] == [
        "price_vnd"
    ]

    assert metadata["gemini_calls"] == 0


# ============================================================
# 8. CAI TIEN KIEM TRA NGU CANH (14 TEST)
# ============================================================

@pytest.mark.parametrize(
    "field, text, evidence, value, expected",
    [
        (
            "price_vnd",
            "Chính chủ cho thuê phòng đẹp giá ba triệu rưỡi",
            "ba trieu ruoi",
            3500000,
            True
        ),
        (
            "price_vnd",
            "Cho thuê phòng giá chỉ ba triệu",
            "ba trieu",
            3000000,
            True
        ),
        (
            "price_vnd",
            "Giá ba triệu rưỡi/tháng bao phí dịch vụ",
            "ba trieu ruoi",
            3500000,
            True
        ),
        (
            "price_vnd",
            "Cho thuê phòng đẹp giá ba triệu",
            "ba trieu",
            5000000,
            False
        ),
        (
            "price_vnd",
            "Tiền cọc giá ba triệu",
            "ba trieu",
            3000000,
            False
        ),
        (
            "price_vnd",
            "Tiền điện giá 800k",
            "800k",
            800000,
            False
        ),
        (
            "price_vnd",
            "Phòng đẹp giá từ ba triệu",
            "ba trieu",
            3000000,
            False
        ),
        (
            "price_vnd",
            "Phòng đẹp giá 3-5 triệu",
            "5 trieu",
            5000000,
            False
        ),
        (
            "bedrooms",
            "Căn hộ đầy đủ nội thất hai phòng ngủ",
            "hai phong ngu",
            2,
            True
        ),
        (
            "bedrooms",
            "Căn hộ hai phòng ngủ 1WC",
            "hai phong ngu",
            2,
            True
        ),
        (
            "bedrooms",
            "Căn hộ khoảng hai phòng ngủ",
            "hai phong ngu",
            2,
            False
        ),
        (
            "bedrooms",
            "Căn hộ không có hai phòng ngủ",
            "hai phong ngu",
            2,
            False
        ),
        (
            "bedrooms",
            "Căn hộ 2-3 phòng ngủ",
            "3 phong ngu",
            3,
            False
        ),
        (
            "bedrooms",
            "Gần căn hộ hai phòng ngủ",
            "hai phong ngu",
            2,
            False
        )
    ]
)
def test_improved_context_validation(
    field,
    text,
    evidence,
    value,
    expected
):

    assert validate_evidence(
        field=field,
        value=value,
        evidence=evidence,
        original_text=text,
        allowed_evidence=[evidence]
    ) == expected
