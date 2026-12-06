"""Địa chỉ -> phường/xã theo đơn vị hành chính mới (2025), giữ quận/huyện cũ để drill-down.

- Địa chỉ kiểu cũ (có quận/huyện): convert_address chuyển phường cũ -> phường mới.
- Địa chỉ kiểu mới (chỉ phường + tỉnh): parse_address chế độ FROM_2025.
"""
import re
from dataclasses import dataclass
from functools import lru_cache

from vietnamadminunits import ParseMode, convert_address, parse_address

LEGACY_RE = re.compile(r"\b(quận|huyện|thị xã)\b", re.IGNORECASE)
DISTRICT_IN_TEXT = re.compile(r"((?:Quận|Huyện|Thị xã)\s+[^,\-–]+)", re.IGNORECASE)
HANOI = "Thành phố Hà Nội"


@dataclass(frozen=True)
class Location:
    province: str
    ward_new: str
    district_old: str | None
    lat: float | None
    lon: float | None


def district_from_text(*texts: str | None) -> str | None:
    """Lấy 'Quận Hoàng Mai' từ breadcrumb/địa chỉ, nếu có."""
    for t in texts:
        m = DISTRICT_IN_TEXT.search(t or "")
        if m:
            name = m.group(1).strip()
            name = re.sub(r"\s*,?\s*Hà Nội.*$", "", name, flags=re.IGNORECASE).strip()
            return name[0].upper() + name[1:]
    return None


@lru_cache(maxsize=20_000)
def _convert(text: str):
    try:
        return convert_address(text)
    except Exception:
        return None


@lru_cache(maxsize=20_000)
def _parse(text: str):
    try:
        return parse_address(text, mode=ParseMode.FROM_2025)
    except Exception:
        return None


def normalize_location(address: str | None, ward_hint: str | None = None,
                       district_hint: str | None = None) -> Location | None:
    """Trả về Location ở Hà Nội, hoặc None nếu không xác định được/ngoài Hà Nội.

    ward_hint/district_hint: phường cũ và quận cũ tách sẵn (Chợ Tốt: ward_name, area_name).
    """
    district_old = district_hint or district_from_text(address)
    unit = None

    if ward_hint and district_old:
        unit = _convert(f"{ward_hint}, {district_old}, Hà Nội")
    if (unit is None or not unit.ward) and address and LEGACY_RE.search(address):
        unit = _convert(address if "nội" in address.lower() else f"{address}, Hà Nội")
    if (unit is None or not unit.ward) and address:
        unit = _parse(address if "nội" in address.lower() else f"{address}, Hà Nội")

    if unit is None or unit.province != HANOI or not unit.ward:
        return None
    old = getattr(unit, "OldAdminUnit", None)
    if old is not None and old.district:
        district_old = old.district
    return Location(HANOI.replace("Thành phố ", ""), unit.ward, district_old,
                    unit.latitude, unit.longitude)
