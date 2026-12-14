
import re
import unicodedata


# 1. Chuan hoa tieng Viet co dau va khong dau
def fold_text(text):

    text = unicodedata.normalize(
        "NFD", text.lower()
    )

    text = "".join(
        c for c in text
        if not unicodedata.combining(c)
    )

    return re.sub(
        r"\s+",
        " ",
        text.replace("đ", "d")
    ).strip()


# 2. Cac mau nhan dien so phong ngu
COUNT = r"[0-9]{1,2}"

BED_UNIT = (
    r"(?:phong\s+ngu|ngu|pn|bedrooms?|br)"
)

SEP = r"(?:-|–|—|/|den|toi|hoac)"


# Vi du: 2PN, 2 ngu, 2 bedrooms
BED_SUFFIX = re.compile(
    rf"(?<![\w.,])({COUNT})"
    rf"\s*{BED_UNIT}\b"
)


# Vi du: So phong ngu: 2
BED_PREFIX = re.compile(
    rf"\b(?:so\s+)?{BED_UNIT}"
    rf"\s*[:=]\s*({COUNT})(?![\w.,])"
)


# Nhan dien khoang so phong ngu
BED_RANGE = re.compile(
    rf"(?<![\w.,]){COUNT}\s*"
    rf"(?:{BED_UNIT}\b\s*)?"
    rf"{SEP}\s*{COUNT}\s*{BED_UNIT}\b|"

    rf"(?<![\w.,]){COUNT}\s*"
    rf"{BED_UNIT}\b\s*"
    rf"{SEP}\s*{COUNT}\s*(?=$|[,;])|"

    rf"\b{BED_UNIT}\s*[:=]\s*"
    rf"{COUNT}\s*{SEP}\s*{COUNT}(?!\w)"
)


# Khong suy dien tu so luong uoc tinh
OPEN_COUNT = re.compile(
    r"\b(?:tu|tren|duoi|hon|khoang|tam|"
    r"it nhat|toi da|toi thieu|khong co)"
    r"\s*$"
)


# 3. Trich xuat so phong ngu
def extract_bedrooms(text):

    text = fold_text(text)

    if BED_RANGE.search(text):
        return None

    values = set()

    for pattern in (BED_SUFFIX, BED_PREFIX):

        for match in pattern.finditer(text):

            if OPEN_COUNT.search(
                text[:match.start()]
            ):
                return None

            values.add(
                int(match.group(1))
            )

    # Chi tra ve khi co mot gia tri duy nhat
    return (
        next(iter(values))
        if len(values) == 1
        else None
    )


# 4. Nhom can ho mini
MINI_RULES = (
    (
        r"\b(?:chung cu mini|can ho mini|ccmn)\b",
        "chung cư mini"
    ),
    (
        r"\b(?:can ho dich vu|chdv)\b",
        "căn hộ dịch vụ"
    ),
    (
        r"\bstudio\b",
        "studio"
    ),
    (
        r"\bhomestay\b",
        "chung cư mini"
    ),
)


# 5. Nhom nha nguyen can
HOUSE_RULES = (
    (
        r"\b(?:nha nguyen can|nguyen can|"
        r"nha rieng|nha mat pho|"
        r"nha trong ngo|nha ngo)\b",
        "nhà nguyên căn"
    ),
    (
        r"\b(?:cho thue|thue) nha\b"
        r"(?!\s+(?:tro|chung cu|"
        r"ve sinh|kho|xuong|hang|"
        r"biet thu|mini)\b)",
        "nhà nguyên căn"
    ),
)


# 6. Nhom phong tro
ROOM_RULES = (
    (
        r"\b(?:phong tro|nha tro|"
        r"o ghep|phong khep kin)\b",
        "phòng trọ"
    ),
    (
        r"\b(?:cho thue|thue) phong\b"
        r"(?!\s+(?:ngu|khach|tam|bep|"
        r"ve sinh|hop|lam viec)\b)",
        "phòng trọ"
    ),
)


# 7. Nhom chung cu
APARTMENT_RULES = (
    (
        r"\b(?:chung cu|cc)\b",
        "chung cư"
    ),
    (
        r"\b(?:can ho|apartment)\b",
        "căn hộ"
    ),
)


# Loai tru mot so ngu canh chi dia diem lan can
NEARBY = re.compile(
    r"\b(?:gan|canh|doi dien|cach)"
    r"\s+(?:(?:toa|khu|du an)\s+)?$"
)


# 8. Tim loai hinh phu hop
def _match_type(text, rules):

    for pattern, label in rules:

        for match in re.finditer(
            pattern, text
        ):

            if not NEARBY.search(
                text[:match.start()]
            ):
                return label

    return None


# 9. Trich xuat loai hinh bat dong san
def extract_property_type(text):

    text = fold_text(text)

    # Uu tien can ho mini va can ho dich vu
    # theo quy tac cua ETL
    mini = _match_type(
        text, MINI_RULES
    )

    if mini:
        return mini

    # Giu nhan biet thu trong module noi bo
    # API contract se chuyen thanh null
    if _match_type(
        text,
        ((r"\bbiet thu\b", "biệt thự"),)
    ):
        return "biệt thự"

    candidates = [

        _match_type(
            text, HOUSE_RULES
        ),

        _match_type(
            text, ROOM_RULES
        ),

        _match_type(
            text, APARTMENT_RULES
        ),
    ]

    candidates = [
        value for value in candidates
        if value is not None
    ]

    # Khong tu chon neu co nhieu nhom mau thuan
    return (
        candidates[0]
        if len(candidates) == 1
        else None
    )
