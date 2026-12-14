
"""Tests for Commit 20 Owner Score evaluation."""

import copy

import pytest

from owner_dataset import GROUPS, write_json

from train_owner_model import (
    make_demo_data,
    split_manual_rows,
    dataset_digest,
    train_real
)

from owner_features import (
    FEATURE_VERSION,
    WEAK_TRAIN_FEATURE_NAMES
)

from evaluate_owner_models import (
    complete_metrics,
    evaluate_by_source,
    prediction_confidence,
    evaluate_thresholds,
    compare_pair,
    restore_test_rows,
    evaluate_real,
    run_evaluation_demo
)


# ============================================================
# 1. PERFECT CLASSIFICATION
# ============================================================

def test_perfect_metrics():

    labels = list(GROUPS)

    report = complete_metrics(
        labels,
        labels
    )

    assert report["overall_accuracy_percent"] == 100

    assert report["macro_precision_percent"] == 100

    assert report["macro_recall_percent"] == 100

    assert report["macro_f1_percent"] == 100


# ============================================================
# 2. UNCLASSIFIED PREDICTIONS
# ============================================================

def test_unclassified_metrics():

    gold = list(GROUPS)

    report = complete_metrics(
        gold,
        [gold[0], None, gold[2], None]
    )

    assert report["overall_accuracy_percent"] == 50

    assert report["classification_coverage_percent"] == 50

    assert report["classified_only_accuracy_percent"] == 100

    assert report["macro_f1_percent"] == 50

    assert report["macro_precision_percent"] == 50

    assert report["macro_recall_percent"] == 50

    assert report["confusion_matrix"][
        "moi_gioi"
    ]["unclassified"] == 1


# ============================================================
# 3. MISSING CLASSES
# ============================================================

def test_missing_class_macro_metrics():

    report = complete_metrics(
        ["chinh_chu"],
        ["chinh_chu"]
    )

    assert report["overall_accuracy_percent"] == 100

    assert report["macro_precision_percent"] is None

    assert report["macro_recall_percent"] is None

    assert report["macro_f1_percent"] is None


# ============================================================
# 4. EVALUATE DATA SOURCES
# ============================================================

def test_evaluate_by_source():

    rows = [

        {
            "source": "chotot",
            "label": "chinh_chu"
        },

        {
            "source": "phongtro123",
            "label": "moi_gioi"
        }
    ]

    results = evaluate_by_source(

        rows,

        ["chinh_chu", "chinh_chu"]
    )

    assert results["chotot"][
        "overall_accuracy_percent"
    ] == 100

    assert results["phongtro123"][
        "overall_accuracy_percent"
    ] == 0


# ============================================================
# 5. BUILD PREDICTION FIXTURE
# ============================================================

def make_prediction(group, confidence):

    probabilities = {

        label: (1 - confidence) / 3

        for label in GROUPS
    }

    probabilities[group] = confidence

    return {

        "predicted_group": group,

        "probabilities": probabilities
    }


# ============================================================
# 6. CONFIDENCE THRESHOLD
# ============================================================

def test_confidence_threshold():

    gold = list(GROUPS)

    results = [

        make_prediction(group, confidence)

        for group, confidence in zip(
            GROUPS,
            [0.95, 0.8, 0.6, 0.4]
        )
    ]

    report = evaluate_thresholds(
        gold,
        results
    )

    assert report["0.5"][
        "coverage_percent"
    ] == 75

    assert report["0.7"][
        "coverage_percent"
    ] == 50

    assert report["0.9"][
        "coverage_percent"
    ] == 25

    assert report["0.9"][
        "classified_only_accuracy_percent"
    ] == 100


# ============================================================
# 7. INVALID PROBABILITY OUTPUT
# ============================================================

@pytest.mark.parametrize(
    "case",
    ["invalid_sum", "invalid_class", "invalid_value"]
)
def test_invalid_probability(case):

    result = make_prediction(
        "chinh_chu",
        0.9
    )

    if case == "invalid_sum":

        result["probabilities"]["chinh_chu"] = 0.5

    elif case == "invalid_class":

        result["predicted_group"] = "unknown"

    else:

        result["probabilities"]["chinh_chu"] = float("nan")

    with pytest.raises(ValueError):

        prediction_confidence(result)


# ============================================================
# 8. ALL PREDICTIONS REJECTED
# ============================================================

def test_all_predictions_rejected():

    results = [

        make_prediction(group, 0.4)

        for group in GROUPS
    ]

    report = evaluate_thresholds(

        list(GROUPS),

        results,

        thresholds=[0.9]
    )

    assert report["0.9"][
        "coverage_percent"
    ] == 0

    assert report["0.9"][
        "overall_accuracy_percent"
    ] == 0

    assert report["0.9"][
        "classified_only_accuracy_percent"
    ] is None


# ============================================================
# 9. PAIRWISE MODEL COMPARISON
# ============================================================

def test_compare_pair():

    labels = list(GROUPS)

    models = {

        "Baseline": {

            "overall": complete_metrics(

                labels,

                [labels[0], None, labels[2], None]
            )
        },

        "LR1": {

            "overall": complete_metrics(
                labels,
                labels
            )
        }
    }

    report = compare_pair(

        models,

        "Baseline",

        "LR1"
    )

    assert report[
        "overall_accuracy_percent_delta_pp"
    ] == 50

    assert report[
        "macro_f1_percent_delta_pp"
    ] == 50

    assert report[
        "classification_coverage_percent_delta_pp"
    ] == 50


