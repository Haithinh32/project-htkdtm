
"""Commit 17 - Keyword-based Owner Score baseline."""

import re

from collections import Counter

from housing_extractor import fold_text

from owner_dataset import GROUPS, mask_text


# ============================================================
# 1. THONG TIN PHIEN BAN MO HINH
# ============================================================

MODEL_NAME = "owner_score_baseline"

MODEL_VERSION = "0.1"

MAX_TEXTS = 5


# ============================================================
# 2. DIEM OWNER SCORE THEO QUY TAC
# ============================================================

OWNER_SCORES = {
    "chinh_chu": 90.0,
    "moi_gioi": 10.0,
    "pass_phong": 20.0,
    "van_hanh_mini": 40.0
}


# ============================================================
# 3. TU DIEN TU KHOA PHAN LOAI
# ============================================================

KEYWORD_RULES = {

    "chinh_chu": [

        (
            "owner_direct",
            r"chinh chu",
            "Có từ khóa chính chủ"
        ),

        (
            "owner_own_house",
            r"nha minh cho thue|"
            r"cho thue nha minh|"
            r"phong nha minh",
            "Có dấu hiệu cho thuê tài sản của mình"
        ),

        (
            "owner_direct_landlord",
            r"chu nha truc tiep|"
            r"chu tro truc tiep",
            "Có dấu hiệu chủ nhà trực tiếp cho thuê"
        )
    ],

    "moi_gioi": [

        (
            "broker_consignment",
            r"nhan ky gui|"
            r"chuyen nhan ky gui",
            "Có dấu hiệu nhận ký gửi bất động sản"
        ),

        (
            "broker_profession",
            r"chuyen moi gioi|"
            r"la moi gioi|"
            r"nhan moi gioi",
            "Có dấu hiệu hoạt động môi giới"
        ),

        (
            "broker_fee",
            r"thu phi moi gioi|"
            r"nhan phi moi gioi",
            "Có dấu hiệu thu phí môi giới"
        ),

        (
            "broker_service",
            r"dich vu moi gioi|"
            r"chuyen gioi thieu nha cho thue",
            "Có dấu hiệu cung cấp dịch vụ trung gian"
        )
    ],

    "pass_phong": [

        (
            "pass_room",
            r"pass phong|"
            r"pass lai phong|"
            r"pass gap phong|"
            r"pass hop dong",
            "Có dấu hiệu nhượng lại phòng thuê"
        ),

        (
            "transfer_room",
            r"nhuong phong|"
            r"nhuong lai phong|"
            r"nhuong hop dong|"
            r"nhuong lai hop dong",
            "Có dấu hiệu chuyển nhượng hợp đồng thuê"
        ),

        (
            "roommate",
            r"tim ban o ghep|"
            r"tim nguoi o ghep|"
            r"can nguoi o ghep|"
            r"can ban o ghep",
            "Có dấu hiệu tìm người ở ghép"
        )
    ],

    "van_hanh_mini": [

        (
            "operator_management",
            r"quan ly chung cu mini|"
            r"quan ly can ho dich vu|"
            r"quan ly ccmn|"
            r"quan ly chdv",
            "Có dấu hiệu quản lý căn hộ cho thuê"
        ),

        (
            "operator_operation",
            r"van hanh chung cu mini|"
            r"van hanh can ho dich vu|"
            r"van hanh ccmn|"
            r"van hanh chdv",
            "Có dấu hiệu vận hành căn hộ dịch vụ"
        ),

        (
            "operator_system",
            r"he thong can ho dich vu|"
            r"he thong phong tro|"
            r"chuoi can ho dich vu|"
            r"chuoi chung cu mini",
            "Có dấu hiệu vận hành hệ thống cho thuê"
        )
    ]
}


# ============================================================
# 4. TU KHOA HO TRO NHUNG KHONG DU DE PHAN LOAI
# ============================================================

WEAK_OWNER_PATTERN = re.compile(

    r"\b(?:mien trung gian|"
    r"khong qua trung gian|"
    r"khong qua moi gioi|"
    r"khong can moi gioi|"
    r"mien moi gioi)\b"
)


# ============================================================
# 5. XU LY NGU CANH PHU DINH VA TIM THUE
# ============================================================

NEGATION_PATTERN = re.compile(

    r"\b(?:khong|chua|chang|"
    r"mien|cam|tranh|tu choi)"

    r"(?:\s+\w+){0,3}\s*$"
)


SEEKING_PATTERN = re.compile(

    r"\b(?:can thue|"
    r"tim thue|"
    r"muon thue|"
    r"tim nha|"
    r"tim phong|"
    r"can tim nha|"
    r"can tim phong)\b"
)


CLAUSE_SEPARATOR = re.compile(
    r"[,;.!?\n]+"
)


# ============================================================
# 6. BIEN DICH CAC QUY TAC REGEX
# ============================================================

COMPILED_RULES = {

    group: [

        (
            rule_id,

            re.compile(
                rf"\b(?:{pattern})\b"
            ),

            reason
        )

        for rule_id, pattern, reason
        in rules
    ]

    for group, rules
    in KEYWORD_RULES.items()
}


# ============================================================
# 7. CHUAN HOA DANH SACH TIEU DE
# ============================================================

