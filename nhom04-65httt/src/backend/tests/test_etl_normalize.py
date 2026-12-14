from datetime import datetime

import pytest

from etl.address import district_from_text, normalize_location
from etl.clean import clean_text, fold, is_hanoi
from etl.normalize import (CAN_HO_MINI, CHUNG_CU, NHA_NGUYEN_CAN, PHONG_TRO, VN_TZ,
                           area_from_description, classify_property_type, parse_area,
                           parse_posted_at, parse_price, price_per_m2)
from etl.phone import extract_phones, mask_phone, mask_phone_url, normalize_phone, phone_hash


# ------------------------------------------------------------------ Làm sạch
def test_clean_text_bo_html_emoji_va_chuan_hoa_nfc():
    raw = "<p>Phòng&nbsp;đẹp 🔥</p>\n\n<b>Hà  Nội</b>​"
    assert clean_text(raw) == "Phòng đẹp\nHà Nội"
    # "ộ" tổ hợp (o + dấu) phải thành ký tự dựng sẵn
    assert clean_text("Hội") == "Hội"


def test_fold_va_is_hanoi():
    assert fold("Đống Đa") == "dong da"
    assert is_hanoi(None, "Cầu Giấy, Hà Nội") and not is_hanoi("Quận 1, TP HCM")


# ------------------------------------------------------------------ Giá
@pytest.mark.parametrize("text, expected", [
    ("7tr5", 7_500_000),
    ("7 tr 5", 7_500_000),
    ("3tr", 3_000_000),
    ("2.5 triệu/tháng", 2_500_000),
    ("2,5 triệu", 2_500_000),
    ("15 Triệu/tháng", 15_000_000),
    ("800k", 800_000),
    ("900 nghìn/tháng", 900_000),
    ("2500000", 2_500_000),
    ("2.500.000 đ/tháng", 2_500_000),
    (3_500_000, 3_500_000),
    ("Thỏa thuận", None),
    ("", None),
    (0, None),
])
def test_parse_price(text, expected):
    assert parse_price(text) == expected


# ------------------------------------------------------------------ Diện tích
@pytest.mark.parametrize("text, expected", [
    ("25 m 2", 25.0), ("25m2", 25.0), ("45,5 m²", 45.5), (30, 30.0),
    ("2 m2", None), ("5000 m2", None), ("không rõ", None), (None, None),
])
def test_parse_area(text, expected):
    assert parse_area(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("Phòng trọ 25m2 khép kín", 25.0),
    ("Cho thuê nhà DT 45M 5 tầng", 45.0),
    ("Diện tích: 32 m2, có gác", 32.0),
    ("Tầng 2, giá 3tr, 1 phòng ngủ", None),
])
def test_area_from_description(text, expected):
    assert area_from_description(text) == expected


def test_price_per_m2():
    assert price_per_m2(3_000_000, 20) == 150_000
    assert price_per_m2(None, 20) is None and price_per_m2(3_000_000, None) is None


# ------------------------------------------------------------------ Loại hình
@pytest.mark.parametrize("title, desc, hint, expected", [
    ("Cho thuê CCMN Cầu Giấy full đồ", "", None, CAN_HO_MINI),
    ("Căn hộ dịch vụ Kim Mã", "", "Cho thuê căn hộ", CAN_HO_MINI),
    ("Phòng 25m2 khép kín", "", "Cho thuê phòng trọ", PHONG_TRO),
    ("Chính chủ cho thuê nhà riêng 5 tầng", "", 1020, NHA_NGUYEN_CAN),
    ("Cho thuê căn 2PN Times City", "", 1010, CHUNG_CU),
    ("Cho thuê nhà nguyên căn ngõ 12", "", None, NHA_NGUYEN_CAN),
    ("Tin không rõ loại", "", None, None),
])
def test_classify_property_type(title, desc, hint, expected):
    assert classify_property_type(title, desc, hint) == expected


