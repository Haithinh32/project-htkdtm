
import re
import json
import phonenumbers

from preprocessing import normalize_text

from price_extractor import (
    convert_price_amount,
    extract_price_range,
    extract_price
)


# 1. Chuyen doi dien tich
def convert_area(value):

    try:

        area = float(
            value.replace(",", ".")
        )

        if area <= 0:
            return None

        return area

    except ValueError:
        return None


# Cac dinh dang don vi dien tich
AREA_NUMBER = r"\d+(?:[.,]\d+)?"

AREA_UNIT = (
    r"(?:m2|m²|m\s*\^\s*2|"
    r"mét\s+vuông)"
)


# 2. Trich xuat khoang dien tich
def extract_area_range(text):

    pattern = (
        rf"(?<![\w.,])"
        rf"(?P<low>{AREA_NUMBER})"
        rf"\s*(?:{AREA_UNIT})?\s*"
        r"(?:-|–|—|đến|tới)\s*"
        rf"(?P<high>{AREA_NUMBER})"
        rf"\s*{AREA_UNIT}(?!\w)"
    )

    match = re.search(pattern, text)

    if not match:
        return None

    min_area = convert_area(
        match.group("low")
    )

    max_area = convert_area(
        match.group("high")
    )

    if min_area is None or max_area is None:
        return None, None

    if min_area > max_area:
        return None, None

    return min_area, max_area


# 3. Trich xuat dien tich co dinh
def extract_area(text):

    if extract_area_range(text) is not None:
        return None

    match = re.search(
        rf"(?<![\w.,])({AREA_NUMBER})"
        rf"\s*{AREA_UNIT}(?!\w)",
        text
    )

    if match:
        return convert_area(
            match.group(1)
        )

    # Nhan dien dien tich viet tat
    match = re.search(
        r"\bdiện tích\s*[:=]?\s*"
        rf"({AREA_NUMBER})\s*m"
        r"(?!\w)(?!\s*[x×*\-–—])",
        text
    )

    if match:
        return convert_area(
            match.group(1)
        )

    return None


# 4. Trich xuat so phong ngu
def extract_bedrooms(text):

    match = re.search(
        r"(\d+)\s*phòng ngủ",
        text
    )

    return int(match.group(1)) if match else None


# 5. Trich xuat so nha ve sinh
def extract_bathrooms(text):

    match = re.search(
        r"(\d+)\s*nhà vệ sinh",
        text
    )

    return int(match.group(1)) if match else None


# 6. Trich xuat so dien thoai
def extract_phone(text):

    for match in phonenumbers.PhoneNumberMatcher(
        text, "VN"
    ):

        if phonenumbers.is_valid_number(
            match.number
        ):

            return phonenumbers.format_number(
                match.number,
                phonenumbers.PhoneNumberFormat.E164
            )

    return None


# 7. Xac dinh loai bat dong san
def extract_property_type(text):

    property_types = [
        "chung cư mini",
        "căn hộ dịch vụ",
        "nhà nguyên căn",
        "phòng trọ",
        "chung cư",
        "studio",
        "căn hộ",
        "biệt thự"
    ]

    for property_type in property_types:

        if property_type in text:
            return property_type

    return None


# 8. Tong hop ket qua trich xuat
def extract_information(text):

    normalized = normalize_text(text)

    # Xu ly khoang gia
    price_range = extract_price_range(
        normalized
    )

    min_price = None
    max_price = None

    if price_range is not None:
        min_price, max_price = price_range

    # Xu ly khoang dien tich
    area_range = extract_area_range(
        normalized
    )

    min_area = None
    max_area = None

    if area_range is not None:
        min_area, max_area = area_range

    return {

        "price_vnd": extract_price(
            normalized
        ),

        "price_min_vnd": min_price,

        "price_max_vnd": max_price,

        "area_m2": extract_area(
            normalized
        ),

        "area_min_m2": min_area,

        "area_max_m2": max_area,

        "bedrooms": extract_bedrooms(
            normalized
        ),

        "bathrooms": extract_bathrooms(
            normalized
        ),

        "phone": extract_phone(text),

        "property_type": extract_property_type(
            normalized
        )
    }


# 9. Chay thu chuong trinh
if __name__ == "__main__":

    sample = """
    Chính chủ cho thuê CCMN 2PN 1WC,
    DT 35m2, chỉ 5tr5/tháng.
    Cọc 2 triệu, điện 4k/kWh.
    Không qua trung gian.
    """

    result = extract_information(sample)

    print("Ket qua trich xuat:")

    print(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=4
        )
    )
