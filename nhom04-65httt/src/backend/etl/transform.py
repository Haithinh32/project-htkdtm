"""Biến các phiên bản thô của một tin (raw.listing_raw) thành một bản ghi chuẩn.

Không đụng CSDL: dễ kiểm thử. load.py lo phần ghi vào kho.
"""
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from etl.address import Location, district_from_text, normalize_location
from etl.clean import clean_text, fold, is_hanoi
from etl.normalize import (area_from_description, classify_property_type, parse_area,
                           parse_posted_at, parse_price, price_per_m2)
from etl.phone import extract_phones, normalize_phone

EXTRACT_GIVEN, EXTRACT_KEYWORD, EXTRACT_AI = "cho_san", "tu_khoa", "ai"
BEDROOM_RE = re.compile(r"(\d{1,2})\s*(?:pn|phong ngu)\b")

# Lý do loại tin (ghi vào ops.quality_log)
# Trang chi tiết báo "tin đã hết hạn" nhưng không đọc được ngày hết hạn và ngày đăng
EXPIRED_UNKNOWN_DATE = datetime(2000, 1, 1, tzinfo=timezone(timedelta(hours=7)))
MISSING_PRICE = "missing_price"
OUT_OF_HANOI = "out_of_hanoi"


UNKNOWN_WARD = "Chưa xác định"

# Khung Hà Nội để giữ tọa độ nguồn (Chợ Tốt có tin ghi tọa độ sai tỉnh)
HANOI_LAT = (20.53, 21.39)
HANOI_LON = (105.28, 106.03)
# Tên đường/phố trong địa chỉ Phongtro123 (bỏ số nhà, ngõ, ngách) để tra tọa độ theo đường
STREET_RE = re.compile(r"\b((?:Đường|Phố)\s+[^,0-9]+?)\s*(?:,|$)", re.IGNORECASE)


def hanoi_point(lat, lon) -> tuple[float, float] | None:
    """(lat, lon) nếu là số và nằm trong khung Hà Nội, ngược lại None."""
    try:
        la, lo = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if HANOI_LAT[0] <= la <= HANOI_LAT[1] and HANOI_LON[0] <= lo <= HANOI_LON[1]:
        return round(la, 6), round(lo, 6)
    return None


def street_name(address: str | None) -> str | None:
    """'12A Ngõ 34 Đường Khương Trung, Phường ...' -> 'Đường Khương Trung' (không lấy số nhà)."""
    m = STREET_RE.search(address or "")
    if not m:
        return None
    name = re.sub(r"\s+", " ", m.group(1)).strip()
    return name if len(name.split()) >= 2 else None


def _hanoi_location(address, ward_hint=None, district_hint=None) -> Location | None:
    """Tin ở Hà Nội: chuẩn hóa phường; không ra phường nhưng biết quận cũ thì để 'Chưa xác định'."""
    loc = normalize_location(address, ward_hint=ward_hint, district_hint=district_hint)
    if loc is None and district_hint:
        loc = Location("Hà Nội", UNKNOWN_WARD, district_hint, None, None)
    return loc


@dataclass
class PosterInfo:
    source_poster_id: str | None = None
    display_name: str | None = None
    source_active_ads: int | None = None
    is_company_ad: bool | None = None


@dataclass
class ListingRecord:
    source: str
    source_id: str
    url: str | None = None
    title: str | None = None
    description: str | None = None
    price_vnd: int | None = None
    area_m2: float | None = None
    area_from_text: bool = False
    price_per_m2: float | None = None
    bedrooms: int | None = None
    n_images: int | None = None
    property_type_key: int | None = None
    posted_at: datetime | None = None
    expires_at: datetime | None = None   # Phongtro123: "Ngày hết hạn" trên trang chi tiết
    location: Location | None = None
    lat: float | None = None             # tọa độ của tin (Chợ Tốt ghi sẵn); trống thì dùng tâm phường
    lon: float | None = None
    street: str | None = None            # tên đường (không số nhà), để tra tọa độ khi nguồn không có
    phones: list[str] = field(default_factory=list)   # E.164, CHỈ dùng để băm/mã hóa
    poster: PosterInfo = field(default_factory=PosterInfo)
    reject_reason: str | None = None
    # Cách lấy dữ liệu (dashboard 1, bảng tỉ lệ bóc tách): trường nào bóc từ văn bản tự do bằng từ khóa/regex,
    # và API AI /extract có điền thêm trường nào không
    text_fields: set[str] = field(default_factory=set)
    ai_filled: bool = False

    @property
    def extract_method(self) -> str:
        """cho_san: trang nguồn cho sẵn; tu_khoa: có trường bóc bằng từ khóa/regex; ai: API AI điền thêm."""
        if self.ai_filled:
            return EXTRACT_AI
        return EXTRACT_KEYWORD if self.text_fields else EXTRACT_GIVEN

    @property
    def primary_phone(self) -> str | None:
        return self.phones[0] if self.phones else None


def _mark_type_from_text(rec: ListingRecord, category_hint) -> None:
    """Loại hình khác với danh mục trang nguồn (hoặc nguồn không có) -> đã bóc từ tiêu đề / mô tả."""
    if rec.property_type_key is not None and classify_property_type("", "", category_hint) != rec.property_type_key:
        rec.text_fields.add("property_type")


def _bedrooms(*texts: str | None) -> int | None:
    for t in texts:
        m = BEDROOM_RE.search(fold(t))
        if m and 0 < int(m.group(1)) <= 20:
            return int(m.group(1))
    return None


