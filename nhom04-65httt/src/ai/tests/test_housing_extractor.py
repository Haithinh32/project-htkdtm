
import pytest

from extractor import extract_information
from api_contract import extract_for_etl


# 1. Kiem thu so phong ngu
@pytest.mark.parametrize(
    "text, expected",
    [
        ("Căn hộ 2PN", 2),
        ("Chung cư 2 ngủ", 2),
        ("2 phong ngu", 2),
        ("2 bedrooms", 2),
        ("2BR", 2),
        ("Số phòng ngủ: 3", 3),
        ("1 khách 2 ngủ", 2),
        ("Nhà 2 phòng", None),
        ("2-3 phòng ngủ", None),
        ("Studio", None),
        ("2 hoặc 3 PN", None),
        ("2 phòng ngủ - 1 nhà vệ sinh", 2),
        ("2 phòng ngủ, 2PN", 2),
        ("2 phòng ngủ, 3PN", None),
        ("1,5 phòng ngủ", None),
        ("0 phòng ngủ", 0),
        ("Từ 2 phòng ngủ", None),
        ("Phòng ngủ: 2-3", None)
    ]
)
def test_extended_bedrooms(text, expected):

    result = extract_information(text)

    assert result["bedrooms"] == expected


# 2. Kiem thu loai hinh bat dong san
@pytest.mark.parametrize(
    "text, expected",
    [
        ("Cho thuê CCMN", "chung cư mini"),
        ("Căn hộ mini", "chung cư mini"),
        ("CHDV", "căn hộ dịch vụ"),
        ("Studio", "studio"),
        ("Homestay", "chung cư mini"),
        ("Nha rieng", "nhà nguyên căn"),
        ("Nhà mặt phố", "nhà nguyên căn"),
        ("Nhà trong ngõ", "nhà nguyên căn"),
        ("Cho thuê nhà", "nhà nguyên căn"),
        ("Cho thuê nhà trọ", "phòng trọ"),
        ("Ở ghép", "phòng trọ"),
        ("Phòng khép kín", "phòng trọ"),
        ("Cho thuê phòng", "phòng trọ"),
        ("Chung cu", "chung cư"),
        ("Apartment", "căn hộ"),
        ("Cho thuê phòng ngủ", None),
        ("Gần chung cư", None),
        ("Nhà nguyên căn hoặc phòng trọ", None)
    ]
)
def test_extended_property_type(text, expected):

    result = extract_information(text)

    assert result["property_type"] == expected


# 3. Kiem thu tich hop voi API contract
def test_extended_api_contract():

    result = extract_for_etl(
        source="chotot",
        title="Cho thuê nhà riêng",
        text="65m2, 3 ngủ, giá 8tr5"
    )

    assert result == {
        "price_vnd": 8500000,
        "area_m2": 65.0,
        "property_type": "nha_nguyen_can",
        "bedrooms": 3
    }


# 4. Kiem thu loai hinh mini qua API
def test_mini_api_contract():

    result = extract_for_etl(
        source="phongtro123",
        title="Homestay 25m2, 2 ngủ",
        text=""
    )

    assert result["property_type"] == "can_ho_mini"

    assert result["bedrooms"] == 2

    assert result["area_m2"] == 25.0
