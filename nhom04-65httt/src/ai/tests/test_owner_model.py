
import copy

import joblib
import pytest

from owner_dataset import GROUPS

from owner_features import (
    FEATURE_VERSION,
    WEAK_TRAIN_FEATURE_NAMES
)

from owner_model import (
    fit_model,
    make_sample_weights,
    predict_owner_model,
    vector_from_values
)

from train_owner_model import (
    make_demo_data,
    split_manual_rows,
    validate_gold_document,
    validate_weak_document,
    check_readiness,
    dataset_digest,
    run_demo
)


# ============================================================
# 1. TEST DATA
# ============================================================

def demo_train():

    rows, weak = make_demo_data()

    train, test = split_manual_rows(
        rows
    )

    return train, test, weak


def documents():

    rows, weak = make_demo_data()

    manifest_rows = []

    for row in rows:

        clean = copy.deepcopy(row)

        clean.pop("label")
        clean.pop("label_source")

        manifest_rows.append(clean)

    manifest = {

        "schema_version": 1,

        "batch_id": "demo-test",

        "rows": manifest_rows
    }

    gold = {

        "schema_version": 1,

        "batch_id": "demo-test",

        "rows": [

            {

                **row,

                "label_source": "manual"
            }

            for row in rows
        ]
    }

    weak_doc = {

        "schema_version": 1,

        "feature_version": FEATURE_VERSION,

        "dataset_type": "weak_candidates",

        "feature_names": list(
            WEAK_TRAIN_FEATURE_NAMES
        ),

        "rows": weak
    }

    return manifest, gold, weak_doc


# ============================================================
# 2. STRATIFIED GROUP SPLIT
# ============================================================

def test_group_split():

    rows, _ = make_demo_data()

    train, test = split_manual_rows(
        rows
    )

    assert len(train) == 36

    assert len(test) == 12

    assert {
        row["label"] for row in train
    } == set(GROUPS)

    assert {
        row["label"] for row in test
    } == set(GROUPS)

    assert not (

        {
            row["split_group"]
            for row in train
        }

        &

        {
            row["split_group"]
            for row in test
        }
    )

    assert split_manual_rows(
        list(reversed(rows))
    ) == (train, test)


# ============================================================
# 3. INSUFFICIENT MANUAL LABELS
# ============================================================

@pytest.mark.parametrize(
    "case",
    ["one_class", "rare_class"]
)
def test_insufficient_labels(case):

    rows, _ = make_demo_data()

    if case == "one_class":

        rows = [
            row
            for row in rows
            if row["label"] == "moi_gioi"
        ]

    else:

        rare = [

            row

            for row in rows

            if row["label"] == "van_hanh_mini"
        ]

        rows = [

            row

            for row in rows

            if row["label"] != "van_hanh_mini"

        ] + rare[:2]

    with pytest.raises(ValueError):

        split_manual_rows(rows)


# ============================================================
# 4. DUPLICATE GROUP
# ============================================================

def test_duplicate_group():

    rows, _ = make_demo_data()

    rows[1]["split_group"] = (
        rows[0]["split_group"]
    )

    with pytest.raises(ValueError):

        split_manual_rows(rows)


# ============================================================
# 5. WEAK LABEL WEIGHT
# ============================================================

def test_sample_weights():

    labels = [

        group

        for group in GROUPS

        for _ in range(5)
    ]

    weak_labels = [
        "moi_gioi"
    ] * 277

    weights, report = (
        make_sample_weights(
            labels,
            weak_labels
        )
    )

    assert len(weights) == 297

    assert (
        report["weak_base_weight"]
        <= 0.25
    )

    assert (
        report["weak_base_total_weight"]
        <= 2.5 + 1e-9
    )

    for value in report[
        "effective_class_weight"
    ].values():

        assert value == pytest.approx(5.0)


# ============================================================
# 6. TRAIN THREE CONFIGURATIONS
# ============================================================

@pytest.mark.parametrize(

    "configuration, expected_features",

    [

        ("LR1", 24),

        ("LR1B", 22),

        ("LR2", 22)
    ]
)
def test_train_configurations(
    configuration,
    expected_features
):

    train, test, weak = demo_train()

    artifact = fit_model(

        train,

        weak_rows=(
            weak
            if configuration == "LR2"
            else None
        ),

        configuration=configuration
    )

    assert len(
        artifact["feature_names"]
    ) == expected_features

    assert set(
        artifact["classes"]
    ) == set(GROUPS)

    result = predict_owner_model(

        artifact,

        test[0]["features"],

        test[0]["texts"]
    )

    assert result[
        "predicted_group"
    ] in GROUPS

    assert (
        0 <= result["owner_score"] <= 100
    )

    assert sum(

        result["probabilities"].values()

    ) == pytest.approx(1.0)

    assert result["owner_score"] == round(

        100 * result[
            "probabilities"
        ]["chinh_chu"],

        2
    )

    assert result["reasons"]


