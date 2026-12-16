
import pytest

from extractor import extract_information


# Commit 09 - Kiem thu gia thue mo rong
@pytest.mark.parametrize(
    "text, expected",
    [
        ("Cho thuê phòng trọ 3tr/tháng", 3000000),
        ("CCMN chỉ 5tr5", 5500000),
        ("Căn hộ studio 4 triệu", 4000000),
        ("Phòng trọ 2,5tr", 2500000),
        ("Cho thuê phòng 750k/tháng", 750000),
        ("Căn hộ 4.500.000đ/tháng", 4500000),
        ("Giá 4,500,000 VND", 4500000),
        ("Phòng trọ 30m2 - 3tr/tháng", 3000000),
        ("Phòng trọ 3tr - 2PN", 3000000),
        ("Phòng trọ giá thuê 3tr, cọc 2tr", 3000000)
    ]
)
def test_extended_price(text, expected):

    result = extract_information(text)

    assert result["price_vnd"] == expected

    assert result["price_min_vnd"] is None

    assert result["price_max_vnd"] is None


# Kiem thu khoang gia khong co tu khoa gia
@pytest.mark.parametrize(
    "text, min_price, max_price",
    [
        (
            "Phòng trọ 3-5tr/tháng",
            3000000,
            5000000
        ),
        (
            "Cho thuê từ 4 đến 6 triệu",
            4000000,
            6000000
        ),
        (
            "CCMN 7tr5 - 9tr",
            7500000,
            9000000
        ),
        (
            "Cho thuê phòng 800k - 950k",
            800000,
            950000
        )
    ]
)
def test_extended_price_range(
    text,
    min_price,
    max_price
):

    result = extract_information(text)

    assert result["price_vnd"] is None

    assert result["price_min_vnd"] == min_price

    assert result["price_max_vnd"] == max_price


# Kiem thu cac truong hop de nhan dien sai
@pytest.mark.parametrize(
    "text",
    [
        "Tiền cọc 2 triệu",
        "Phòng trọ cọc 2 triệu",
        "Phòng trọ giá điện 4k/kWh",
        "Phòng trọ phí dịch vụ 200k",
        "Giá 500k/ngày",
        "Giá 300k/giờ",
        "Giá 3tr/m2",
        "Phòng trọ 3tr/người",
        "Bán căn hộ giá 5 triệu",
        "Giá từ 3 triệu",
        "Phòng trọ dưới 3 triệu",
        "Phòng trọ 3tr hoặc 4tr",
        "Giá 0tr",
        "Giá -3tr",
        "Giá 5tr - 3",
        "Phòng trọ 30m2"
    ]
)
def test_reject_invalid_or_ambiguous_price(text):

    result = extract_information(text)

    assert result["price_vnd"] is None

    assert result["price_min_vnd"] is None

    assert result["price_max_vnd"] is None


@pytest.mark.parametrize("text, expected", [
    ("Phòng trọ 3.300k/tháng", 3300000),
    ("Cho thuê 1.600 k/tháng", 1600000),
    ("Phòng trọ 2,5tr được tặng 500k tháng đầu", 2500000),
    ("Phòng trọ hỗ trợ ngay 1 triệu tiền cọc", None),
    ("Phòng trọ giảm ngay 300k", None),
    ("Phòng trọ 1K 1N", None),
    ("Phòng trọ 1N 1K giá 6.250k/tháng", 6250000),
    ("Phòng trọ điện 2,5k/số", None),
    ("Phòng trọ ngõ 24 Đồng Me", None),
    ("Phòng trọ tại 136 Đ. Tô Hiệu", None),
    ("Cho thuê 1.250k/ng/tháng", None),
    ("Giá 15 triệu/năm", None),
])
def test_price_audit_regressions(text, expected):
    assert extract_information(text)["price_vnd"] == expected