# ------------------------------------------------------------------ Ngày đăng
def test_parse_posted_at():
    expected = datetime(2026, 12, 6, 10, 40, tzinfo=VN_TZ)
    assert parse_posted_at("Chủ Nhật, 10:40 06/12/2026") == expected
    assert parse_posted_at("2026-12-06T10:40:00+07:00") == expected
    assert parse_posted_at(int(expected.timestamp() * 1000)) == expected
    assert parse_posted_at("hôm qua") is None


# ------------------------------------------------------------------ SĐT
@pytest.mark.parametrize("raw, expected", [
    ("0912345678", "+84912345678"),
    ("0912.345.678", "+84912345678"),
    ("+84 912 345 678", "+84912345678"),
    ("84912345678", "+84912345678"),
    ("0243 123 4567", "+842431234567"),   # máy bàn Hà Nội
    ("12345", None),
    ("", None),
])
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected


def test_extract_phones_khong_trung_va_bo_so_gia():
    text = "LH 0912 345 678 hoặc 0912345678, giá 3500000đ, zalo 0987.654.321"
    assert extract_phones(text) == ["+84912345678", "+84987654321"]


def test_phone_hash_co_salt():
    h1 = phone_hash("+84912345678", salt="a")
    assert len(h1) == 64
    assert h1 != phone_hash("+84912345678", salt="b")
    assert "912345678" not in h1



def test_che_sdt_trong_tieu_de_va_url():
    assert mask_phone("Phòng đẹp lh 0912.345.678") == "Phòng đẹp lh [SĐT]"
    url = "https://phongtro123.com/phong-dep-lh-0912345678-pr700879.html"
    assert mask_phone_url(url) == "https://phongtro123.com/phong-dep-lh-sdt-pr700879.html"
    assert mask_phone_url(None) is None
    assert mask_phone_url("https://www.chotot.com/123456.htm") == "https://www.chotot.com/123456.htm"


# ------------------------------------------------------------------ Địa chỉ
def test_district_from_text():
    assert district_from_text("Cho thuê phòng trọ Quận Hoàng Mai, Hà Nội") == "Quận Hoàng Mai"
    assert district_from_text("Phường Yên Sở, Hà Nội") is None


def test_normalize_location_dia_chi_cu_doi_sang_phuong_moi():
    loc = normalize_location("Ngõ 5 Láng Hạ, Phường Thành Công, Quận Ba Đình, Hà Nội")
    assert loc.ward_new == "Phường Ô Chợ Dừa"
    assert loc.district_old == "Quận Ba Đình"


def test_normalize_location_dung_goi_y_cho_tot():
    loc = normalize_location("Đường Lạc Long Quân", ward_hint="Phường Xuân La",
                             district_hint="Quận Tây Hồ")
    assert loc.ward_new == "Phường Xuân Đỉnh" and loc.district_old == "Quận Tây Hồ"


def test_normalize_location_dia_chi_moi_giu_quan_tu_breadcrumb():
    loc = normalize_location("Số 76, Phường Yên Sở, Hà Nội", district_hint="Quận Hoàng Mai")
    assert loc.ward_new == "Phường Yên Sở" and loc.district_old == "Quận Hoàng Mai"


def test_normalize_location_ngoai_ha_noi():
    assert normalize_location("Phường Bến Nghé, Quận 1, TP Hồ Chí Minh") is None
    assert normalize_location(None) is None


@pytest.mark.parametrize("title, hint, expected", [
    ("Cho nữ thuê phòng Cầu Giấy", None, PHONG_TRO),
    ("Phòng sạch điều hòa", None, PHONG_TRO),
    ("Nhà A1 Kim Giang 50m2", "https://phongtro123.com/cho-thue-can-ho-a1-pr1.html", CHUNG_CU),
])
def test_classify_tieu_de_thuc_te(title, hint, expected):
    assert classify_property_type(title, None, hint) == expected