# ============================================================
# 7. ZERO VARIANCE FEATURE
# ============================================================

def test_constant_feature_removed():

    train, _, _ = demo_train()

    artifact = fit_model(train)

    assert "source_active_ads_log" in (

        artifact["dropped_features"]
    )

    assert len(
        artifact["retained_features"]
    ) < 24


# ============================================================
# 8. WEAK GROUP LEAKAGE
# ============================================================

def test_weak_overlap_rejected():

    train, _, weak = demo_train()

    weak[0]["split_group"] = (
        train[0]["split_group"]
    )

    with pytest.raises(ValueError):

        fit_model(

            train,

            weak_rows=weak,

            configuration="LR2"
        )


# ============================================================
# 9. INVALID VECTOR
# ============================================================

def test_invalid_feature_vector():

    with pytest.raises(ValueError):

        vector_from_values(

            {"feature": float("nan")},

            ["feature"]
        )


# ============================================================
# 10. VALID MANUAL DOCUMENT
# ============================================================

def test_valid_gold_document():

    manifest, gold, _ = documents()

    rows = validate_gold_document(

        gold,

        manifest
    )

    assert len(rows) == 48


# ============================================================
# 11. TAMPERED MANUAL DATA
# ============================================================

def test_tampered_gold_rejected():

    manifest, gold, _ = documents()

    gold["rows"][0]["texts"] = [
        "Changed title"
    ]

    with pytest.raises(ValueError):

        validate_gold_document(
            gold,
            manifest
        )


# ============================================================
# 12. INVALID WEAK SCHEMA
# ============================================================

def test_weak_schema_rejected():

    manifest, _, weak = documents()

    weak["feature_names"].append(
        "company_ad"
    )

    with pytest.raises(ValueError):

        validate_weak_document(

            weak,

            manifest
        )


# ============================================================
# 13. RESERVED MANUAL GROUP
# ============================================================

def test_reserved_group_rejected():

    manifest, _, weak = documents()

    weak["rows"][0]["split_group"] = (

        manifest["rows"][0]["split_group"]
    )

    with pytest.raises(ValueError):

        validate_weak_document(

            weak,

            manifest
        )


# ============================================================
# 14. SAVE AND LOAD MODEL
# ============================================================

def test_joblib_roundtrip(tmp_path):

    train, test, _ = demo_train()

    artifact = fit_model(train)

    path = tmp_path / "test.joblib"

    joblib.dump(artifact, path)

    # Load only a model created by this test.

    restored = joblib.load(path)

    before = predict_owner_model(

        artifact,

        test[0]["features"],

        test[0]["texts"]
    )

    after = predict_owner_model(

        restored,

        test[0]["features"],

        test[0]["texts"]
    )

    assert before == after


# ============================================================
# 15. CHECK WHEN GOLD IS MISSING
# ============================================================

def test_missing_gold(tmp_path):

    from owner_dataset import write_json

    manifest, _, weak = documents()

    manifest_path = (
        tmp_path / "manifest.json"
    )

    weak_path = (
        tmp_path / "weak.json"
    )

    gold_path = (
        tmp_path / "missing_gold.json"
    )

    write_json(
        manifest_path,
        manifest
    )

    write_json(
        weak_path,
        weak
    )

    report = check_readiness(

        manifest_path,

        gold_path,

        weak_path
    )

    assert report["manual_labels"] == 0

    assert report["weak_candidates"] == 8

    assert not report[
        "ready_for_pilot_training"
    ]


# ============================================================
# 16. SYNTHETIC TRAINING
# ============================================================

def test_demo_training():

    report = run_demo()

    assert report["models_trained"] == 3

    assert report["model_files_written"] == 0

    assert report["mode"] == (
        "synthetic_training_demo"
    )


# ============================================================
# 17. DATASET FINGERPRINT
# ============================================================

def test_dataset_digest():

    first = {"a": 1, "b": 2}

    second = {"b": 2, "a": 1}

    assert dataset_digest(first) == (
        dataset_digest(second)
    )

    assert dataset_digest(first) != (
        dataset_digest({"a": 3, "b": 2})
    )


def test_description_cannot_be_replaced_in_gold():
    manifest, gold, _ = documents()
    manifest["rows"][0]["description"] = "Original"
    gold["rows"][0]["description"] = "Changed"
    with pytest.raises(ValueError, match="differs"):
        validate_gold_document(gold, manifest)


def test_select_configuration_on_training_groups_only():
    from select_owner_model import select_configuration

    train, _, weak = demo_train()
    result = select_configuration(train, weak)
    assert result["manual_rows"] == len(train)
    assert set(result["macro_f1_percent"]) == {"LR1", "LR1B", "LR2"}
    with pytest.raises(ValueError, match="Overlapping"):
        select_configuration(train, [train[0]])
