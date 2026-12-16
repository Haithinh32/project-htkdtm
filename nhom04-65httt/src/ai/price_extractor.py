
import re
from decimal import Decimal


# 1. Dinh dang gia tien
NUMBER = r"\d+(?:[.,]\d+)?"

UNIT = r"triệu|tr|nghìn|ngàn|k"

VND_NUMBER = (
    r"(?:\d{1,3}(?:\.\d{3})+|"
    r"\d{1,3}(?:,\d{3})+|\d+)"
)

MONEY = (
    rf"(?:\d+\s*tr\d{{1,3}}|"
    rf"{VND_NUMBER}\s*(?:vnđ|vnd|đồng|đ)|"
    rf"{NUMBER}\s*(?:{UNIT}))"
)


# Nhan dien gia co dinh va khoang gia
PRICE_PATTERN = re.compile(
    rf"(?<![\w.,])(?:"
    rf"(?P<low>{MONEY}|{NUMBER})\s*"
    rf"(?:-|–|—|đến|tới)\s*"
    rf"(?P<high>{MONEY})|"
    rf"(?P<fixed>{MONEY})"
    rf")(?!\w|[.,]\d)"
)


# 2. Ngu canh bat dong san cho thue
RENT_CONTEXT = re.compile(
    r"\b(?:thuê|phòng trọ|chung cư|"
    r"căn hộ|studio|nhà nguyên căn|"
    r"trọ|pass phòng)\b"
)

EXPLICIT_PRICE = re.compile(
    r"\b(?:giá(?:\s+thuê)?|tiền\s+thuê)"
    r"\s*[:=]?\s*(?:từ\s+)?$"
)


# Loai bo cac khoan chi phi khong phai gia thue
OTHER_COST = re.compile(
    r"\b(?:cọc|đặt cọc|điện|nước|"
    r"phí(?:\s+dịch vụ|\s+quản lý|"
    r"\s+gửi xe|\s+môi giới)?|"
    r"giảm(?:\s+giá)?|tặng|hỗ trợ|lì xì|ra lộc|khuyến m[ạã]i|"
    r"giá\s+bán|bán|internet|wifi)"
    r"\s*(?:là\s+|giá\s+|"
    r"chỉ\s+|ngay\s+|từ\s+)?[:=]?\s*$"
)


# Loai bo gia khong tinh theo thang
NON_MONTHLY = re.compile(
    r"^\s*(?:/\s*|mỗi\s+|một\s+|"
    r"1\s+|per\s+)"
    r"(?:ngày|đêm|giờ|tuần|năm|"
    r"m2|m²|mét vuông|kwh|"
    r"khối|m3|m³|người|ng|xe|số)(?!\w)"
)

MONTHLY = re.compile(
    r"^\s*(?:/\s*|mỗi\s+|"
    r"một\s+|1\s+)?tháng\b"
)


# Khong coi gia uoc luong la gia co dinh
OPEN_PRICE = re.compile(
    r"\b(?:từ|dưới|trên|hơn|"
    r"khoảng|tầm|chưa đến|"
    r"tối đa|tối thiểu)\s*[:=]?\s*$"
)

SALE_CONTEXT = re.compile(
    r"\b(?:bán|sang nhượng)\b"
)

RANGE_TAIL = re.compile(
    r"^\s*(?:-|–|—|đến|tới)\s*"
    r"\d+(?:[.,]\d+)?\s*"
    r"(?:$|[,;]|/\s*tháng)"
)

RANGE_HEAD = re.compile(
    rf"(?<![\w.,]){NUMBER}\s*"
    rf"(?:-|–|—|đến|tới)\s*$"
)


