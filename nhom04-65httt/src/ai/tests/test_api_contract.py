
import pytest

from extractor import extract_information

from api_contract import (
    normalize_property_type,
    normalize_price,
    normalize_area,
    normalize_bedrooms,
    normalize_api_response,
    extract_for_etl
)


# 1. Kiem thu chuan hoa loai hinh
@pytest.mark.parametrize(
    "value, expected",
    [
        ("nhà nguyên căn", "nha_nguyen_can"),
        ("chung cư", "chung_cu"),
        ("căn hộ", "chung_cu"),
        ("chung cư mini", "can_ho_mini"),
        ("căn hộ dịch vụ", "can_ho_mini"),
        ("studio", "can_ho_mini"),
        ("phòng trọ", "phong_tro"),
        ("biệt thự", None),
        (None, None),
        ("khong_xac_dinh", None)
    ]
)
def test_property_type_mapping(value, expected):

    assert normalize_property_type(value) == expected


# 2. Kiem thu gia tri gia thue
def test_normalize_price():

    assert normalize_price(3500000) == 3500000

    assert normalize_price(0) is None

    assert normalize_price(-1000000) is None

    assert normalize_price(True) is None

    assert normalize_price(None) is None


# 3. Kiem thu gia tri dien tich
def test_normalize_area():

    assert normalize_area(25) == 25.0

    assert normalize_area(25.5) == 25.5

    assert normalize_area(0) is None

    assert normalize_area(-25) is None

    assert normalize_area(float("inf")) is None

    assert normalize_area(float("nan")) is None

    assert normalize_area(True) is None


# 4. Kiem thu so phong ngu
def test_normalize_bedrooms():

    assert normalize_bedrooms(2) == 2

    assert normalize_bedrooms(0) == 0

    assert normalize_bedrooms(-1) is None

    assert normalize_bedrooms(1.5) is None

    assert normalize_bedrooms(True) is None


# 5. Kiem thu cau truc JSON tra ve ETL
def test_api_response_structure():

    result = extract_for_etl(
        source="phongtro123",
        title="Cho thuê phòng trọ",
        text="Phòng 25m2, giá 3tr5, 1PN"
    )

    assert result == {
        "price_vnd": 3500000,
        "area_m2": 25.0,
        "property_type": "phong_tro",
        "bedrooms": 1
    }


# 6. Kiem thu tin dang Chi co tieu de
def test_title_only():

    result = extract_for_etl(
        source="chotot",
        title="CCMN 35m2 5tr5 2PN"
    )

    assert result == {
        "price_vnd": 5500000,
        "area_m2": 35.0,
        "property_type": "can_ho_mini",
        "bedrooms": 2
    }


# 7. Kiem thu tin dang chi co noi dung
def test_description_only():

    result = extract_for_etl(
        source="phongtro123",
        text="Phòng trọ 30m2, giá 4tr, 1PN"
    )

    assert result["price_vnd"] == 4000000

    assert result["area_m2"] == 30.0

    assert result["property_type"] == "phong_tro"

    assert result["bedrooms"] == 1


# 8. Kiem thu du lieu trong
def test_empty_api_input():

    result = extract_for_etl(
        source="chotot",
        title="",
        text=""
    )

    assert result == {
        "price_vnd": None,
        "area_m2": None,
        "property_type": None,
        "bedrooms": None
    }


# 9. Khong chuyen khoang gia thanh gia co dinh
def test_price_and_area_ranges():

    result = extract_for_etl(
        source="chotot",
        title="Phòng trọ 30-40m2",
        text="Giá từ 3 đến 5 triệu/tháng"
    )

    assert result["price_vnd"] is None

    assert result["area_m2"] is None

    assert result["property_type"] == "phong_tro"


# 10. Khong tra gia co dinh khi co mau thuan
def test_conflicting_prices():

    result = extract_for_etl(
        source="chotot",
        title="Phòng trọ giá 3tr",
        text="Giá thuê 4tr/tháng"
    )

    assert result["price_vnd"] is None


# 11. Khong tra cac truong ngoai hop dong
def test_api_field_filtering():

    raw_result = {
        "price_vnd": 3500000,
        "price_min_vnd": None,
        "price_max_vnd": None,
        "area_m2": 25,
        "bedrooms": 1,
        "bathrooms": 1,
        "phone": "[SĐT]",
        "property_type": "phòng trọ"
    }

    result = normalize_api_response(
        raw_result
    )

    assert set(result.keys()) == {
        "price_vnd",
        "area_m2",
        "property_type",
        "bedrooms"
    }


# 12. Bao dam khong anh huong extractor cu
def test_internal_extractor_compatibility():

    result = extract_information(
        "CCMN 35m2, giá 5tr5, 2PN 1WC"
    )

    assert result["price_vnd"] == 5500000

    assert result["area_m2"] == 35.0

    assert result["bedrooms"] == 2

    assert result["bathrooms"] == 1

    assert result["property_type"] == "chung cư mini"
