
import pytest

from types import SimpleNamespace

from extraction_metrics import (
    score_field,
    validate_gold,
    normalize_string
)

from evaluate_extraction import (
    predict_stages
)


# 1. Kiem tra TP, FP, FN, TN
@pytest.mark.parametrize(

    "gold, predicted, expected",

    [
        (3500000, 3500000, (1, 0, 0, 0)),

        (None, 3500000, (0, 1, 0, 0)),

        (3500000, None, (0, 0, 1, 0)),

        (None, None, (0, 0, 0, 1)),

        (3500000, 5000000, (0, 1, 1, 0))
    ]
)
def test_confusion_counts(
    gold,
    predicted,
    expected
):

    result = score_field(

        "price_vnd",

        [gold],

        [predicted]
    )

    actual = (

        result["tp"],

        result["fp"],

        result["fn"],

        result["tn"]
    )

    assert actual == expected


# 2. Kiem tra Precision, Recall va F1
def test_metric_calculation():

    gold = [
        3500000,
        4000000,
        5000000,
        None
    ]

    predicted = [
        3500000,
        4000000,
        None,
        6000000
    ]

    result = score_field(

        "price_vnd",

        gold,

        predicted
    )

    assert result["tp"] == 2

    assert result["fp"] == 1

    assert result["fn"] == 1

    assert result["precision_percent"] == 66.67

    assert result["recall_percent"] == 66.67

    assert result["f1_percent"] == 66.67


# 3. Tu choi nhan sai dinh dang
@pytest.mark.parametrize(

    "field, value",

    [
        ("price_vnd", -100),

        ("price_vnd", True),

        ("area_m2", 0),

        ("bedrooms", 1.5),

        ("property_type", "biet_thu")
    ]
)
def test_invalid_gold(
    field,
    value
):

    with pytest.raises(ValueError):

        validate_gold(field, value)


# 4. Kiem tra nhan bo qua va chua gan nhan
def test_skip_and_unreviewed():

    result = score_field(

        "price_vnd",

        ["SKIP", None],

        [3500000, None]
    )

    assert result["skipped"] == 1

    assert result["evaluated"] == 1

    assert result["tn"] == 1

    assert result["f1_percent"] is None

    with pytest.raises(ValueError):

        validate_gold(

            "price_vnd",

            "UNREVIEWED"
        )


# 5. Chuan hoa ten va dia chi
def test_normalize_string():

    assert normalize_string(

        "  Hà   Nội "

    ) == "hà nội"

    assert normalize_string(None) is None


# 6. Kiem tra ba cau hinh mo hinh
def test_verified_local_stage():

    backend = SimpleNamespace(

        sent_tokenize=lambda text: [text],

        word_tokenize=lambda text: text.split(),

        ner=lambda text: []
    )

    stages = predict_stages(

        "Phòng trọ 25m2, "
        "giá ba triệu rưỡi, 1PN",

        backend=backend
    )

    m1 = stages["M1_regex"]

    m2 = stages["M2_regex_nlp"]

    m3 = stages["M3_verified_local"]

    assert m1["price_vnd"] is None

    assert m2["price_vnd"] is None

    assert m3["price_vnd"] == 3500000

    assert m3["area_m2"] == 25.0

    assert m3["bedrooms"] == 1

    assert m3["property_type"] == "phong_tro"
