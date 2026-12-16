import pytest

from extraction_metrics import EVALUATION_FIELDS
from label_extraction_raw import convert
from review_extraction import suggest, VERSION


def test_review_fields_and_missing_values():
    result = suggest("Phòng trọ giá thỏa thuận, diện tích chưa rõ. Địa chỉ: Ngõ 2. Gặp Mai",
                     {"property_type": "phong_tro", "owner_name": "mai"})
    data = {r["from_name"]: r["value"] for r in result}
    assert set(data) == set(EVALUATION_FIELDS)
    assert data["area_m2"] == {"text": ["SKIP"]}
    assert data["bedrooms"] == {"text": ["-"]}
    assert data["owner_name"] == {"text": ["Mai"]}
    assert data["address"] == {"text": ["Ngõ 2"]}
    assert data["property_type"] == {"choices": ["phong_tro"]}


def test_review_cannot_be_imported_as_blind_gold():
    data = {"sample_id": "a", "source": "chotot", "text": "Phòng trọ"}
    result = suggest(data["text"], {})
    task = {"data": dict(data, review_source=VERSION),
            "annotations": [{"result": result}], "predictions": [{"result": result}]}
    with pytest.raises(ValueError):
        convert([task], [{"data": data}])


def test_review_source_stays_excluded_without_prediction_objects():
    data = {"sample_id": "a", "source": "chotot", "text": "Phòng trọ"}
    task = {"data": dict(data, review_source=VERSION),
            "annotations": [{"result": suggest(data["text"], {})}]}
    with pytest.raises(ValueError):
        convert([task], [{"data": data}])
