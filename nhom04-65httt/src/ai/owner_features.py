
"""Commit 18 - Feature engineering for Owner Score."""

import math
import re

from itertools import combinations
from collections.abc import Mapping

from owner_dataset import GROUPS

from owner_baseline import (
    normalize_texts,
    detect_signals
)


# ============================================================
# 1. FEATURE SCHEMA
# ============================================================

FEATURE_VERSION = "1.1"

COUNT_FIELDS = (
    "n_listings",
    "n_locations",
    "n_property_types",
    "source_active_ads"
)

BEHAVIOR_FEATURES = tuple(

    f"{field}_log"

    for field in COUNT_FIELDS

) + (
    "company_ad",
)

MISSING_FEATURES = tuple(

    f"{field}_missing"

    for field in COUNT_FIELDS

) + (
    "company_ad_missing",
)

CONTENT_FEATURES = tuple(

    f"keyword_{group}_count"

    for group in GROUPS

) + (

    "weak_owner_signal",
    "negated_keyword_count",
    "broker_mention",
    "operator_mention",
    "seeking_mention"
)

TEXT_FEATURES = (

    "title_count",
    "mean_title_words",
    "similarity_pair_count",
    "mean_jaccard_similarity",
    "max_jaccard_similarity"
)

FEATURE_NAMES = (

    BEHAVIOR_FEATURES

    + MISSING_FEATURES

    + CONTENT_FEATURES

    + TEXT_FEATURES
)


# Khi su dung company_ad de tao nhan yeu,
# khong dung chinh co nay de huan luyen.

WEAK_TRAIN_FEATURE_NAMES = tuple(

    name

    for name in FEATURE_NAMES

    if name not in (

        "company_ad",

        "company_ad_missing"
    )
)


# ============================================================
# 2. KIEM TRA GIA TRI HANH VI
# ============================================================

def valid_count(value):

    return (

        type(value) is int

        and value >= 0
    )


def encode_count(value):

    if not valid_count(value):

        return 0.0, 1.0

    return math.log1p(value), 0.0


def encode_company_ad(value):

    if type(value) is not bool:

        return 0.0, 1.0

    return float(value), 0.0


# ============================================================
# 3. XAY DUNG DAC TRUNG HANH VI
# ============================================================

def behavior_features(features):

    if features is None:

        features = {}

    if not isinstance(features, Mapping):

        raise ValueError(
            "features must be a mapping"
        )

    result = {}

    for field in COUNT_FIELDS:

        encoded, missing = encode_count(

            features.get(field)
        )

        result[f"{field}_log"] = encoded

        result[f"{field}_missing"] = missing

    company, missing = encode_company_ad(

        features.get("is_company_ad")
    )

    result["company_ad"] = company

    result["company_ad_missing"] = missing

    return result


# ============================================================
# 4. CAC TIN HIEU NOI DUNG MO RONG
# ============================================================

BROKER_PATTERN = re.compile(

    r"\b(?:moi gioi|"

    r"trung gian|"

    r"ky gui|"

    r"hoa hong|"

    r"phi gioi thieu|"

    r"nguon hang)\b"
)

OPERATOR_PATTERN = re.compile(

    r"\b(?:he thong|"

    r"toa nha|"

    r"quan ly|"

    r"van hanh|"

    r"chuoi can ho|"

    r"can ho dich vu)\b"
)

SEEKING_PATTERN = re.compile(

    r"\b(?:can thue|"

    r"tim thue|"

    r"muon thue|"

    r"tim phong|"

    r"tim nha)\b"
)


def has_pattern(texts, pattern):

    return float(

        any(

            pattern.search(text)

            for text in texts
        )
    )


# ============================================================
# 5. DAC TRUNG TU KHOA
# ============================================================

def content_features(texts, description=None):

    detected = detect_signals(texts, description)

    normalized = normalize_texts(texts, description)

    result = {}

    for group in GROUPS:

        result[
            f"keyword_{group}_count"
        ] = float(

            len(
                detected["signals"][group]
            )
        )

    result["weak_owner_signal"] = float(

        detected["weak_owner_signal"]
    )

    result["negated_keyword_count"] = float(

        detected["negated_matches"]
    )

    # Cac tin hieu mo rong chi la dac trung.
    # Khong tu dong su dung chung lam nhan.

    result["broker_mention"] = has_pattern(

        normalized,

        BROKER_PATTERN
    )

    result["operator_mention"] = has_pattern(

        normalized,

        OPERATOR_PATTERN
    )

    result["seeking_mention"] = has_pattern(

        normalized,

        SEEKING_PATTERN
    )

    return result


