
import re
import json
import phonenumbers

from preprocessing import normalize_text


# Chuyen doi gia tien ve don vi VND
def convert_price_amount(amount, default_unit=None):
    amount = amount.strip()

    match = re.fullmatch(
        r"(\d+)\s*tr(\d{1,3})",
        amount
    )

    if match:
        millions = int(match.group(1))
        fraction = float("0." + match.group(2))

        return round(
            (millions + fraction) * 1000000
        )

    match = re.fullmatch(
        r"(\d+(?:[.,]\d+)?)\s*"
        r"(triệu|tr|k|nghìn|ngàn)?",
        amount
    )

    if not match:
        return None

    value = float(
        match.group(1).replace(",", ".")
    )

    unit = match.group(2) or default_unit

    if unit in ["triệu", "tr"]:
        return round(value * 1000000)

    if unit in ["k", "nghìn", "ngàn"]:
        return round(value * 1000)

    return None


# Trich xuat khoang gia thue
def extract_price_range(text):

    amount = (
        r"(?:\d+\s*tr\d{1,3}|"
        r"\d+(?:[.,]\d+)?\s*"
        r"(?:triệu|tr|k|nghìn|ngàn)?)"
    )

    pattern = (
        r"giá\s*(?:thuê\s*)?[:=]?\s*"
        r"(?:từ\s+)?"
        rf"(?P<low>{amount})\s*"
        r"(?:-|–|—|đến|tới)\s*"
        rf"(?P<high>{amount})(?!\w|[.,]\d)"
    )

    match = re.search(pattern, text)

    if not match:
        return None

    low = match.group("low")
    high = match.group("high")

    unit_match = re.search(
        r"(triệu|tr|k|nghìn|ngàn)"
        r"(?:\d{1,3})?\s*$",
        high
    )

    default_unit = (
        unit_match.group(1)
        if unit_match else None
    )

    min_price = convert_price_amount(
        low, default_unit
    )

    max_price = convert_price_amount(
        high, default_unit
    )

    if min_price is None or max_price is None:
        return None, None

    if min_price <= 0 or min_price > max_price:
        return None, None

    return min_price, max_price


# 1. Trich xuat gia thue
def extract_price(text):

    if extract_price_range(text) is not None:
        return None

    # Vi du: 7tr5, 7tr500
    match = re.search(
        r"giá\s*(?:thuê\s*)?[:=]?\s*"
        r"(\d+)\s*tr(\d{1,3})\b",
        text
    )

    if match:
        millions = int(match.group(1))
        fraction = float("0." + match.group(2))

        return round(
            (millions + fraction) * 1000000
        )

    # Vi du: 3,5 trieu, 5tr
    match = re.search(
        r"giá\s*(?:thuê\s*)?[:=]?\s*"
        r"(\d+(?:[.,]\d+)?)\s*(?:triệu|tr)\b",
        text
    )

    if match:
        value = float(
            match.group(1).replace(",", ".")
        )

        return round(value * 1000000)

    # Vi du: 750k, 900 nghin
    match = re.search(
        r"giá\s*(?:thuê\s*)?[:=]?\s*"
        r"(\d+)\s*(?:k|nghìn|ngàn)\b",
        text
    )

    if match:
        return int(match.group(1)) * 1000

    # Nhan dien gia tien day du
    match = re.search(
        r"giá\s*(?:thuê\s*)?[:=]?\s*"
        r"(\d{1,3}(?:\.\d{3})+|\d+)"
        r"\s*(?:vnđ|vnd|đồng|đ)(?!\w)",
        text
    )

    if match:
        value = match.group(1).replace(".", "")
        return int(value)

    return None


# 2. Chuyen doi dien tich
def convert_area(value):

    try:
        area = float(value.replace(",", "."))

        if area <= 0:
            return None

        return area

    except ValueError:
        return None


# Cac dinh dang don vi dien tich
AREA_NUMBER = r"\d+(?:[.,]\d+)?"

AREA_UNIT = r"(?:m2|m²|m\s*\^\s*2|mét\s+vuông)"


# 3. Trich xuat khoang dien tich
def extract_area_range(text):

    # Vi du: 30-40m2
    # Vi du: 30m2 - 45m2
    # Vi du: 25 den 35 met vuong
    pattern = (
        rf"(?<![\w.,])(?P<low>{AREA_NUMBER})"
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


# 4. Trich xuat dien tich co dinh
def extract_area(text):

    # Khong tra ve dien tich co dinh
    # neu tin dang chua khoang dien tich
    if extract_area_range(text) is not None:
        return None

    # Vi du: 35m2, 35,5m2, 35 met vuong
    match = re.search(
        rf"(?<![\w.,])({AREA_NUMBER})"
        rf"\s*{AREA_UNIT}(?!\w)",
        text
    )

    if match:
        return convert_area(match.group(1))

    # Vi du: Dien tich 35m
    # Chi chap nhan don vi m neu co ngu canh
    # dien tich ro rang
    match = re.search(
        r"\bdiện tích\s*[:=]?\s*"
        rf"({AREA_NUMBER})\s*m"
        r"(?!\w)(?!\s*[x×*\-–—])",
        text
    )

    if match:
        return convert_area(match.group(1))

    return None


# 5. Trich xuat so phong ngu
def extract_bedrooms(text):

    match = re.search(
        r"(\d+)\s*phòng ngủ",
        text
    )

    return int(match.group(1)) if match else None


# 6. Trich xuat so nha ve sinh
def extract_bathrooms(text):

    match = re.search(
        r"(\d+)\s*nhà vệ sinh",
        text
    )

    return int(match.group(1)) if match else None


# 7. Trich xuat so dien thoai
def extract_phone(text):

    for match in phonenumbers.PhoneNumberMatcher(
        text, "VN"
    ):
        if phonenumbers.is_valid_number(match.number):

            return phonenumbers.format_number(
                match.number,
                phonenumbers.PhoneNumberFormat.E164
            )

    return None


# 8. Xac dinh loai bat dong san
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


# 9. Tong hop ket qua trich xuat
def extract_information(text):

    normalized = normalize_text(text)

    # Xu ly khoang gia
    price_range = extract_price_range(normalized)

    min_price = None
    max_price = None

    if price_range is not None:
        min_price, max_price = price_range

    # Xu ly khoang dien tich
    area_range = extract_area_range(normalized)

    min_area = None
    max_area = None

    if area_range is not None:
        min_area, max_area = area_range

    return {
        "price_vnd": extract_price(normalized),
        "price_min_vnd": min_price,
        "price_max_vnd": max_price,
        "area_m2": extract_area(normalized),
        "area_min_m2": min_area,
        "area_max_m2": max_area,
        "bedrooms": extract_bedrooms(normalized),
        "bathrooms": extract_bathrooms(normalized),
        "phone": extract_phone(text),
        "property_type": extract_property_type(normalized)
    }


# 10. Chay thu chuong trinh
if __name__ == "__main__":

    sample = """
    Chính chủ cho thuê CCMN 2PN 1WC,
    DT từ 30 đến 45 mét vuông,
    giá từ 3 đến 5 triệu/tháng.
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
