"""Tests for Commit 29 baseline reference audit."""

import pytest

from owner_dataset import (
    ABSTAIN,
    task_data
)

from evaluate_owner_review import evaluate_review


def make_row(index, text, source="chotot"):

    return {
        "sample_id": f"test-{index}",
        "poster_key": index,
        "split_group": f"cluster:{index}",
        "source": source,
        "features": {
            "n_listings": 1,
            "n_locations": 1,
            "n_property_types": 1,
            "source_active_ads": None,
            "is_company_ad": None
        },
        "texts": [text]
    }


def make_manifest(rows):

    return {
        "schema_version": 1,
        "batch_id": "test-batch",
        "rows": rows
    }


def make_task(row, label):

    return {
        "data": task_data(row),
        "annotations": [
            {
                "result": [
                    {
                        "from_name": "poster_group",
                        "to_name": "text",
                        "type": "choices",
                        "value": {
                            "choices": [label]
                        }
                    }
                ]
            }
        ]
    }


# 1. Agreement with an accepted reference

def test_accepted_agreement():

    row = make_row(
        1,
        "Chinh chu cho thue nha"
    )

    report = evaluate_review(
        make_manifest([row]),
        [make_task(row, "chinh_chu")]
    )

    assert report["total_reviewed_samples"] == 1

    assert (
        report["accepted_reference_analysis"]
        ["agreement"] == 1
    )

    assert report["independent_test_set"] is False


# 2. Baseline abstains on an accepted reference

def test_baseline_abstains():

    row = make_row(
        1,
        "Phong tro 25m2"
    )

    report = evaluate_review(
        make_manifest([row]),
        [make_task(row, "chinh_chu")]
    )

    assert (
        report["accepted_reference_analysis"]
        ["baseline_abstained"] == 1
    )


# 3. Different predicted class

def test_different_class():

    row = make_row(
        1,
        "Chinh chu cho thue nha"
    )

    report = evaluate_review(
        make_manifest([row]),
        [make_task(row, "moi_gioi")]
    )

    assert (
        report["accepted_reference_analysis"]
        ["different_class"] == 1
    )


# 4. Both reference and baseline abstain

def test_abstention_agreement():

    row = make_row(
        1,
        "Phong tro 25m2"
    )

    report = evaluate_review(
        make_manifest([row]),
        [make_task(row, ABSTAIN)]
    )

    assert (
        report["abstained_reference_analysis"]
        ["both_abstained"] == 1
    )

    assert report["accepted_reference_samples"] == 0


# 5. Baseline classifies an abstained reference

def test_classification_on_abstained_reference():

    row = make_row(
        1,
        "Chinh chu cho thue"
    )

    report = evaluate_review(
        make_manifest([row]),
        [make_task(row, ABSTAIN)]
    )

    assert (
        report["abstained_reference_analysis"]
        ["baseline_classified"] == 1
    )


# 6. Predictions alone cannot become references

def test_reject_unreviewed():

    row = make_row(
        1,
        "Chinh chu cho thue"
    )

    task = {
        "data": task_data(row),
        "predictions": [
            {
                "result": []
            }
        ]
    }

    with pytest.raises(
        ValueError,
        match="Unresolved annotations"
    ):
        evaluate_review(
            make_manifest([row]),
            [task]
        )


# 7. Missing classes prevent full macro F1

def test_missing_class_macro_f1():

    row = make_row(
        1,
        "Chinh chu cho thue"
    )

    report = evaluate_review(
        make_manifest([row]),
        [make_task(row, "chinh_chu")]
    )

    metrics = (
        report["accepted_reference_analysis"]
        ["diagnostic_metrics"]
    )

    assert metrics["macro_f1_percent"] is None

    assert metrics["all_four_classes_present"] is False


# 8. Source-level statistics

def test_source_statistics():

    first = make_row(
        1,
        "Chinh chu cho thue",
        "chotot"
    )

    second = make_row(
        2,
        "Phong tro 25m2",
        "phongtro123"
    )

    report = evaluate_review(
        make_manifest([first, second]),
        [
            make_task(first, "chinh_chu"),
            make_task(second, ABSTAIN)
        ]
    )

    assert report["total_reviewed_samples"] == 2

    assert (
        report["by_source"]["chotot"]
        ["classified"] == 1
    )

    assert (
        report["by_source"]["phongtro123"]
        ["abstained"] == 1
    )

    assert report["models_trained"] == 0