# ============================================================
# 10. SYNTHETIC FILE FIXTURES
# ============================================================

def make_documents():

    rows, weak_rows = make_demo_data()

    manifest = {

        "schema_version": 1,

        "batch_id": "synthetic-test-fixture",

        "rows": [

            {
                key: value

                for key, value in row.items()

                if key not in ("label", "label_source")
            }

            for row in rows
        ]
    }

    # These are synthetic fixtures for testing
    # the manual-data schema, not actual gold.

    gold = {

        "schema_version": 1,

        "batch_id": manifest["batch_id"],

        "rows": [

            {
                **row,
                "label_source": "manual"
            }

            for row in rows
        ]
    }

    weak = {

        "schema_version": 1,

        "feature_version": FEATURE_VERSION,

        "dataset_type": "weak_candidates",

        "feature_names": list(
            WEAK_TRAIN_FEATURE_NAMES
        ),

        "rows": weak_rows
    }

    train, test = split_manual_rows(
        gold["rows"]
    )

    split = {

        "schema_version": 1,

        "dataset_type": "manual_group_split",

        "batch_id": manifest["batch_id"],

        "seed": 42,

        "requested_test_ratio": 0.2,

        "manifest_digest": dataset_digest(manifest),

        "gold_digest": dataset_digest(gold),

        "weak_digest": dataset_digest(weak),

        "train_sample_ids": [
            row["sample_id"] for row in train
        ],

        "test_sample_ids": [
            row["sample_id"] for row in test
        ],

        "train_groups": sorted(
            row["split_group"] for row in train
        ),

        "test_groups": sorted(
            row["split_group"] for row in test
        ),

        "weak_train_groups": sorted(
            row["split_group"] for row in weak_rows
        )
    }

    return manifest, gold, weak, split


# ============================================================
# 11. RESTORE THE FROZEN SPLIT
# ============================================================

def test_restore_split():

    manifest, gold, weak, split = make_documents()

    train, test, weak_rows = restore_test_rows(
        manifest,
        gold,
        split,
        weak
    )

    assert len(train) == 36

    assert len(test) == 12

    assert len(weak_rows) == 8

    assert [
        row["sample_id"]
        for row in test
    ] == split["test_sample_ids"]


# ============================================================
# 12. FINGERPRINT TAMPERING
# ============================================================

@pytest.mark.parametrize(
    "case",
    ["manifest", "gold", "weak"]
)
def test_fingerprint_mismatch(case):

    manifest, gold, weak, split = make_documents()

    documents = {
        "manifest": manifest,
        "gold": gold,
        "weak": weak
    }

    documents[case]["changed"] = True

    with pytest.raises(ValueError):

        restore_test_rows(
            manifest,
            gold,
            split,
            weak
        )


# ============================================================
# 13. TRAIN/TEST LEAKAGE
# ============================================================

def test_train_test_overlap():

    manifest, gold, weak, split = make_documents()

    split["test_sample_ids"].append(
        split["train_sample_ids"][0]
    )

    with pytest.raises(ValueError):

        restore_test_rows(
            manifest,
            gold,
            split,
            weak
        )


# ============================================================
# 14. WEAK LABEL LEAKAGE
# ============================================================

def test_weak_test_overlap():

    manifest, gold, weak, split = make_documents()

    test_group = split["test_groups"][0]

    weak["rows"][0]["split_group"] = test_group

    split["weak_digest"] = dataset_digest(weak)

    with pytest.raises(ValueError):

        restore_test_rows(
            manifest,
            gold,
            split,
            weak
        )


# ============================================================
# 15. END-TO-END SAVE AND EVALUATE
# ============================================================

def test_end_to_end(tmp_path):

    manifest, gold, weak, _ = make_documents()

    manifest_path = tmp_path / "manifest.json"

    gold_path = tmp_path / "owner_gold.json"

    weak_path = tmp_path / "owner_weak.json"

    model_dir = tmp_path / "synthetic_test_models"

    write_json(manifest_path, manifest)

    write_json(gold_path, gold)

    write_json(weak_path, weak)

    # Temporary synthetic fixtures only.
    # Never deploy these test artifacts.

    train_real(

        manifest_path,

        gold_path,

        model_dir,

        weak_path
    )

    report = evaluate_real(

        manifest_path,

        gold_path,

        model_dir,

        weak_path
    )

    assert report["models_evaluated"] == 4

    assert report["test_samples"] == 12

    assert report["weak_test_samples"] == 0

    assert report["train_test_group_overlap"] == 0

    assert report["models_retrained"] == 0


# ============================================================
# 16. SYNTHETIC DEMO
# ============================================================

def test_evaluation_demo():

    report = run_evaluation_demo()

    assert report["mode"] == "synthetic_evaluation_demo"

    assert report["models_evaluated"] == 4

    assert report["test_samples"] == 12

    assert len(report["comparison_table"]) == 4

    assert len(report["pairwise_comparisons"]) == 5

    assert report["model_files_written"] == 0

    for model in report["models"].values():

        assert model["overall"][
            "total_samples"
        ] == 12
