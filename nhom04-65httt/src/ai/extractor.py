
import re
import json
import phonenumbers

from preprocessing import normalize_text


# 1. Trich xuat gia thue
def extract_price(text):
    # Vi du: 7tr5, 7tr500
    match = re.search(
        r"giá\s*(?:thuê\s*)?[:=]?\s*"
        r"(\d+)\s*tr(\d{1,3})\b",
        text
    )

    if match:
        millions = int(match.group(1))
        fraction = float("0." + match.group(2))
        return round((millions + fraction) * 1000000)

    # Vi du: 3,5 trieu, 5tr
    match = re.search(
        r"giá\s*(?:thuê\s*)?[:=]?\s*"
        r"(\d+(?:[.,]\d+)?)\s*(?:triệu|tr)\b",
        text
    )

    if match:
        value = float(match.group(1).replace(",", "."))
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
    # Vi du: 7.500.000 dong, 3500000d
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


# 2. Trich xuat dien tich
def extract_area(text):
    match = re.search(
        r"(\d+(?:[.,]\d+)?)\s*m2\b",
        text
    )

    if match:
        return float(match.group(1).replace(",", "."))

    return None


# 3. Trich xuat so phong ngu
def extract_bedrooms(text):
    match = re.search(
        r"(\d+)\s*phòng ngủ",
        text
    )

    return int(match.group(1)) if match else None


# 4. Trich xuat so nha ve sinh
def extract_bathrooms(text):
    match = re.search(
        r"(\d+)\s*nhà vệ sinh",
        text
    )

    return int(match.group(1)) if match else None


# 5. Trich xuat so dien thoai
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


# 6. Xac dinh loai bat dong san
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


# 7. Tong hop ket qua
def extract_information(text):
    normalized = normalize_text(text)

    return {
        "price_vnd": extract_price(normalized),
        "area_m2": extract_area(normalized),
        "bedrooms": extract_bedrooms(normalized),
        "bathrooms": extract_bathrooms(normalized),
        "phone": extract_phone(text),
        "property_type": extract_property_type(normalized)
    }


# 8. Chay thu chuong trinh
if __name__ == "__main__":
    sample = """
    Chính chủ cho thuê CCMN 2PN 1WC,
    DT 35m², giá 7tr5/tháng.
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
