
import json
import math

from extractor import extract_information


# 1. Ma loai hinh theo hop dong API AI - ETL
PROPERTY_TYPE_MAPPING = {
    "nhà nguyên căn": "nha_nguyen_can",
    "chung cư": "chung_cu",
    "căn hộ": "chung_cu",
    "chung cư mini": "can_ho_mini",
    "căn hộ dịch vụ": "can_ho_mini",
    "studio": "can_ho_mini",
    "phòng trọ": "phong_tro"
}


# Cac ma loai hinh hop le
VALID_PROPERTY_TYPES = {
    "nha_nguyen_can",
    "chung_cu",
    "can_ho_mini",
    "phong_tro"
}


# Cac truong duoc phep tra ve ETL
API_FIELDS = (
    "price_vnd",
    "area_m2",
    "property_type",
    "bedrooms"
)


# 2. Chuan hoa loai hinh bat dong san
def normalize_property_type(value):

    if not isinstance(value, str):
        return None

    value = value.strip().lower()

    if value in VALID_PROPERTY_TYPES:
        return value

    return PROPERTY_TYPE_MAPPING.get(value)


# 3. Kiem tra gia thue
def normalize_price(value):

    if type(value) is not int:
        return None

    if value <= 0:
        return None

    return value


# 4. Kiem tra dien tich
def normalize_area(value):

    if type(value) not in (int, float):
        return None

    if not math.isfinite(value):
        return None

    if value <= 0:
        return None

    return float(value)


# 5. Kiem tra so phong ngu
def normalize_bedrooms(value):

    if type(value) is not int:
        return None

    if value < 0:
        return None

    return value


# 6. Chuan hoa ket qua noi bo sang API
def normalize_api_response(result):

    return {

        "price_vnd": normalize_price(
            result.get("price_vnd")
        ),

        "area_m2": normalize_area(
            result.get("area_m2")
        ),

        "property_type": normalize_property_type(
            result.get("property_type")
        ),

        "bedrooms": normalize_bedrooms(
            result.get("bedrooms")
        )
    }


# 7. Xu ly du lieu theo hop dong API
def extract_for_etl(
    source: str,
    title: str = "",
    text: str = ""
):

    # source duoc giu lai theo hop dong API.
    # Chua ap dung quy tac rieng cho tung nguon.

    title = (title or "").strip()

    text = (text or "").strip()

    # Ket hop tieu de va noi dung tin dang
    combined_text = "\n".join(
        part
        for part in (title, text)
        if part
    )

    # Su dung module boc tach hien tai
    raw_result = extract_information(
        combined_text
    )

    # Chuan hoa ve dung 4 truong API
    return normalize_api_response(
        raw_result
    )


# 8. Chay thu chuong trinh
if __name__ == "__main__":

    sample = {
        "source": "phongtro123",

        "title": (
            "Chinh chu cho thue CCMN"
        ),

        "text": (
            "Phòng 35m2, giá 5tr5/tháng, "
            "2PN, 1WC. LH [SĐT]"
        )
    }

    result = extract_for_etl(
        source=sample["source"],
        title=sample["title"],
        text=sample["text"]
    )

    print("DU LIEU DA CHUAN HOA CHO ETL:")

    print(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=4
        )
    )
