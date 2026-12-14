
import phonenumbers

from extractor import extract_information
from preprocessing import normalize_text


# Kiem thu chuan hoa van ban
def test_normalize():
    result = normalize_text("CCMN 2PN 1WC 35m²")

    assert result == (
        "chung cư mini 2 phòng ngủ "
        "1 nhà vệ sinh 35m2"
    )


# Kiem thu gia thue
def test_price_short():
    result = extract_information("Giá 7tr5/tháng")
    assert result["price_vnd"] == 7500000


def test_price_decimal():
    result = extract_information("Giá 3,5 triệu/tháng")
    assert result["price_vnd"] == 3500000


def test_price_thousand():
    result = extract_information("Giá 750k/tháng")
    assert result["price_vnd"] == 750000


# Kiem thu dien tich
def test_area():
    result = extract_information("Diện tích 45m²")
    assert result["area_m2"] == 45.0


# Kiem thu so phong ngu
def test_bedrooms():
    result = extract_information("Căn hộ 2PN")
    assert result["bedrooms"] == 2


# Kiem thu so nha ve sinh
def test_bathrooms():
    result = extract_information("Căn hộ 2PN 1WC")
    assert result["bathrooms"] == 1


# Kiem thu loai bat dong san
def test_property_type():
    result = extract_information("Cho thuê CCMN")
    assert result["property_type"] == "chung cư mini"


# Kiem thu so dien thoai
def test_phone():

    example = phonenumbers.example_number_for_type(
        "VN", phonenumbers.PhoneNumberType.MOBILE
    )

    phone = phonenumbers.format_number(
        example,
        phonenumbers.PhoneNumberFormat.NATIONAL
    )

    expected = phonenumbers.format_number(
        example,
        phonenumbers.PhoneNumberFormat.E164
    )

    result = extract_information(f"Liên hệ {phone}")

    assert result["phone"] == expected


# Kiem thu du lieu bi thieu
def test_missing_information():
    result = extract_information("Cho thuê nhà")

    assert result["price_vnd"] is None
    assert result["area_m2"] is None
    assert result["phone"] is None


# Commit 05 - Kiem thu gia tien day du
def test_price_full_format():
    result = extract_information(
        "Giá 7.500.000 đồng/tháng"
    )

    assert result["price_vnd"] == 7500000


def test_price_vnd():
    result = extract_information(
        "Giá 5.000.000 VNĐ"
    )

    assert result["price_vnd"] == 5000000


def test_price_without_separator():
    result = extract_information(
        "Giá 3500000đ/tháng"
    )

    assert result["price_vnd"] == 3500000


# Commit 06 - Kiem thu khoang gia
def test_price_range_short():
    result = extract_information(
        "Giá 3-5tr/tháng"
    )

    assert result["price_min_vnd"] == 3000000
    assert result["price_max_vnd"] == 5000000
    assert result["price_vnd"] is None


def test_price_range_full_unit():
    result = extract_information(
        "Giá 3tr - 5tr"
    )

    assert result["price_min_vnd"] == 3000000
    assert result["price_max_vnd"] == 5000000


def test_price_range_from_to():
    result = extract_information(
        "Giá từ 4 đến 6 triệu"
    )

    assert result["price_min_vnd"] == 4000000
    assert result["price_max_vnd"] == 6000000


def test_price_range_decimal():
    result = extract_information(
        "Giá 3,5 - 4,5 triệu"
    )

    assert result["price_min_vnd"] == 3500000
    assert result["price_max_vnd"] == 4500000


def test_price_range_abbreviation():
    result = extract_information(
        "Giá 7tr5 - 9tr"
    )

    assert result["price_min_vnd"] == 7500000
    assert result["price_max_vnd"] == 9000000


def test_price_range_thousand():
    result = extract_information(
        "Giá 800k - 950k"
    )

    assert result["price_min_vnd"] == 800000
    assert result["price_max_vnd"] == 950000


def test_invalid_price_range():
    result = extract_information(
        "Giá 8tr - 3tr"
    )

    assert result["price_min_vnd"] is None
    assert result["price_max_vnd"] is None
    assert result["price_vnd"] is None


def test_fixed_price_compatibility():
    result = extract_information(
        "Giá 5tr/tháng"
    )

    assert result["price_vnd"] == 5000000
    assert result["price_min_vnd"] is None
    assert result["price_max_vnd"] is None


# Commit 07 - Kiem thu dien tich mo rong
def test_area_with_space():
    result = extract_information(
        "Diện tích 35 m2"
    )

    assert result["area_m2"] == 35.0


def test_area_decimal():
    result = extract_information(
        "Diện tích 35,5m2"
    )

    assert result["area_m2"] == 35.5


def test_area_full_text():
    result = extract_information(
        "Diện tích 35 mét vuông"
    )

    assert result["area_m2"] == 35.0


def test_area_caret():
    result = extract_information(
        "Diện tích 35 m^2"
    )

    assert result["area_m2"] == 35.0


def test_area_abbreviation():
    result = extract_information(
        "DT: 35m"
    )

    assert result["area_m2"] == 35.0


def test_area_range_short():
    result = extract_information(
        "Phòng trọ 30-40m2"
    )

    assert result["area_min_m2"] == 30.0
    assert result["area_max_m2"] == 40.0
    assert result["area_m2"] is None


def test_area_range_full_unit():
    result = extract_information(
        "Diện tích 30m2 - 45m2"
    )

    assert result["area_min_m2"] == 30.0
    assert result["area_max_m2"] == 45.0
    assert result["area_m2"] is None


def test_area_range_from_to():
    result = extract_information(
        "Diện tích từ 25 đến 35 mét vuông"
    )

    assert result["area_min_m2"] == 25.0
    assert result["area_max_m2"] == 35.0


def test_invalid_area_range():
    result = extract_information(
        "Diện tích 45-30m2"
    )

    assert result["area_min_m2"] is None
    assert result["area_max_m2"] is None
    assert result["area_m2"] is None


def test_fixed_area_compatibility():
    result = extract_information(
        "Diện tích 50m2"
    )

    assert result["area_m2"] == 50.0
    assert result["area_min_m2"] is None
    assert result["area_max_m2"] is None


def test_distance_not_area():
    result = extract_information(
        "Nhà cách đường lớn 35m"
    )

    assert result["area_m2"] is None


def test_dimensions_not_area():
    result = extract_information(
        "Diện tích: 5m x 10m"
    )

    assert result["area_m2"] is None
