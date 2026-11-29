
import phonenumbers

from extractor import extract_information
from preprocessing import normalize_text


def test_normalize():
    result = normalize_text("CCMN 2PN 1WC 35m²")

    assert result == (
        "chung cư mini 2 phòng ngủ "
        "1 nhà vệ sinh 35m2"
    )


def test_price_short():
    result = extract_information("Giá 7tr5/tháng")
    assert result["price_vnd"] == 7500000


def test_price_decimal():
    result = extract_information("Giá 3,5 triệu/tháng")
    assert result["price_vnd"] == 3500000


def test_price_thousand():
    result = extract_information("Giá 750k/tháng")
    assert result["price_vnd"] == 750000


def test_area():
    result = extract_information("Diện tích 45m²")
    assert result["area_m2"] == 45.0


def test_bedrooms():
    result = extract_information("Căn hộ 2PN")
    assert result["bedrooms"] == 2


def test_bathrooms():
    result = extract_information("Căn hộ 2PN 1WC")
    assert result["bathrooms"] == 1


def test_property_type():
    result = extract_information("Cho thuê CCMN")
    assert result["property_type"] == "chung cư mini"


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


def test_missing_information():
    result = extract_information("Cho thuê nhà")

    assert result["price_vnd"] is None
    assert result["area_m2"] is None
    assert result["phone"] is None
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