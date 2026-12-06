"""Chuẩn hóa giá, diện tích, loại hình, ngày đăng."""
import re
from datetime import datetime, timezone, timedelta

from etl.clean import fold

VN_TZ = timezone(timedelta(hours=7))

# ---------------------------------------------------------------- Giá (VNĐ/tháng)
_NUM = r"(\d+(?:[.,]\d+)?)"
# "7tr5", "7 tr 5", "7 triệu 5" -> 7.5 triệu
PRICE_TR_SHORT = re.compile(r"(\d+)\s*(?:tr|trieu)\s*(\d{1,3})(?!\d)")
PRICE_UNIT = re.compile(_NUM + r"\s*(ty|trieu|tr|cu|nghin|ngan|k)\b")
PRICE_RAW = re.compile(r"^\s*(\d[\d.,\s]*)\s*(?:d|vnd|dong)?\s*(?:/\s*thang)?\s*$")
UNIT_VALUE = {"ty": 1_000_000_000, "trieu": 1_000_000, "tr": 1_000_000, "cu": 1_000_000,
              "nghin": 1_000, "ngan": 1_000, "k": 1_000}


def _to_float(s: str) -> float:
    return float(s.replace(",", "."))


def parse_price(value) -> int | None:
    """Đưa giá về VNĐ/tháng. Không hiểu được ("Thỏa thuận") -> None.

    >>> parse_price("7tr5"), parse_price("2.5 triệu/tháng"), parse_price("800k")
    (7500000, 2500000, 800000)
    """
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return int(value) if value > 0 else None
    text = fold(str(value))

    m = PRICE_TR_SHORT.search(text)
    if m:
        whole, frac = m.groups()
        return int((int(whole) + int(frac) / 10 ** len(frac)) * 1_000_000)
    m = PRICE_UNIT.search(text)
    if m:
        return int(round(_to_float(m.group(1)) * UNIT_VALUE[m.group(2)]))
    m = PRICE_RAW.match(text)
    if m:
        digits = re.sub(r"\D", "", m.group(1))
        return int(digits) if digits and int(digits) > 0 else None
    return None


# ---------------------------------------------------------------- Diện tích (m²)
AREA_TEXT = re.compile(_NUM + r"\s*(?:m\s*2|m²|met vuong|m\b)")
AREA_IN_DESC = [
    re.compile(r"(?:dt|dien tich)\s*(?:su dung|san)?\s*:?\s*" + _NUM + r"\s*(?:m\s*2|m²|m\b|met)"),
    re.compile(_NUM + r"\s*(?:m2|m²|met vuong)"),
]
AREA_MIN, AREA_MAX = 5, 1000


def parse_area(value) -> float | None:
    """'25 m 2', '45,5m²', 45 -> m². Ngoài [5, 1000] m² coi là không hợp lệ."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        area = float(value)
    else:
        m = AREA_TEXT.search(fold(str(value)))
        if not m:
            return None
        area = _to_float(m.group(1))
    return area if AREA_MIN <= area <= AREA_MAX else None


def area_from_description(text: str | None) -> float | None:
    """Lấy diện tích từ mô tả (Phongtro123 thiếu trường này ở nhiều tin)."""
    folded = fold(text)
    for pattern in AREA_IN_DESC:
        for m in pattern.finditer(folded):
            area = _to_float(m.group(1))
            if AREA_MIN <= area <= AREA_MAX:
                return area
    return None


def price_per_m2(price: int | None, area: float | None) -> float | None:
    if not price or not area:
        return None
    return round(price / area, 2)


# ---------------------------------------------------------------- Loại hình
NHA_NGUYEN_CAN, CHUNG_CU, CAN_HO_MINI, PHONG_TRO = 1, 2, 3, 4
MINI_KW = ("chung cu mini", "ccmn", "can ho mini", "can ho dich vu", "chdv", "studio", "homestay")
NHA_KW = ("nha nguyen can", "nguyen can", "nha rieng", "nha mat pho", "nha ngo", "cho thue nha")
CHUNG_CU_KW = ("chung cu", "can ho")
TRO_KW = ("phong tro", "nha tro", "o ghep", "phong khep kin", "cho thue phong", "thue phong")
ROOM_WORD = re.compile(r"\bphong\b")
CHOTOT_CATEGORY = {1010: CHUNG_CU, 1020: NHA_NGUYEN_CAN, 1050: PHONG_TRO}


def classify_property_type(title: str | None, description: str | None = None,
                           category_hint: str | int | None = None) -> int | None:
    """Gom về 4 nhóm của dim_property_type.

    Ưu tiên nhận diện "mini/dịch vụ" vì loại này hay bị đăng lẫn trong chung cư hoặc phòng trọ.
    category_hint: mã danh mục Chợ Tốt (1010/1020/1050) hoặc tên danh mục Phongtro123.
    """
    head = fold(title)
    body = fold(description)
    if any(k in head for k in MINI_KW) or any(k in body[:300] for k in MINI_KW[:4]):
        return CAN_HO_MINI
    if isinstance(category_hint, int) and category_hint in CHOTOT_CATEGORY:
        return CHOTOT_CATEGORY[category_hint]
    # Gợi ý có thể là URL (cho-thue-phong-tro-...): đổi gạch nối thành khoảng trắng
    hint = fold(str(category_hint)).replace("-", " ") if category_hint else ""
    for text in (hint, head):
        if not text:
            continue
        if any(k in text for k in TRO_KW):
            return PHONG_TRO
        if any(k in text for k in CHUNG_CU_KW):
            return CHUNG_CU
        if any(k in text for k in NHA_KW):
            return NHA_NGUYEN_CAN
    # Cuối cùng: tiêu đề nói "phòng" (cho nữ thuê phòng, phòng sạch...) -> phòng trọ
    if ROOM_WORD.search(head):
        return PHONG_TRO
    return None


# ---------------------------------------------------------------- Ngày đăng
VN_DATETIME = re.compile(r"(\d{1,2}):(\d{2})\s+(\d{1,2})/(\d{1,2})/(\d{4})")


def parse_posted_at(value) -> datetime | None:
    """Chuỗi 'Chủ Nhật, 10:40 06/12/2026', ISO 8601, hoặc epoch mili giây (Chợ Tốt)."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, tz=VN_TZ)
    text = str(value)
    m = VN_DATETIME.search(text)
    if m:
        hh, mm, d, mo, y = map(int, m.groups())
        return datetime(y, mo, d, hh, mm, tzinfo=VN_TZ)
    try:
        dt = datetime.fromisoformat(text)
        return dt if dt.tzinfo else dt.replace(tzinfo=VN_TZ)
    except ValueError:
        return None