def normalize_texts(texts, description=None):

    if texts is None:
        texts = []

    if isinstance(texts, str):
        texts = [texts]

    normalized = []

    seen = set()

    inputs = list(texts[:MAX_TEXTS])
    if description:
        inputs.append(description[:700])

    for text in inputs:

        if not isinstance(text, str):
            continue

        text = fold_text(
            mask_text(text)
        )

        if not text:
            continue

        if text in seen:
            continue

        seen.add(text)

        normalized.append(text)

    return normalized


# ============================================================
# 8. KIEM TRA TU KHOA BI PHU DINH
# ============================================================

def is_negated(clause, start):

    left = clause[:start]

    return (
        NEGATION_PATTERN.search(left)
        is not None
    )


# ============================================================
# 9. NHAN DIEN TIN HIEU CUA BON NHOM
# ============================================================

def detect_signals(texts, description=None):

    normalized = normalize_texts(texts, description)

    signals = {

        group: {}

        for group in GROUPS
    }

    weak_owner = False

    negated_matches = 0

    for text in normalized:

        clauses = CLAUSE_SEPARATOR.split(
            text
        )

        for clause in clauses:

            clause = clause.strip()

            if not clause:
                continue

            # Ngu canh nguoi dang dang tim thue
            # khong du de ket luan la chu nha
            if SEEKING_PATTERN.search(
                clause
            ):
                continue

            if WEAK_OWNER_PATTERN.search(
                clause
            ):

                weak_owner = True

            for group, rules in (
                COMPILED_RULES.items()
            ):

                for rule_id, pattern, reason in rules:

                    for match in pattern.finditer(
                        clause
                    ):

                        if is_negated(

                            clause,

                            match.start()

                        ):

                            negated_matches += 1

                            continue

                        # Moi quy tac chi tinh mot lan,
                        # tranh tang diem do lap tieu de
                        signals[group][rule_id] = (
                            reason
                        )

    return {

        "signals": signals,

        "weak_owner_signal": weak_owner,

        "negated_matches": negated_matches,

        "texts_used": len(normalized)
    }


# ============================================================
# 10. DU DOAN NHOM NGUOI DANG
# ============================================================

def predict_owner(
    texts,
    source=None,
    features=None,
    description=None
):

    # source va features duoc giu de tuong thich
    # API /score trong cac commit sau.
    #
    # Baseline chi su dung noi dung tu khoa.

    detected = detect_signals(texts, description)

    signals = detected["signals"]

    signal_counts = {

        group: len(
            signals[group]
        )

        for group in GROUPS
    }

    active_groups = [

        group

        for group in GROUPS

        if signal_counts[group] > 0
    ]

    result = {

        "predicted_group": None,

        "owner_score": None,

        "reasons": [],

        "model_name": MODEL_NAME,

        "model_version": MODEL_VERSION,

        "status": "no_evidence",

        "signal_counts": signal_counts,

        "texts_used": detected["texts_used"],

        "weak_owner_signal":
            detected["weak_owner_signal"],

        "negated_matches":
            detected["negated_matches"]
    }

    # Khong co tieu de hop le
    if detected["texts_used"] == 0:

        result["status"] = "empty_text"

        result["reasons"] = [

            "Không có tiêu đề hợp lệ"
        ]

        return result

    # Khong co tin hieu manh
    if not active_groups:

        if detected["weak_owner_signal"]:

            result["reasons"] = [

                "Có dấu hiệu không qua trung gian",

                "Chưa đủ căn cứ xác định vai trò"
            ]

        else:

            result["reasons"] = [

                "Không tìm thấy từ khóa đủ rõ"
            ]

        return result

    # Co tu khoa cua nhieu nhom
    if len(active_groups) > 1:

        result["status"] = (
            "conflicting_signals"
        )

        result["reasons"] = [

            "Có tín hiệu thuộc nhiều nhóm người đăng"
        ]

        return result

    # Chi mot nhom co tin hieu manh
    predicted_group = active_groups[0]

    result["predicted_group"] = (
        predicted_group
    )

    result["owner_score"] = (
        OWNER_SCORES[predicted_group]
    )

    result["status"] = "classified"

    result["reasons"] = list(

        signals[
            predicted_group
        ].values()
    )

    if (

        predicted_group == "chinh_chu"

        and detected["weak_owner_signal"]
    ):

        result["reasons"].append(

            "Có thêm dấu hiệu không qua trung gian"
        )

    return result


# ============================================================
# 11. THONG KE NHOM DU DOAN
# ============================================================

def count_predictions(results):

    counts = Counter()

    for result in results:

        group = result.get(
            "predicted_group"
        )

        if group in GROUPS:

            counts[group] += 1

        else:

            counts["unclassified"] += 1

    return {

        **{

            group: counts[group]

            for group in GROUPS
        },

        "unclassified":
            counts["unclassified"]
    }


# ============================================================
# 12. CHAY THU CHUONG TRINH
# ============================================================

if __name__ == "__main__":

    import json

    examples = [

        [
            "Chính chủ cho thuê phòng",
            "Miễn trung gian"
        ],

        [
            "Chuyên môi giới, nhận ký gửi nhà đất"
        ],

        [
            "Pass lại phòng do chuyển công tác"
        ],

        [
            "Đơn vị vận hành chung cư mini"
        ],

        [
            "Cho thuê phòng đẹp 25m2"
        ],

        [
            "Chính chủ cho thuê",
            "Nhận ký gửi bất động sản"
        ]
    ]

    for index, texts in enumerate(
        examples,
        1
    ):

        print("=" * 60)

        print(f"TEST {index}")

        print(

            json.dumps(

                predict_owner(texts),

                ensure_ascii=False,

                indent=2
            )
        )
