
import re
import unicodedata


# Tu dien viet tat trong tin dang bat dong san
ABBREVIATIONS = {
    "ccmn": "chung cư mini",
    "chdv": "căn hộ dịch vụ",
    "cc": "chung cư",
    "ko": "không",
    "ib": "nhắn tin",
    "lh": "liên hệ",
    "sdt": "số điện thoại",
    "dt": "diện tích"
}


def normalize_text(text: str) -> str:
    # Chuan hoa Unicode
    text = unicodedata.normalize("NFC", text)

    # Chuyen thanh chu thuong
    text = text.lower().strip()

    # Thay the cac tu viet tat
    for short, full in ABBREVIATIONS.items():
        text = re.sub(
            rf"\b{re.escape(short)}\b",
            full,
            text
        )

    # Chuan hoa so phong ngu
    text = re.sub(
        r"(\d+)\s*pn\b",
        r"\1 phòng ngủ",
        text
    )

    # Chuan hoa nha ve sinh
    text = re.sub(
        r"(\d+)\s*wc\b",
        r"\1 nhà vệ sinh",
        text
    )

    # Chuan hoa don vi dien tich
    text = text.replace("m²", "m2")

    # Loai bo khoang trang thua
    text = re.sub(r"\s+", " ", text)

    return text.strip()


# Kiem tra chuong trinh
if __name__ == "__main__":
    sample = """
    Chính chủ cho thuê CCMN 2PN 1WC,
    DT 35m², giá 7tr5, ko qua trung gian.
    IB để xem phòng.
    """

    print("Van ban ban dau:")
    print(sample)

    print("Van ban sau chuan hoa:")
    print(normalize_text(sample))
