
import math
import unicodedata

from api_contract import normalize_api_response


# 1. Cac truong can danh gia
API_FIELDS = (
    "price_vnd",
    "area_m2",
    "property_type",
    "bedrooms"
)

NLP_FIELDS = (
    "owner_name",
    "address"
)

EVALUATION_FIELDS = API_FIELDS + NLP_FIELDS

PROPERTY_TYPES = {
    "nha_nguyen_can",
    "chung_cu",
    "can_ho_mini",
    "phong_tro"
}

SKIP = "SKIP"

UNREVIEWED = "UNREVIEWED"


# 2. Tinh ty le phan tram
def percentage(value, total):

    return (
        round(100 * value / total, 2)
        if total
        else None
    )


# 3. Chuan hoa chuoi de so sanh
def normalize_string(value):

    if value is None:
        return None

    value = unicodedata.normalize(
        "NFC",
        value
    )

    value = " ".join(
        value.casefold().split()
    )

    return value or None


def canonical(field, value):

    if field in NLP_FIELDS:

        return normalize_string(value)

    return value


# 4. Kiem tra nhan thu cong
def validate_gold(field, value):

    if field not in EVALUATION_FIELDS:

        raise ValueError("Unknown field")

    if value == UNREVIEWED:

        raise ValueError("Label not reviewed")

    if value == SKIP:

        return SKIP

    if value is None:

        return None

    if field == "price_vnd":

        if type(value) is not int or value <= 0:

            raise ValueError("Invalid price")

    elif field == "area_m2":

        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or value <= 0
        ):

            raise ValueError("Invalid area")

    elif field == "bedrooms":

        if type(value) is not int or value < 0:

            raise ValueError("Invalid bedrooms")

    elif field == "property_type":

        if (
            not isinstance(value, str)
            or value not in PROPERTY_TYPES
        ):

            raise ValueError("Invalid property type")

    elif field in NLP_FIELDS:

        if (
            not isinstance(value, str)
            or not value.strip()
        ):

            raise ValueError("Invalid text label")

    return canonical(field, value)


# 5. Chuan hoa ket qua mo hinh
def normalize_prediction(result):

    normalized = normalize_api_response(
        result
    )

    for field in NLP_FIELDS:

        value = result.get(field)

        normalized[field] = (
            normalize_string(value)
            if isinstance(value, str)
            else None
        )

    return normalized


# 6. Tinh chi so cho tung truong
def score_field(field, gold_values, predictions):

    tp = 0
    fp = 0
    fn = 0
    tn = 0

    wrong_value = 0

    evaluated = 0
    skipped = 0

    for gold, predicted in zip(
        gold_values,
        predictions,
        strict=True
    ):

        gold = validate_gold(
            field,
            gold
        )

        if gold == SKIP:

            skipped += 1
            continue

        predicted = canonical(
            field,
            predicted
        )

        evaluated += 1

        # Khong co gia tri va khong du doan
        if gold is None and predicted is None:

            tn += 1

        # Du doan dung gia tri
        elif gold == predicted:

            tp += 1

        # Du doan khi khong co nhan
        elif gold is None:

            fp += 1

        # Bo sot gia tri co trong nhan
        elif predicted is None:

            fn += 1

        # Du doan sai gia tri
        else:

            fp += 1
            fn += 1

            wrong_value += 1

    return {

        "evaluated": evaluated,

        "skipped": skipped,

        "tp": tp,

        "fp": fp,

        "fn": fn,

        "tn": tn,

        "wrong_value": wrong_value,

        "gold_positive": tp + fn,

        "predicted_positive": tp + fp,

        "precision_percent": percentage(
            tp,
            tp + fp
        ),

        "recall_percent": percentage(
            tp,
            tp + fn
        ),

        "f1_percent": percentage(
            2 * tp,
            2 * tp + fp + fn
        ),

        "exact_match_percent": percentage(
            tp + tn,
            evaluated
        ),

        "coverage_percent": percentage(
            tp + fp,
            evaluated
        )
    }


# 7. Danh gia toan bo cac truong
def evaluate_predictions(
    gold_rows,
    prediction_rows
):

    if len(gold_rows) != len(prediction_rows):

        raise ValueError(
            "Gold and prediction size mismatch"
        )

    return {

        field: score_field(

            field,

            [
                row[field]
                for row in gold_rows
            ],

            [
                row.get(field)
                for row in prediction_rows
            ]
        )

        for field in EVALUATION_FIELDS
    }