# ============================================================
# 6. TOKENIZATION
# ============================================================

MASK_PATTERN = re.compile(

    r"\[(?:sdt|email|link)\]"
)

TOKEN_PATTERN = re.compile(
    r"[a-z]+"
)


def tokenize_title(text):

    # Van ban dau vao da duoc fold_text
    # Loai placeholder va gia tri so
    # khoi phep tinh do tuong dong.

    text = MASK_PATTERN.sub(
        " ",
        text
    )

    return TOKEN_PATTERN.findall(
        text
    )


# ============================================================
# 7. JACCARD SIMILARITY
# ============================================================

def jaccard_similarity(tokens_a, tokens_b):

    a = set(tokens_a)

    b = set(tokens_b)

    union = a | b

    if not union:

        return 0.0

    return (

        len(a & b)

        / len(union)
    )


# ============================================================
# 8. DAC TRUNG VAN BAN VA TUONG DONG
# ============================================================

def text_features(texts):

    normalized = normalize_texts(
        texts
    )

    tokens = [

        tokenize_title(text)

        for text in normalized
    ]

    usable = [

        row

        for row in tokens

        if row
    ]

    similarities = [

        jaccard_similarity(a, b)

        for a, b in combinations(
            usable,
            2
        )
    ]

    mean_words = (

        sum(map(len, tokens))

        / len(tokens)

        if tokens

        else 0.0
    )

    mean_similarity = (

        sum(similarities)

        / len(similarities)

        if similarities

        else 0.0
    )

    max_similarity = (

        max(similarities)

        if similarities

        else 0.0
    )

    return {

        "title_count": float(
            len(normalized)
        ),

        "mean_title_words":
            mean_words,

        "similarity_pair_count": float(
            len(similarities)
        ),

        "mean_jaccard_similarity":
            mean_similarity,

        "max_jaccard_similarity":
            max_similarity
    }


# ============================================================
# 9. KET HOP TOAN BO DAC TRUNG
# ============================================================

def build_features(
    features=None,
    texts=None,
    description=None
):

    result = {

        **behavior_features(features),

        **content_features(texts, description),

        **text_features(texts)
    }

    # Giu thu tu feature co dinh.

    return {

        name: result[name]

        for name in FEATURE_NAMES
    }


# ============================================================
# 10. CHUYEN THANH VECTOR HUAN LUYEN
# ============================================================

def feature_vector(
    features=None,
    texts=None,
    use_weak_labels=False,
    description=None
):

    values = build_features(

        features,

        texts,
        description
    )

    names = (

        WEAK_TRAIN_FEATURE_NAMES

        if use_weak_labels

        else FEATURE_NAMES
    )

    return [

        values[name]

        for name in names
    ]


# ============================================================
# 11. XAC DINH UNG VIEN NHAN YEU
# ============================================================

def weak_label_status(
    row,
    values,
    reserved_groups,
    reserved_posters
):

    if (

        row["split_group"] in reserved_groups

        or row["poster_key"] in reserved_posters
    ):

        return "reserved_manual_sample"

    if row["source"] != "chotot":

        return "unsupported_source"

    company = row["features"].get(

        "is_company_ad"
    )

    if company is None:

        return "missing_company_ad"

    if type(company) is not bool:

        return "invalid_company_ad"

    if company is False:

        return "company_ad_false"

    # Bo qua neu co tin hieu ro cua lop khac.

    conflicting = any(

        values[
            f"keyword_{group}_count"
        ] > 0

        for group in GROUPS

        if group != "moi_gioi"
    )

    if conflicting:

        return "conflicting_keyword_signals"

    return "candidate"


# ============================================================
# 12. CHAY THU FEATURE ENGINEERING
# ============================================================

if __name__ == "__main__":

    import json

    sample_features = {

        "n_listings": 30,

        "n_locations": 5,

        "n_property_types": 3,

        "source_active_ads": 20,

        "is_company_ad": True
    }

    sample_texts = [

        "Chuyên môi giới căn hộ cho thuê",

        "Nhận ký gửi nhà đất",

        "Cho thuê căn hộ dịch vụ"
    ]

    result = build_features(

        sample_features,

        sample_texts
    )

    print(

        json.dumps(

            {

                "feature_version": FEATURE_VERSION,

                "feature_count": len(FEATURE_NAMES),

                "weak_train_feature_count": len(
                    WEAK_TRAIN_FEATURE_NAMES
                ),

                "features": result
            },

            ensure_ascii=False,

            indent=2
        )
    )
