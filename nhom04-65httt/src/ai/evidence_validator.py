
import re

from decimal import Decimal

from housing_extractor import (
    fold_text,
    extract_property_type
)

from api_contract import normalize_property_type

from privacy_filter import FIELD_PATTERNS


# ============================================================
# 1. CHUAN HOA SO TIENG VIET
# ============================================================

NUMBER_WORDS = {
    "khong": 0,
    "mot": 1,
    "hai": 2,
    "ba": 3,
    "bon": 4,
    "nam": 5,
    "sau": 6,
    "bay": 7,
    "tam": 8,
    "chin": 9,
    "muoi": 10
}


NUMBER = (
    r"(?:[0-9]+(?:[.,][0-9]+)?|"
    r"mot|hai|ba|bon|nam|sau|"
    r"bay|tam|chin|muoi|khong)"
)


def parse_number(value):

    value = value.strip()

    if value in NUMBER_WORDS:

        return Decimal(
            NUMBER_WORDS[value]
        )

    if re.fullmatch(
        r"[0-9]+(?:[.,][0-9]+)?",
        value
    ):

        return Decimal(
            value.replace(",", ".")
        )

    return None


# ============================================================
# 2. KIEM CHUNG GIA THUE
# ============================================================

def parse_price_evidence(evidence):

    match = re.fullmatch(

        rf"(?P<number>{NUMBER})\s*"

        r"(?P<unit>trieu|tr|nghin|ngan|k)"

        r"(?P<tail>\s*ruoi|[0-9]{1,3})?",

        evidence
    )

    if not match:

        return None

    number = parse_number(
        match["number"]
    )

    if number is None:

        return None

    unit = match["unit"]

    tail = (
        match["tail"] or ""
    ).strip()

    factor = (
        1000000
        if unit in ("trieu", "tr")
        else 1000
    )

    # Vi du: ba trieu ruoi
    if tail == "ruoi":

        if (
            unit not in ("trieu", "tr")
            or
            number != number.to_integral_value()
        ):

            return None

        number += Decimal("0.5")

    # Vi du: 7tr5, 7tr500
    elif tail:

        if (
            unit != "tr"
            or not match["number"].isdigit()
        ):

            return None

        number += Decimal(
            "0." + tail
        )

    value = number * factor

    if value <= 0:

        return None

    if value != value.to_integral_value():

        return None

    return int(value)


# ============================================================
# 3. KIEM CHUNG DIEN TICH
# ============================================================

def parse_area_evidence(evidence):

    match = re.fullmatch(

        rf"({NUMBER})\s*"

        r"(?:m2|m²|met vuong)",

        evidence
    )

    if not match:

        return None

    number = parse_number(
        match.group(1)
    )

    if number is None or number <= 0:

        return None

    return float(number)


# ============================================================
# 4. KIEM CHUNG SO PHONG NGU
# ============================================================

def parse_bedrooms_evidence(evidence):

    match = re.fullmatch(

        rf"({NUMBER})\s*"

        r"(?:phong ngu|ngu|pn|"
        r"bedrooms?|br)",

        evidence
    )

    if not match:

        return None

    number = parse_number(
        match.group(1)
    )

    if number is None or number < 0:

        return None

    if number != number.to_integral_value():

        return None

    return int(number)


# ============================================================
# 5. KIEM CHUNG LOAI BAT DONG SAN
# ============================================================

def parse_property_evidence(evidence):

    label = extract_property_type(
        evidence
    )

    return normalize_property_type(
        label
    )


PARSERS = {

    "price_vnd": parse_price_evidence,

    "area_m2": parse_area_evidence,

    "bedrooms": parse_bedrooms_evidence,

    "property_type": parse_property_evidence
}


def parse_evidence(field, evidence):

    if field not in PARSERS:

        return None

    if not isinstance(evidence, str):

        return None

    evidence = fold_text(
        evidence
    )

    return PARSERS[field](
        evidence
    )


# ============================================================
# 6. TACH MENH DE
# ============================================================

# Khong tach dau cham hoac dau phay thap phan
CLAUSE_SEPARATOR = re.compile(

    r"(?<!\d)[,.]|"

    r"[,.](?!\d)|"

    r"[;\n!?]"
)


# ============================================================
# 7. CAC QUY TAC NGU CANH
# ============================================================

# Ngu canh gia thue ro rang ngay truoc bang chung
PRICE_PREFIX = re.compile(

    r"\b(?:gia(?:\s+thue)?|tien\s+thue)"

    r"\s*[:=]?\s*"

    r"(?:chi\s+)?$"
)


# Ngu canh chi phi, mua ban, phu dinh
PRICE_BAD_PREFIX = re.compile(

    r"\b(?:coc|dat coc|"

    r"dien(?!\s+tich)|nuoc|phi|"

    r"gui xe|wifi|internet|"

    r"ban|sang nhuong|"

    r"giam gia|khong|"

    r"can thue|tim thue|muon thue|"

    r"uoc tinh|khoang|tam|"

    r"toi da|toi thieu|"

    r"it nhat|hoac)\b"
)


