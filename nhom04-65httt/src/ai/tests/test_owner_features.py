
import math

import pytest

from owner_features import (

    FEATURE_NAMES,

    WEAK_TRAIN_FEATURE_NAMES,

    encode_count,

    encode_company_ad,

    build_features,

    feature_vector,

    content_features,

    jaccard_similarity,

    text_features,

    weak_label_status
)

from evaluate_owner_features import (

    collect_weak_candidates,

    company_ad_state
)


# ============================================================
# 1. KIEM TRA LOG TRANSFORMATION (5 TEST)
# ============================================================

@pytest.mark.parametrize(

    "value, expected",

    [

        (0, (0.0, 0.0)),

        (10, (math.log1p(10), 0.0)),

        (None, (0.0, 1.0)),

        (-1, (0.0, 1.0)),

        (True, (0.0, 1.0))
    ]
)
def test_encode_count(value, expected):

    assert encode_count(value) == expected


# ============================================================
# 2. KIEM TRA COMPANY_AD (4 TEST)
# ============================================================

@pytest.mark.parametrize(

    "value, expected",

    [

        (True, (1.0, 0.0)),

        (False, (0.0, 0.0)),

        (None, (0.0, 1.0)),

        ("true", (0.0, 1.0))
    ]
)
def test_encode_company(value, expected):

    assert encode_company_ad(value) == expected


# ============================================================
# 3. KIEM TRA JACCARD (4 TEST)
# ============================================================

@pytest.mark.parametrize(

    "a, b, expected",

    [

        (
            ["cho", "thue"],
            ["cho", "thue"],
            1.0
        ),

        (
            ["cho", "thue"],
            ["phong", "dep"],
            0.0
        ),

        (
            ["cho", "thue", "phong", "dep"],
            ["cho", "thue", "phong", "moi"],
            0.6
        ),

        (
            [],
            [],
            0.0
        )
    ]
)
def test_jaccard(a, b, expected):

    assert jaccard_similarity(

        a,

        b

    ) == pytest.approx(expected)


# ============================================================
# 4. KIEM TRA FEATURE SCHEMA
# ============================================================

def test_feature_schema():

    values = build_features(

        {},

        ["Chính chủ cho thuê"]
    )

    assert len(FEATURE_NAMES) == 24

    assert len(WEAK_TRAIN_FEATURE_NAMES) == 22

    assert tuple(values) == FEATURE_NAMES

    assert all(

        math.isfinite(value)

        for value in values.values()
    )

    assert "poster_key" not in values

    assert "split_group" not in values

    assert "label" not in values


# ============================================================
# 5. KIEM TRA VECTOR KHONG CHUA COMPANY_AD
# ============================================================

def test_weak_training_vector():

    assert "company_ad" not in (

        WEAK_TRAIN_FEATURE_NAMES
    )

    assert "company_ad_missing" not in (

        WEAK_TRAIN_FEATURE_NAMES
    )

    first = feature_vector(

        {"is_company_ad": True},

        ["Cho thuê phòng"],

        use_weak_labels=True
    )

    second = feature_vector(

        {"is_company_ad": False},

        ["Cho thuê phòng"],

        use_weak_labels=True
    )

    assert len(first) == 22

    assert first == second


# ============================================================
# 6. KIEM TRA DU LIEU HANH VI THIEU
# ============================================================

def test_missing_features():

    values = build_features()

    assert values["n_listings_missing"] == 1.0

    assert values["company_ad_missing"] == 1.0

    assert values["title_count"] == 0.0


# ============================================================
# 7. KIEM TRA DAC TRUNG TU KHOA
# ============================================================

def test_keyword_features():

    values = content_features([

        "Chính chủ cho thuê",

        "Nhận ký gửi bất động sản"
    ])

    assert values[
        "keyword_chinh_chu_count"
    ] > 0

    assert values[
        "keyword_moi_gioi_count"
    ] > 0

    assert values["broker_mention"] == 1.0


# ============================================================
# 8. PHAN BIET PHU DINH VA DE CAP
# ============================================================

def test_negated_keyword_feature():

    values = content_features([

        "Không nhận ký gửi"
    ])

    assert values[
        "keyword_moi_gioi_count"
    ] == 0

    assert values[
        "negated_keyword_count"
    ] > 0

    assert values["broker_mention"] == 1.0


# ============================================================
# 9. KHONG CO CAP TIEU DE
# ============================================================

def test_single_title_similarity():

    values = text_features([

        "Cho thuê phòng"
    ])

    assert values["title_count"] == 1.0

    assert values[
        "similarity_pair_count"
    ] == 0.0

    assert values[
        "mean_jaccard_similarity"
    ] == 0.0


