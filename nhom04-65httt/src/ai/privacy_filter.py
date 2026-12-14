
import re

from housing_extractor import fold_text


# Cac truong duoc phep bo sung
ALLOWED_FIELDS = (
    "price_vnd",
    "area_m2",
    "property_type",
    "bedrooms"
)


# Chi chap nhan tu chi so luong
NUMBER_WORD = (
    r"(?:mot|hai|ba|bon|nam|sau|"
    r"bay|tam|chin|muoi)"
)

NUMBER = (
    rf"(?:[0-9]{{1,3}}(?:[.,][0-9]{{1,2}})?"
    rf"|{NUMBER_WORD})"
)


# Danh sach cum thong tin duoc phep
FIELD_PATTERNS = {

    "price_vnd": (
        rf"(?<![\w.,]){NUMBER}\s*"
        r"(?:trieu|tr|nghin|ngan|k)"
        r"(?:\s*ruoi|[0-9]{1,3})?"
        r"(?!\w)",
    ),

    "area_m2": (
        rf"(?<![\w.,]){NUMBER}\s*"
        r"(?:m2|m²|met vuong)(?!\w)",
    ),

    "property_type": (
        r"\b(?:nha nguyen can|nha rieng|"
        r"chung cu mini|can ho mini|"
        r"can ho dich vu|chung cu|"
        r"can ho|phong tro|nha tro|"
        r"studio|ccmn|chdv|"
        r"duplex|homestay|o ghep)\b",
    ),

    "bedrooms": (
        rf"(?<![\w.,]){NUMBER}\s*"
        r"(?:phong ngu|ngu|pn|"
        r"bedrooms?|br)\b",
    )
}


# Chi giu cum thong tin trong danh sach
def project_evidence(text, missing_fields):

    normalized = fold_text(text or "")

    result = {}

    for field in ALLOWED_FIELDS:

        if field not in missing_fields:
            continue

        values = []

        for pattern in FIELD_PATTERNS[field]:

            for match in re.finditer(
                pattern,
                normalized
            ):

                value = match.group(0)

                if value not in values:

                    values.append(value)

        # Gioi han so ung vien
        if values:

            result[field] = values[:10]

    return result


# Tao payload khong chua van ban tho
def build_safe_payload(text, missing_fields):

    evidence = project_evidence(
        text,
        missing_fields
    )

    return {

        "missing_fields": [
            field
            for field in ALLOWED_FIELDS
            if field in missing_fields
        ],

        "evidence": evidence
    }
