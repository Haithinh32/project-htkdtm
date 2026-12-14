
import pytest

from owner_baseline import (
    predict_owner,
    detect_signals,
    normalize_texts,
    OWNER_SCORES
)

from evaluate_owner_baseline import (
    classification_metrics,
    evaluate_gold_rows
)


# ============================================================
# 1. KIEM TRA PHAN LOAI BON NHOM (8 TEST)
# ============================================================

@pytest.mark.parametrize(

    "text, expected",

    [

        (
            "Chính chủ cho thuê phòng",
            "chinh_chu"
        ),

        (
            "Phong nha minh cho thue",
            "chinh_chu"
        ),

        (
            "Nhận ký gửi nhà đất",
            "moi_gioi"
        ),

        (
            "CHUYEN MOI GIOI",
            "moi_gioi"
        ),

        (
            "Pass lại phòng đang thuê",
            "pass_phong"
        ),

        (
            "Tìm bạn ở ghép",
            "pass_phong"
        ),

        (
            "Đơn vị vận hành chung cư mini",
            "van_hanh_mini"
        ),

        (
            "Hệ thống căn hộ dịch vụ",
            "van_hanh_mini"
        )
    ]
)
def test_classification(text, expected):

    result = predict_owner(
        [text]
    )

    assert result["predicted_group"] == expected

    assert result["status"] == "classified"

    assert result["owner_score"] == (
        OWNER_SCORES[expected]
    )

    assert result["reasons"]


# ============================================================
# 2. KIEM TRA NGU CANH PHU DINH (5 TEST)
# ============================================================

@pytest.mark.parametrize(

    "text, expected",

    [

        (
            "Chính chủ cho thuê, "
            "không qua môi giới",
            "chinh_chu"
        ),

        (
            "Không nhận ký gửi",
            None
        ),

        (
            "Không phải chính chủ",
            None
        ),

        (
            "Không thu phí môi giới",
            None
        ),

        (
            "Cần thuê nhà chính chủ",
            None
        )
    ]
)
def test_negation(text, expected):

    result = predict_owner(
        [text]
    )

    assert result["predicted_group"] == expected


# ============================================================
# 3. KHONG SUY DIEN LOAI HINH THANH VAI TRO (3 TEST)
# ============================================================

@pytest.mark.parametrize(

    "text",

    [

        "Cho thuê chung cư mini 30m2",

        "Cho thuê phòng trọ giá rẻ",

        "Cho thuê căn hộ, miễn trung gian"
    ]
)
def test_insufficient_evidence(text):

    result = predict_owner(
        [text]
    )

    assert result["status"] == "no_evidence"

    assert result["predicted_group"] is None

    assert result["owner_score"] is None


# ============================================================
# 4. KIEM TRA TIN HIEU MAU THUAN
# ============================================================

def test_conflicting_signals():

    result = predict_owner([

        "Chính chủ cho thuê",

        "Nhận ký gửi nhà đất"
    ])

    assert result["status"] == (
        "conflicting_signals"
    )

    assert result["predicted_group"] is None

    assert result["owner_score"] is None


# ============================================================
# 5. KIEM TRA TIEU DE TRONG
# ============================================================

def test_empty_text():

    result = predict_owner(
        ["", "   ", None]
    )

    assert result["status"] == "empty_text"

    assert result["predicted_group"] is None

    assert result["owner_score"] is None


# ============================================================
# 6. KHONG TANG TIN HIEU KHI LAP TIEU DE
# ============================================================

def test_duplicate_titles():

    result = detect_signals([

        "Chính chủ cho thuê",

        "CHÍNH CHỦ CHO THUÊ",

        "Chính chủ cho thuê"
    ])

    assert result["texts_used"] == 1

    assert len(

        result["signals"]["chinh_chu"]

    ) == 1


# ============================================================
# 7. GIOI HAN NAM TIEU DE
# ============================================================

def test_max_five_texts():

    texts = [

        f"Tieu de {i}"

        for i in range(10)
    ]

    assert len(
        normalize_texts(texts)
    ) == 5


# ============================================================
# 8. BASELINE KHONG SU DUNG DAC TRUNG HANH VI
# ============================================================

def test_behavior_features_ignored():

    texts = [
        "Chính chủ cho thuê"
    ]

    first = predict_owner(

        texts,

        source="chotot",

        features={

            "n_listings": 1,

            "is_company_ad": False
        }
    )

    second = predict_owner(

        texts,

        source="phongtro123",

        features={

            "n_listings": 100,

            "is_company_ad": True
        }
    )

    assert first == second


# ============================================================
# 9. KIEM TRA CHI SO PHAN LOAI CO ABSTAIN
# ============================================================

def test_classification_metrics():

    gold = [

        "chinh_chu",

        "chinh_chu",

        "moi_gioi",

        "pass_phong",

        "van_hanh_mini"
    ]

    predicted = [

        "chinh_chu",

        None,

        "moi_gioi",

        "chinh_chu",

        "van_hanh_mini"
    ]

    report = classification_metrics(

        gold,

        predicted
    )

    assert report["total_samples"] == 5

    assert report["classified_samples"] == 4

    assert report["unclassified_samples"] == 1

    assert report["classification_coverage_percent"] == 80.0

    assert report["overall_accuracy_percent"] == 60.0

    assert report["classified_only_accuracy_percent"] == 75.0

    owner = report["metrics_by_group"]["chinh_chu"]

    assert owner["tp"] == 1

    assert owner["fp"] == 1

    assert owner["fn"] == 1

    assert owner["f1_percent"] == 50.0

    assert report["macro_f1_percent"] == 62.5


# ============================================================
# 10. KHONG BAO CAO MACRO F1 KHI THIEU LOP
# ============================================================

def test_missing_classes():

    report = classification_metrics(

        ["chinh_chu"],

        ["chinh_chu"]
    )

    assert report["macro_f1_percent"] is None

    assert not report["all_four_classes_present"]


# ============================================================
# 11. TU CHOI NHAN YEU TRONG TAP DANH GIA
# ============================================================

def test_weak_label_rejected():

    rows = [

        {

            "poster_key": 1,

            "split_group": "cluster:1",

            "label": "moi_gioi",

            "label_source": "weak",

            "texts": ["Nhận ký gửi"]
        }
    ]

    with pytest.raises(ValueError):

        evaluate_gold_rows(rows)


# ============================================================
# 12. TU CHOI CUM TRUNG LAP
# ============================================================

def test_duplicate_group_rejected():

    rows = [

        {

            "poster_key": key,

            "split_group": "cluster:1",

            "label": "chinh_chu",

            "label_source": "manual",

            "texts": ["Chính chủ"]
        }

        for key in (1, 2)
    ]

    with pytest.raises(ValueError):

        evaluate_gold_rows(rows)
