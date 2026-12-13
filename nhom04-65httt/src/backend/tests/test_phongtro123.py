"""Kiểm thử bộ phân tích HTML Phongtro123 bằng HTML giả lập (không dùng dữ liệu thật)."""
import json

from crawler.phongtro123 import parse_detail, parse_list_page

HOSTEL = {
    "@type": "Hostel",
    "name": "Cho thuê phòng trọ mẫu",
    "url": "https://phongtro123.com/cho-thue-phong-tro-mau-pr123456.html",
    "priceRange": "3000000",
    "telephone": "0900000000",
    "address": {"streetAddress": "Ngõ 1, Phường Láng, Hà Nội"},
}

LIST_HTML = f"""
<html><head>
<script type="application/ld+json">{json.dumps({"@type": "WebPage"})}</script>
<script type="application/ld+json">{json.dumps(HOSTEL, ensure_ascii=False)}</script>
<script type="application/ld+json">{{ hỏng }}</script>
</head></html>
"""

WEBPAGE = {
    "@type": "WebPage",
    "datePublished": "2026-11-01T08:00:00+07:00",
    "breadcrumb": {"itemListElement": [
        {"name": "Cho thuê phòng trọ"},
        {"name": "Cho thuê phòng trọ Quận Đống Đa, Hà Nội"},
    ]},
}

DETAIL_HTML = f"""
<html><head><script type="application/ld+json">{json.dumps(WEBPAGE, ensure_ascii=False)}</script></head>
<body>
<header>
  <div class="badge"><div class="star"></div> Tin VIP 3 </div>
  <h1> Cho thuê phòng trọ mẫu </h1>
  <span class="text-green fs-5">3.5 triệu/tháng</span><span>20 m<sup>2</sup></span>
  <table><tr><td>Ngày đăng:</td><td><time title="Thứ Hai, 08:00 02/11/2026">2 ngày trước</time></td></tr></table>
</header>
<div><h2>Thông tin mô tả</h2><p>Phòng khép kín 20m2.</p><p>Không chung chủ.</p></div>
<div><h2>Nổi bật</h2><div class="row">
  <div><i class="icon green"></i> Có máy lạnh </div>
  <div><i class="icon light"></i> Có gác </div>
</div></div>
<div><h2>Thông tin liên hệ</h2><div class="d-flex">
  <div class="fs-5 fw-medium">Người Đăng Mẫu</div><div author_id="777"></div>
  <div class="fs-8 mt-1">12 tin đăng <span class="dot"></span>Tham gia từ: 01/01/2024</div>
</div></div>
</body></html>
"""


def test_parse_list_page_chi_lay_hostel_va_bo_json_hong():
    items = parse_list_page(LIST_HTML)
    assert len(items) == 1
    assert items[0]["source_id"] == "123456"
    assert items[0]["jsonld"]["priceRange"] == "3000000"


def test_parse_detail_cac_truong_chinh():
    d = parse_detail(DETAIL_HTML)
    assert d["title"] == "Cho thuê phòng trọ mẫu"
    assert d["price_text"] == "3.5 triệu/tháng"
    assert d["area_text"].startswith("20 m")
    assert d["posted_at_text"] == "Thứ Hai, 08:00 02/11/2026"
    assert d["vip_label"] == "Tin VIP 3"
    assert "khép kín" in d["description"]
    assert d["features"] == ["Có máy lạnh"]
    assert d["breadcrumb"][1].startswith("Cho thuê phòng trọ Quận Đống Đa")


def test_parse_detail_nguoi_dang():
    p = parse_detail(DETAIL_HTML)["poster"]
    assert p == {"author_id": "777", "name": "Người Đăng Mẫu", "n_listings": 12, "joined_since": "01/01/2024"}


def test_parse_detail_thieu_nguoi_dang():
    assert parse_detail("<html><body><header></header></body></html>")["poster"] is None
