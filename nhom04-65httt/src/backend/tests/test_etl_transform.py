from etl.normalize import NHA_NGUYEN_CAN, PHONG_TRO
from etl.quality import compute_quality
from etl.transform import MISSING_PRICE, OUT_OF_HANOI, transform

PT_JSONLD = {
    "@type": "Hostel",
    "name": "Cho thuê phòng trọ khép kín",
    "description": "Phòng trọ khép kín, LH 0912 345 678",
    "url": "https://phongtro123.com/phong-pr1.html",
    "priceRange": "2500000",
    "telephone": "0912345678",
    "address": {"streetAddress": "Số 76, ngõ 70, Phường Yên Sở, Hà Nội", "addressLocality": "Hà Nội"},
}
PT_DETAIL = {
    "title": "Cho thuê phòng trọ khép kín",
    "price_text": "2.5 triệu/tháng",
    "area_text": None,
    "posted_at_text": "Chủ Nhật, 10:40 06/12/2026",
    "description": "Phòng 25m2, 1PN. Gọi 0912345678 hoặc 0987.654.321",
    "breadcrumb": ["Cho thuê phòng trọ", "Cho thuê phòng trọ Quận Hoàng Mai, Hà Nội"],
    "poster": {"author_id": "92150", "name": "Chủ Nhà", "n_listings": 1},
}

CT_AD = {
    "list_id": 133282956, "url": "https://www.chotot.com/133282956.htm",
    "subject": "Chính chủ cho thuê nhà riêng 5 tầng", "body": "Nhà 45m2, liên hệ trực tiếp",
    "category": 1020, "price": 15_000_000, "size": 45, "rooms": 4, "number_of_images": 6,
    "region_name": "Hà Nội", "area_name": "Quận Tây Hồ", "ward_name": "Phường Xuân La",
    "street_name": "Đường Lạc Long Quân", "list_time": 1796533724000,
    "account_id": 21767441, "full_name": "Nguyễn A", "company_ad": True,
}


def test_phongtro123_ghep_jsonld_va_chi_tiet():
    rec = transform("phongtro123", "1", [PT_JSONLD, {"jsonld": PT_JSONLD, "detail": PT_DETAIL}])
    assert rec.reject_reason is None
    assert rec.price_vnd == 2_500_000
    assert rec.area_m2 == 25.0 and rec.area_from_text
    assert rec.price_per_m2 == 100_000
    assert rec.bedrooms == 1
    assert rec.property_type_key == PHONG_TRO
    assert rec.location.ward_new == "Phường Yên Sở"
    assert rec.location.district_old == "Quận Hoàng Mai"
    assert rec.phones == ["+84912345678", "+84987654321"]   # SĐT chính đứng đầu, không trùng
    assert rec.poster.source_poster_id == "92150"


def test_phongtro123_chi_co_jsonld():
    rec = transform("phongtro123", "1", [PT_JSONLD])
    assert rec.price_vnd == 2_500_000 and rec.poster.source_poster_id is None
    assert rec.primary_phone == "+84912345678"


def test_chotot():
    rec = transform("chotot", "133282956", [CT_AD])
    assert rec.reject_reason is None
    assert rec.property_type_key == NHA_NGUYEN_CAN
    assert rec.area_m2 == 45 and rec.bedrooms == 4 and rec.n_images == 6
    assert rec.location.ward_new == "Phường Xuân Đỉnh"
    assert rec.location.district_old == "Quận Tây Hồ"
    assert rec.phones == []
    assert rec.poster.source_poster_id == "21767441" and rec.poster.is_company_ad


def test_loai_tin_thieu_gia_va_ngoai_ha_noi():
    assert transform("chotot", "x", [{**CT_AD, "price": None, "price_string": "Thỏa thuận"}]).reject_reason == MISSING_PRICE
    assert transform("chotot", "y", [{**CT_AD, "region_name": "Tp Hồ Chí Minh"}]).reject_reason == OUT_OF_HANOI


def test_compute_quality():
    recs = [
        transform("chotot", "1", [CT_AD]),
        transform("chotot", "2", [{**CT_AD, "price": None, "size": None, "body": "nhà đẹp"}]),
    ]
    rows = {r["field_name"]: r for r in compute_quality(recs)}
    assert rows["*"]["n_total"] == 2 and rows["*"]["n_invalid"] == 1
    assert rows["price_vnd"]["n_missing"] == 1
    assert rows["area_m2"]["n_missing"] == 1
    assert rows["phone"]["n_missing"] == 2
    assert rows["reject:missing_price"]["n_invalid"] == 1


def test_compute_quality_luot_khong_co_tin_moi_van_co_dong():
    rows = compute_quality([], sources=["chotot", "phongtro123"])
    assert [(r["source"], r["field_name"], r["n_total"]) for r in rows] == [
        ("chotot", "*", 0), ("phongtro123", "*", 0)]


def test_tin_ha_noi_chi_co_ten_duong_khong_bi_loai():
    jl = {**PT_JSONLD, "address": {"streetAddress": "Phố Cự Lộc, Hà Nội", "addressLocality": "Hà Nội"}}
    rec = transform("phongtro123", "3", [jl])
    assert rec.reject_reason is None and rec.location is None

    detail = {**PT_DETAIL, "breadcrumb": ["Cho thuê phòng trọ", "Cho thuê phòng trọ Quận Thanh Xuân, Hà Nội"]}
    rec = transform("phongtro123", "3", [{"jsonld": jl, "detail": detail}])
    assert rec.location.ward_new == "Chưa xác định"
    assert rec.location.district_old == "Quận Thanh Xuân"


def test_cach_lay_du_lieu():
    # Chợ Tốt ghi sẵn diện tích, số phòng, danh mục -> cho sẵn
    rec = transform("chotot", "1", [CT_AD])
    assert rec.extract_method == "cho_san" and rec.text_fields == set()
    # Thiếu số phòng và diện tích ở trường cấu trúc, mô tả có ghi -> từ khóa / regex
    rec = transform("chotot", "2", [{**CT_AD, "rooms": None, "size": None, "body": "Nhà 45m2, 3pn"}])
    assert rec.extract_method == "tu_khoa" and rec.text_fields == {"area", "bedrooms"}
    # Phongtro123: diện tích, số phòng ngủ lấy từ mô tả
    rec = transform("phongtro123", "3", [{"jsonld": PT_JSONLD, "detail": PT_DETAIL}])
    assert rec.extract_method == "tu_khoa" and {"area", "bedrooms"} <= rec.text_fields
    rec.ai_filled = True
    assert rec.extract_method == "ai"