def _finish(rec: ListingRecord, area_raw, extra_text_for_area: str | None,
            in_hanoi: bool) -> ListingRecord:
    rec.area_m2 = parse_area(area_raw)
    if rec.area_m2 is None:
        rec.area_m2 = area_from_description(f"{rec.title or ''}\n{extra_text_for_area or ''}")
        rec.area_from_text = rec.area_m2 is not None
        if rec.area_from_text:
            rec.text_fields.add("area")
    rec.price_per_m2 = price_per_m2(rec.price_vnd, rec.area_m2)
    if rec.price_vnd is None:
        rec.reject_reason = MISSING_PRICE
    elif not in_hanoi:
        rec.reject_reason = OUT_OF_HANOI
    return rec


def from_phongtro123(source_id: str, versions: list[dict]) -> ListingRecord:
    """versions: payload các phiên bản, cũ -> mới. Lấy JSON-LD mới nhất + chi tiết mới nhất."""
    jsonld, detail = {}, {}
    for p in versions:
        if "jsonld" in p:
            jsonld = p["jsonld"]
            detail = p.get("detail") or detail
        else:
            jsonld = p
    address = (jsonld.get("address") or {}).get("streetAddress")
    breadcrumb = detail.get("breadcrumb") or []

    rec = ListingRecord(source="phongtro123", source_id=source_id, url=jsonld.get("url"))
    rec.title = clean_text(detail.get("title") or jsonld.get("name"))
    rec.description = clean_text(detail.get("description") or jsonld.get("description"))
    rec.price_vnd = parse_price(jsonld.get("priceRange")) or parse_price(detail.get("price_text"))
    rec.property_type_key = classify_property_type(
        rec.title, rec.description, breadcrumb[0] if breadcrumb else rec.url
    )
    # Ngày đăng: trang chi tiết nếu có, không thì <time> trên trang danh sách (crawler ghi vào _list_time).
    # Không có cả hai thì để trống: KHÔNG lấy ngày crawler thấy tin, vì lần thu thập đầu thấy cả tin cũ
    # nhiều năm, làm tin hết hạn thành "mới đăng" và tạo lead sai.
    rec.posted_at = (parse_posted_at(detail.get("posted_at_text") or detail.get("date_published"))
                     or parse_posted_at(jsonld.get("_list_time")))
    rec.expires_at = parse_posted_at(detail.get("expires_at_text"))
    if rec.expires_at is None and detail.get("expired_notice"):
        rec.expires_at = rec.posted_at or EXPIRED_UNKNOWN_DATE
    rec.bedrooms = _bedrooms(rec.title, rec.description)
    if rec.bedrooms is not None:
        rec.text_fields.add("bedrooms")
    _mark_type_from_text(rec, breadcrumb[0] if breadcrumb else rec.url)

    in_hanoi = is_hanoi(address, jsonld.get("addressLocality"))
    if in_hanoi:
        rec.location = _hanoi_location(address, district_hint=district_from_text(*breadcrumb))
        rec.street = street_name(address)

    phones = [normalize_phone(jsonld.get("telephone"))] + extract_phones(rec.description)
    rec.phones = list(dict.fromkeys(p for p in phones if p))

    poster = detail.get("poster") or {}
    rec.poster = PosterInfo(
        source_poster_id=poster.get("author_id"),
        display_name=clean_text(poster.get("name")),
        source_active_ads=poster.get("n_listings"),
    )
    return _finish(rec, detail.get("area_text"), rec.description, in_hanoi)


def from_chotot(source_id: str, versions: list[dict]) -> ListingRecord:
    p = versions[-1]
    rec = ListingRecord(source="chotot", source_id=source_id, url=p.get("url"))
    rec.title = clean_text(p.get("subject"))
    rec.description = clean_text(p.get("body"))
    rec.price_vnd = parse_price(p.get("price")) or parse_price(p.get("price_string"))
    rec.property_type_key = classify_property_type(rec.title, rec.description, p.get("category"))
    rec.posted_at = parse_posted_at(p.get("list_time"))
    rec.bedrooms = p.get("rooms") or _bedrooms(rec.title, rec.description)
    if not p.get("rooms") and rec.bedrooms is not None:
        rec.text_fields.add("bedrooms")
    _mark_type_from_text(rec, p.get("category"))
    rec.n_images = p.get("number_of_images")

    in_hanoi = is_hanoi(p.get("region_name"))
    if in_hanoi:
        rec.location = _hanoi_location(
            p.get("street_name"), ward_hint=p.get("ward_name"), district_hint=p.get("area_name")
        )
        point = hanoi_point(p.get("latitude"), p.get("longitude"))
        if point:
            rec.lat, rec.lon = point
    # Chợ Tốt che SĐT; chỉ lấy số chủ nhà tự ghi trong mô tả
    rec.phones = extract_phones(rec.description)
    rec.poster = PosterInfo(
        source_poster_id=str(p["account_id"]) if p.get("account_id") else None,
        display_name=clean_text(p.get("full_name")),
        is_company_ad=bool(p.get("company_ad")),
    )
    return _finish(rec, p.get("size"), rec.description, in_hanoi)


TRANSFORMERS = {"phongtro123": from_phongtro123, "chotot": from_chotot}


def transform(source: str, source_id: str, versions: list[dict]) -> ListingRecord:
    return TRANSFORMERS[source](source_id, versions)