# ============================================================
# 10. KIEM TRA TUONG DONG HAI TIEU DE
# ============================================================

def test_multiple_title_similarity():

    values = text_features([

        "Cho thuê phòng đẹp",

        "Cho thuê phòng mới"
    ])

    assert values["title_count"] == 2.0

    assert values[
        "similarity_pair_count"
    ] == 1.0

    assert values[
        "mean_jaccard_similarity"
    ] == pytest.approx(0.6)

    assert values[
        "max_jaccard_similarity"
    ] == pytest.approx(0.6)


# ============================================================
# 11. DU LIEU GIA LAP CHO NHAN YEU
# ============================================================

def make_row(

    key=1,

    group="cluster:1",

    source="chotot",

    company=True,

    texts=None
):

    return {

        "poster_key": key,

        "split_group": group,

        "source": source,

        "features": {

            "is_company_ad": company
        },

        "texts": (

            ["Cho thuê căn hộ"]

            if texts is None

            else texts
        )
    }


# ============================================================
# 12. KIEM TRA UNG VIEN NHAN YEU (6 TEST)
# ============================================================

@pytest.mark.parametrize(

    "source, company, texts, expected",

    [

        (
            "chotot",
            True,
            ["Cho thuê căn hộ"],
            "candidate"
        ),

        (
            "chotot",
            False,
            ["Cho thuê căn hộ"],
            "company_ad_false"
        ),

        (
            "chotot",
            None,
            ["Cho thuê căn hộ"],
            "missing_company_ad"
        ),

        (
            "phongtro123",
            True,
            ["Cho thuê căn hộ"],
            "unsupported_source"
        ),

        (
            "chotot",
            True,
            ["Chính chủ cho thuê"],
            "conflicting_keyword_signals"
        ),

        (
            "chotot",
            True,
            ["Pass lại phòng"],
            "conflicting_keyword_signals"
        )
    ]
)
def test_weak_label_candidates(

    source,

    company,

    texts,

    expected
):

    row = make_row(

        source=source,

        company=company,

        texts=texts
    )

    values = build_features(

        row["features"],

        row["texts"]
    )

    assert weak_label_status(

        row,

        values,

        set(),

        set()

    ) == expected


# ============================================================
# 13. KHONG TRUNG TAP GAN NHAN THU CONG
# ============================================================

def test_reserved_group_excluded():

    row = make_row()

    values = build_features(

        row["features"],

        row["texts"]
    )

    selected, statuses = collect_weak_candidates(

        [row],

        [values],

        {"cluster:1"},

        set()
    )

    assert selected == []

    assert statuses[
        "reserved_manual_sample"
    ] == 1


# ============================================================
# 14. LOAI CUM NHAN YEU TRUNG LAP
# ============================================================

def test_duplicate_weak_clusters():

    rows = [

        make_row(key=1),

        make_row(key=2)
    ]

    vectors = [

        build_features(

            row["features"],

            row["texts"]
        )

        for row in rows
    ]

    selected, statuses = collect_weak_candidates(

        rows,

        vectors,

        set(),

        set()
    )

    assert len(selected) == 1

    assert statuses[
        "duplicate_weak_cluster"
    ] == 1

    assert selected[0]["label_source"] == "weak"

    assert not selected[0]["label_verified"]

    assert "texts" not in selected[0]


# ============================================================
# 15. KIEM TRA MAU THUAN TRONG CUNG CUM
# ============================================================

def test_conflicting_cluster_excluded():

    rows = [

        make_row(key=1),

        make_row(

            key=2,

            texts=["Chính chủ cho thuê"]
        )
    ]

    vectors = [

        build_features(

            row["features"],

            row["texts"]
        )

        for row in rows
    ]

    selected, statuses = collect_weak_candidates(

        rows,

        vectors,

        set(),

        set()
    )

    assert selected == []

    assert statuses[
        "conflicting_cluster_signals"
    ] == 1


# ============================================================
# 16. KIEM TRA TRANG THAI COMPANY_AD
# ============================================================

def test_company_ad_states():

    assert company_ad_state(True) == "true"

    assert company_ad_state(False) == "false"

    assert company_ad_state(None) == "missing"

    assert company_ad_state(1) == "invalid"


def test_description_only_affects_content():
    titles = [f"Phòng {i}" for i in range(5)]
    values = build_features({}, titles, "Chính chủ cho thuê")
    assert values["keyword_chinh_chu_count"] == 1
    assert values["title_count"] == 5
    assert build_features({}, titles, None) == build_features({}, titles)
    assert build_features({}, titles, "Không nhận ký gửi")["keyword_moi_gioi_count"] == 0