# 3. Chuyen doi gia tien sang VND
def convert_price_amount(amount, default_unit=None):

    amount = amount.strip().lower()

    # Vi du: 7tr5, 7tr500
    short = re.fullmatch(
        r"(\d+)\s*tr(\d{1,3})",
        amount
    )

    if short:

        value = (
            Decimal(short[1])
            + Decimal("0." + short[2])
        ) * 1000000

    else:

        # Vi du: 4.500.000 dong
        full = re.fullmatch(
            rf"({VND_NUMBER})"
            rf"\s*(?:vnđ|vnd|đồng|đ)",
            amount
        )

        if full:

            value = Decimal(
                full[1]
                .replace(".", "")
                .replace(",", "")
            )

        else:

            match = re.fullmatch(
                rf"({NUMBER})\s*({UNIT})?",
                amount
            )

            if not match:
                return None

            unit = match[2] or default_unit

            if unit in ("triệu", "tr"):
                factor = 1000000

            elif unit in ("nghìn", "ngàn", "k"):
                factor = 1000

            elif unit == "vnd":
                factor = 1

            else:
                return None

            number = match[1]
            # In rental listings, 1.600k means 1,600 thousand VND.
            if factor == 1000 and re.fullmatch(r"[1-9]\d{0,2}[.,]\d{3}", number):
                number = re.sub(r"[.,]", "", number)
            value = Decimal(number.replace(",", ".")) * factor

    result = round(value)

    return result if result > 0 else None


# 4. Xac dinh don vi tien te
def _unit(amount):

    if re.search(
        r"(?:vnđ|vnd|đồng|đ)$",
        amount
    ):
        return "vnd"

    match = re.search(
        rf"({UNIT})(?:\d{{1,3}})?$",
        amount
    )

    return match[1] if match else None


# 5. Tim cac ung vien gia thue
def _candidates(text):

    fixed = []
    ranges = []

    for match in PRICE_PATTERN.finditer(text):

        left = text[:match.start()]
        right = text[match.end():]

        # Bo qua tien coc, dien, nuoc, dich vu
        if OTHER_COST.search(left):
            continue

        # Bo qua gia theo ngay, gio, met vuong
        if NON_MONTHLY.match(right):
            continue

        # Avoid reading street numbers (24 Đồng Me, 136 Đ. ...) or
        # apartment layout abbreviations (1K 1N) as rent.
        if match["fixed"] and re.fullmatch(
            r"(?:\d{1,3}\s*(?:đ|đồng)|1\s*k)", match["fixed"]
        ):
            continue

        # Bo qua tin ban bat dong san
        if SALE_CONTEXT.search(text) and not (
            re.search(r"\bthuê\b", text)
            or MONTHLY.match(right)
        ):
            continue

        # Yeu cau ngu canh gia thue
        if not (
            EXPLICIT_PRICE.search(left)
            or MONTHLY.match(right)
            or RENT_CONTEXT.search(text)
        ):
            continue

        # Loai bo gia am
        if re.search(
            r"(?:^|[\s:=])-$|"
            r"\bgiá(?:\s+thuê)?"
            r"\s*[:=]?\s*-\s*$",
            left
        ):
            continue

        # Xu ly khoang gia
        if match["high"] is not None:

            low = convert_price_amount(
                match["low"],
                _unit(match["high"])
            )

            high = convert_price_amount(
                match["high"]
            )

            if (
                low is not None
                and high is not None
                and low <= high
            ):
                ranges.append((low, high))

            else:
                ranges.append((None, None))

        # Xu ly gia co dinh
        elif not (
            OPEN_PRICE.search(left)
            or RANGE_TAIL.match(right)
            or RANGE_HEAD.search(left)
        ):

            value = convert_price_amount(
                match["fixed"]
            )

            if value is not None:
                fixed.append(value)

    return fixed, ranges


# 6. Trich xuat khoang gia
def extract_price_range(text):

    fixed, ranges = _candidates(text)

    if not ranges:
        return None

    # Khong suy dien neu co nhieu gia mau thuan
    if fixed or len(set(ranges)) != 1:
        return None, None

    return ranges[0]


# 7. Trich xuat gia co dinh
def extract_price(text):

    fixed, ranges = _candidates(text)

    # Khong tra gia co dinh neu la khoang gia
    if ranges:
        return None

    # Khong tu y chon khi co nhieu gia khac nhau
    if len(set(fixed)) != 1:
        return None

    return fixed[0]