# Cho phep don vi thang va mot so
# cum mo ta chi phi da bao gom
PRICE_SUFFIX = re.compile(

    r"(?:\s*(?:/\s*|moi\s+|"

    r"mot\s+|1\s+)?thang)?"

    r"(?:\s+bao\s+(?:"

    r"phi\s+dich\s+vu|"

    r"dich\s+vu|dien\s+nuoc|"

    r"wifi|internet))?"
)


# Ngu canh can ho, nha o
BED_HOUSING_CONTEXT = re.compile(

    r"\b(?:can ho|chung cu|"

    r"ccmn|chdv|nha|"

    r"phong tro|studio|"

    r"so phong ngu)\b"
)


# Loai bo ngu canh khong xac dinh
BED_BAD_PREFIX = re.compile(

    r"\b(?:khong|chua|"

    r"tu|tren|duoi|hon|"

    r"khoang|tam|"

    r"it nhat|toi da|toi thieu|"

    r"hoac|them|"

    r"can thue|tim thue|muon thue|"

    r"gan|canh|doi dien|cach)\b"
)


# Ngu canh so luong dang khoang
BED_RANGE_PREFIX = re.compile(

    r"(?:[-–—/]|"

    r"\b(?:den|toi|hoac))"

    r"\s*$"
)


# Cho phep thong tin phong ve sinh
# hoac phong khach xuat hien phia sau
BED_SUFFIX = re.compile(

    rf"(?:\s+{NUMBER}\s*"

    r"(?:wc|nha ve sinh|"

    r"phong tam|phong khach))?"
)


# Giu quy tac than trong voi
# dien tich va loai bat dong san
CLAUSE_RULES = {

    "area_m2": (

        r"(?:(?:dien tich|dt|"

        r"phong(?: tro)?|can ho|"

        r"chung cu(?: mini)?)"

        r"\s*[:=]?\s*)?",

        r""
    ),

    "property_type": (

        r"(?:(?:chinh chu cho thue|"

        r"cho thue|thue)\s+)?",

        r""
    )
}


# ============================================================
# 8. TIM BANG CHUNG TRONG VAN BAN GOC
# ============================================================

def find_evidence(text, field):

    normalized = fold_text(
        text or ""
    )

    values = []

    for pattern in FIELD_PATTERNS.get(
        field, ()
    ):

        for match in re.finditer(
            pattern,
            normalized
        ):

            values.append(
                match.group(0)
            )

    return values


# ============================================================
# 9. TIM VI TRI CHINH XAC CUA BANG CHUNG
# ============================================================

def find_evidence_span(
    clause,
    field,
    evidence
):

    matches = []

    for pattern in FIELD_PATTERNS.get(
        field, ()
    ):

        for match in re.finditer(
            pattern,
            clause
        ):

            if match.group(0) == evidence:

                matches.append(
                    match.span()
                )

    if len(matches) != 1:

        return None

    return matches[0]


# ============================================================
# 10. KIEM TRA NGU CANH GIA THUE
# ============================================================

def valid_price_context(
    left,
    right
):

    # Phai co tu khoa gia hoac tien thue
    # ngay truoc bang chung
    if not PRICE_PREFIX.search(left):

        return False

    # Khong coi tien coc, dien, nuoc
    # hoac gia ban la gia thue
    if PRICE_BAD_PREFIX.search(left):

        return False

    # Tu choi gia theo ngay, gio,
    # khoang gia va duoi cau khong ro
    if not PRICE_SUFFIX.fullmatch(right):

        return False

    return True


# ============================================================
# 11. KIEM TRA NGU CANH PHONG NGU
# ============================================================

def valid_bedrooms_context(
    left,
    right
):

    # Loai bo so phong ngu uoc luong
    # phu dinh hoac chi dia diem lan can
    if BED_BAD_PREFIX.search(left):

        return False

    # Khong lay mot dau cua khoang so luong
    if BED_RANGE_PREFIX.search(left):

        return False

    # Neu co phan van ban phia truoc,
    # yeu cau ngu canh nha o
    if left.strip():

        if not BED_HOUSING_CONTEXT.search(
            left
        ):

            return False

    # Chi chap nhan hau to duoc ho tro
    if not BED_SUFFIX.fullmatch(right):

        return False

    return True


# ============================================================
# 12. KIEM TRA NGU CANH MENH DE
# ============================================================

def valid_clause(
    field,
    clause,
    evidence
):

    if field not in PARSERS:

        return False

    span = find_evidence_span(

        clause,

        field,

        evidence
    )

    if span is None:

        return False

    start, end = span

    left = clause[:start]

    right = clause[end:]

    # Commit 14 - Cai tien ngu canh cuc bo
    if field == "price_vnd":

        return valid_price_context(
            left,
            right
        )

    if field == "bedrooms":

        return valid_bedrooms_context(
            left,
            right
        )

    # Giu quy tac cu voi dien tich
    # va loai bat dong san
    prefix, suffix = CLAUSE_RULES[field]

    pattern = (

        prefix

        + re.escape(evidence)

        + suffix
    )

    return (
        re.fullmatch(
            pattern,
            clause
        )
        is not None
    )


# ============================================================
# 13. KIEM CHUNG TREN TOAN VAN BAN GOC
# ============================================================

def get_verified_evidence(
    text,
    field
):

    if field not in PARSERS:

        return {}

    text = text or ""

    source_evidence = set(

        find_evidence(
            text,
            field
        )
    )

    if not source_evidence:

        return {}

    verified = {}

    clauses = CLAUSE_SEPARATOR.split(
        text
    )

    for raw_clause in clauses:

        clause = fold_text(
            raw_clause
        )

        candidates = find_evidence(
            clause,
            field
        )

        if not candidates:

            continue

        # Chua tu dong lua chon khi co
        # nhieu ung vien trong mot menh de
        if len(candidates) != 1:

            return {}

        evidence = candidates[0]

        if not valid_clause(

            field,

            clause,

            evidence

        ):

            return {}

        value = parse_evidence(

            field,

            evidence
        )

        if value is None:

            return {}

        verified[evidence] = value

    # Khong chap nhan neu mat bang chung
    # trong qua trinh tach menh de
    if set(verified) != source_evidence:

        return {}

    # Tu choi nhieu gia tri mau thuan
    if len(set(verified.values())) != 1:

        return {}

    return verified


# ============================================================
# 14. KIEM TRA GIA TRI MO HINH DE XUAT
# ============================================================

def validate_evidence(

    field,

    value,

    evidence,

    original_text,

    allowed_evidence
):

    if field not in PARSERS:

        return False

    if not isinstance(evidence, str):

        return False

    # Bang chung phai thuoc payload
    if evidence not in allowed_evidence:

        return False

    # Kiem chung lai bang van ban goc
    verified = get_verified_evidence(

        original_text,

        field
    )

    if evidence not in verified:

        return False

    # Kiem tra kieu du lieu
    if field in (

        "price_vnd",

        "bedrooms"
    ):

        if type(value) is not int:

            return False

    elif field == "area_m2":

        if type(value) not in (int, float):

            return False

    elif field == "property_type":

        if not isinstance(value, str):

            return False

    # Gia tri de xuat phai khop voi
    # gia tri tinh truc tiep tu bang chung
    return (

        verified[evidence] == value
    )


# ============================================================
# 15. KIEM CHUNG LUA CHON CUA GEMINI (TANG 3 THAT)
# ============================================================
#
# validate_evidence o tren tu choi moi van ban co nhieu gia tri
# khac nhau - dung cac truong hop ma tang cuc bo M3 khong tu
# chot duoc, nen Gemini khong bao gio duoc phep bo sung.
# Ham nay cho Gemini CHON giua cac ung vien, nhung van bat buoc:
#   1. bang chung nam trong payload da gui (khong bia cum moi),
#   2. bang chung co that trong van ban goc, o mot menh de co
#      ngu canh hop le (vd khong phai tien coc, phi dich vu),
#   3. gia tri dung bang gia tri doc truc tiep tu bang chung.

def validate_llm_choice(

    field,

    value,

    evidence,

    original_text,

    allowed_evidence
):

    if field not in PARSERS or not isinstance(evidence, str):

        return False

    if evidence not in allowed_evidence:

        return False

    if field in ("price_vnd", "bedrooms"):

        if type(value) is not int:
            return False

    elif field == "area_m2":

        if type(value) not in (int, float):
            return False

    elif not isinstance(value, str):

        return False

    if parse_evidence(field, evidence) != value:

        return False

    for raw_clause in CLAUSE_SEPARATOR.split(original_text or ""):

        clause = fold_text(raw_clause)

        spans = sorted({

            match.span()

            for pattern in FIELD_PATTERNS.get(field, ())

            for match in re.finditer(pattern, clause)
        })

        for i, (start, end) in enumerate(spans):

            if clause[start:end] != evidence:
                continue

            # Ngu canh = doan giua ung vien lien truoc va lien sau,
            # de "gia 3tr5, coc 5tr" hay "2pn ... phong khach" duoc
            # xet rieng tung cum thay vi tu choi ca menh de.
            left = clause[spans[i - 1][1] if i else 0:start]

            right = clause[end:spans[i + 1][0] if i + 1 < len(spans) else len(clause)]

            if window_context_ok(field, left, evidence, right):
                return True

    return False


def window_context_ok(field, left, evidence, right):
    """Ngu canh toi thieu cho lua chon cua Gemini.

    Luat M3 (fullmatch ca menh de) qua chat cho tin that, vd
    "can ho 2pn feliz homes - 10.5tr". O day Gemini da chon nghia,
    nen chi chan cac truong hop sai ro rang:
      - gia: giu nguyen valid_price_context (khong nham tien coc, phi),
      - phong ngu: khong phu dinh / uoc luong / khoang / nhu cau thue,
      - dien tich, loai hinh: chi can co that trong van ban.
    """

    if field == "price_vnd":
        return valid_price_context(left, right)

    if field == "bedrooms":
        return not (
            BED_BAD_PREFIX.search(left)
            or BED_RANGE_PREFIX.search(left)
        )

    return True
