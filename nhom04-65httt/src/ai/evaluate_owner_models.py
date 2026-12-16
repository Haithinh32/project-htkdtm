
"""Commit 20 - Evaluate and compare Owner Score models."""

import argparse
import json
import math
import time

from pathlib import Path

import joblib
import sklearn

from owner_dataset import GROUPS, read_json, write_json
from owner_baseline import predict_owner

from owner_features import FEATURE_VERSION

from owner_model import (
    MODEL_NAME,
    CONFIGURATIONS,
    predict_owner_model,
    model_metadata
)

from train_owner_model import (
    dataset_digest,
    validate_manifest,
    validate_gold_document,
    validate_weak_document,
    class_counts,
    make_demo_data,
    split_manual_rows,
    fit_configurations
)

from evaluate_owner_baseline import classification_metrics


# ============================================================
# 1. EVALUATION CONFIGURATION
# ============================================================

MODEL_ORDER = (
    "Baseline",
    "LR1",
    "LR1B",
    "LR2"
)

CONFIDENCE_THRESHOLDS = (
    0.5,
    0.7,
    0.9
)


# ============================================================
# 2. VALIDATE FROZEN TRAIN/TEST SPLIT
# ============================================================

def restore_test_rows(
    manifest,
    gold,
    split,
    weak_document=None
):

    if (
        split.get("schema_version") != 1
        or split.get("dataset_type")
        != "manual_group_split"
    ):
        raise ValueError("Invalid split schema")

    if split.get("batch_id") != manifest["batch_id"]:
        raise ValueError("Batch mismatch")

    if split.get("manifest_digest") != dataset_digest(manifest):
        raise ValueError("Manifest fingerprint mismatch")

    if split.get("gold_digest") != dataset_digest(gold):
        raise ValueError("Gold fingerprint mismatch")

    expected_weak_digest = (
        dataset_digest(weak_document)
        if weak_document is not None
        else None
    )

    if split.get("weak_digest") != expected_weak_digest:
        raise ValueError("Weak dataset fingerprint mismatch")

    rows = validate_gold_document(
        gold,
        manifest
    )

    weak_rows = (
        validate_weak_document(
            weak_document,
            manifest
        )
        if weak_document is not None
        else []
    )

    by_id = {
        row["sample_id"]: row
        for row in rows
    }

    train_ids = split["train_sample_ids"]
    test_ids = split["test_sample_ids"]

    if not train_ids or not test_ids:
        raise ValueError("Empty train or test split")

    train_set = set(train_ids)
    test_set = set(test_ids)

    if (
        len(train_set) != len(train_ids)
        or len(test_set) != len(test_ids)
    ):
        raise ValueError("Duplicate sample IDs")

    if train_set & test_set:
        raise ValueError("Train/test sample overlap")

    if train_set | test_set != set(by_id):
        raise ValueError("Split does not match gold dataset")

    train_rows = [
        by_id[sid]
        for sid in train_ids
    ]

    test_rows = [
        by_id[sid]
        for sid in test_ids
    ]

    train_groups = {
        row["split_group"]
        for row in train_rows
    }

    test_groups = {
        row["split_group"]
        for row in test_rows
    }

    weak_groups = {
        row["split_group"]
        for row in weak_rows
    }

    if (
        train_groups & test_groups
        or train_groups & weak_groups
        or test_groups & weak_groups
    ):
        raise ValueError("Group leakage detected")

    if (
        sorted(train_groups) != split["train_groups"]
        or sorted(test_groups) != split["test_groups"]
        or sorted(weak_groups) != split["weak_train_groups"]
    ):
        raise ValueError("Saved groups do not match")

    for partition in (train_rows, test_rows):

        labels = {
            row["label"]
            for row in partition
        }

        if labels != set(GROUPS):
            raise ValueError("Split must contain all four classes")

    return train_rows, test_rows, weak_rows


# ============================================================
# 3. LOAD TRUSTED LOCAL MODEL ARTIFACTS
# ============================================================

def load_artifacts(
    model_dir,
    split,
    expected_configurations
):

    model_dir = Path(model_dir)

    report = read_json(
        model_dir / "training_report.json"
    )

    if report.get("mode") != "real_training":
        raise ValueError("Not a real training report")

    if report.get("feature_version") != FEATURE_VERSION:
        raise ValueError("Feature version mismatch")

    metadata = report["models"]

    if set(metadata) != set(expected_configurations):
        raise ValueError("Unexpected model configurations")

    if report["models_trained"] != len(metadata):
        raise ValueError("Invalid model count")

    split_digest = dataset_digest(split)

    artifacts = {}

    for name in expected_configurations:

        saved_metadata = metadata[name]

        expected_filename = f"{name}.joblib"

        if saved_metadata.get("artifact") != expected_filename:
            raise ValueError("Unexpected artifact filename")

        if (
            saved_metadata.get("sklearn_version")
            != sklearn.__version__
        ):
            raise ValueError(
                "Scikit-learn version mismatch"
            )

        # Only load local trusted files created
        # by train_owner_model.py in commit 19.

        artifact = joblib.load(
            model_dir / expected_filename
        )

        if (
            artifact.get("schema_version") != 1
            or artifact.get("model_name") != MODEL_NAME
            or artifact.get("training_mode")
            != "manual_real_data"
            or artifact.get("configuration") != name
            or artifact.get("split_digest") != split_digest
            or artifact.get("feature_version") != FEATURE_VERSION
            or artifact.get("sklearn_version") != sklearn.__version__
        ):
            raise ValueError(
                f"Incompatible artifact: {name}"
            )

        if tuple(artifact["feature_names"]) != CONFIGURATIONS[name]:
            raise ValueError("Model feature schema mismatch")

        if set(artifact["classes"]) != set(GROUPS):
            raise ValueError("Model classes mismatch")

        expected_metadata = {
            key: value
            for key, value in saved_metadata.items()
            if key != "artifact"
        }

        if dataset_digest(model_metadata(artifact)) != dataset_digest(
            expected_metadata
        ):
            raise ValueError("Model metadata mismatch")

        artifacts[name] = artifact

    return artifacts


# ============================================================
# 4. COMPLETE EVALUATION METRICS
# ============================================================

def complete_metrics(
    gold_labels,
    predicted_labels
):

    result = classification_metrics(
        gold_labels,
        predicted_labels
    )

    per_group = result["metrics_by_group"]

    if result["all_four_classes_present"]:

        precision_values = []
        recall_values = []

        for group in GROUPS:

            data = per_group[group]

            tp = data["tp"]
            fp = data["fp"]
            fn = data["fn"]

            # Zero precision when no prediction
            # is assigned to a class.

            precision_values.append(
                tp / (tp + fp)
                if tp + fp
                else 0.0
            )

            recall_values.append(
                tp / (tp + fn)
                if tp + fn
                else 0.0
            )

        result["macro_precision_percent"] = round(
            100 * sum(precision_values) / len(GROUPS),
            2
        )

        result["macro_recall_percent"] = round(
            100 * sum(recall_values) / len(GROUPS),
            2
        )

    else:

        # Do not report official four-class macro
        # metrics on subsets missing a class.

        result["macro_precision_percent"] = None
        result["macro_recall_percent"] = None

    return result


# ============================================================
# 5. EVALUATE BY DATA SOURCE
# ============================================================

def evaluate_by_source(
    rows,
    predicted_labels
):

    if len(rows) != len(predicted_labels):
        raise ValueError("Prediction size mismatch")

    sources = sorted({
        row["source"]
        for row in rows
    })

    results = {}

    for source in sources:

        indices = [
            i
            for i, row in enumerate(rows)
            if row["source"] == source
        ]

        gold = [
            rows[i]["label"]
            for i in indices
        ]

        predicted = [
            predicted_labels[i]
            for i in indices
        ]

        results[source] = complete_metrics(
            gold,
            predicted
        )

    return results


# ============================================================
# 6. VALIDATE PROBABILITY OUTPUT
# ============================================================

def prediction_confidence(result):

    probabilities = result["probabilities"]

    if set(probabilities) != set(GROUPS):
        raise ValueError("Invalid probability classes")

    for value in probabilities.values():

        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or not 0 <= value <= 1
        ):
            raise ValueError("Invalid probability value")

    if not math.isclose(
        sum(probabilities.values()),
        1.0,
        abs_tol=1e-8
    ):
        raise ValueError("Probabilities must sum to one")

    predicted = result["predicted_group"]

    if predicted not in GROUPS:
        raise ValueError("Invalid predicted group")

    confidence = probabilities[predicted]

    if confidence < max(probabilities.values()) - 1e-8:
        raise ValueError("Prediction does not match maximum probability")

    return confidence


# ============================================================
# 7. CONFIDENCE THRESHOLD ANALYSIS
# ============================================================

def evaluate_thresholds(
    gold_labels,
    results,
    thresholds=CONFIDENCE_THRESHOLDS
):

    if len(gold_labels) != len(results):
        raise ValueError("Prediction size mismatch")

    confidences = [
        prediction_confidence(result)
        for result in results
    ]

    report = {}

    for threshold in thresholds:

        if not 0 <= threshold <= 1:
            raise ValueError("Invalid confidence threshold")

        predictions = [
            result["predicted_group"]
            if confidence >= threshold
            else None
            for result, confidence in zip(
                results,
                confidences
            )
        ]

        metrics = complete_metrics(
            gold_labels,
            predictions
        )

        report[str(threshold)] = {

            "classified_samples":
                metrics["classified_samples"],

            "unclassified_samples":
                metrics["unclassified_samples"],

            "coverage_percent":
                metrics["classification_coverage_percent"],

            "overall_accuracy_percent":
                metrics["overall_accuracy_percent"],

            "classified_only_accuracy_percent":
                metrics["classified_only_accuracy_percent"],

            "macro_f1_percent":
                metrics["macro_f1_percent"]
        }

    return report


# ============================================================
# 8. MODEL COMPARISON
# ============================================================

def comparison_table(models):

    rows = []

    for name in MODEL_ORDER:

        if name not in models:
            continue

        metrics = models[name]["overall"]

        rows.append({

            "model": name,

            "accuracy_percent":
                metrics["overall_accuracy_percent"],

            "macro_precision_percent":
                metrics["macro_precision_percent"],

            "macro_recall_percent":
                metrics["macro_recall_percent"],

            "macro_f1_percent":
                metrics["macro_f1_percent"],

            "coverage_percent":
                metrics["classification_coverage_percent"],

            "classified_only_accuracy_percent":
                metrics["classified_only_accuracy_percent"]
        })

    return rows


def compare_pair(
    models,
    reference,
    candidate
):

    if reference not in models or candidate not in models:
        return None

    a = models[reference]["overall"]
    b = models[candidate]["overall"]

    result = {
        "reference": reference,
        "candidate": candidate
    }

    fields = (
        "overall_accuracy_percent",
        "macro_f1_percent",
        "classification_coverage_percent"
    )

    for field in fields:

        result[f"{field}_delta_pp"] = (
            round(b[field] - a[field], 2)
            if a[field] is not None and b[field] is not None
            else None
        )

    return result


# ============================================================
# 9. EVALUATE ALL MODELS ON THE SAME TEST SET
# ============================================================

def evaluate_models(
    test_rows,
    artifacts
):

    if not test_rows:
        raise ValueError("Empty evaluation dataset")

    gold_labels = [
        row["label"]
        for row in test_rows
    ]

    baseline_results = [

        predict_owner(
            texts=row["texts"],
            description=row.get("description"),
            source=row["source"],
            features=row["features"]
        )

        for row in test_rows
    ]

    baseline_predictions = [
        result["predicted_group"]
        for result in baseline_results
    ]

    models = {

        "Baseline": {

            "model_version":
                baseline_results[0]["model_version"],

            "overall": complete_metrics(
                gold_labels,
                baseline_predictions
            ),

            "by_source": evaluate_by_source(
                test_rows,
                baseline_predictions
            ),

            "confidence_thresholds": None
        }
    }

    for name in MODEL_ORDER[1:]:

        if name not in artifacts:
            continue

        artifact = artifacts[name]

        predictions = [

            predict_owner_model(
                artifact,
                row["features"],
                row["texts"], row.get("description")
            )

            for row in test_rows
        ]

        predicted_labels = [
            result["predicted_group"]
            for result in predictions
        ]

        models[name] = {

            "model_version":
                artifact["model_version"],

            "overall": complete_metrics(
                gold_labels,
                predicted_labels
            ),

            "by_source": evaluate_by_source(
                test_rows,
                predicted_labels
            ),

            "confidence_thresholds":
                evaluate_thresholds(
                    gold_labels,
                    predictions
                )
        }

    comparisons = [

        compare_pair(models, "Baseline", "LR1"),

        compare_pair(models, "Baseline", "LR1B"),

        compare_pair(models, "Baseline", "LR2"),

        compare_pair(models, "LR1B", "LR1"),

        compare_pair(models, "LR1B", "LR2")
    ]

    return {

        "test_samples": len(test_rows),

        "test_class_counts":
            class_counts(gold_labels),

        "test_sources": {

            source: sum(
                row["source"] == source
                for row in test_rows
            )

            for source in sorted({
                row["source"]
                for row in test_rows
            })
        },

        "models_evaluated": len(models),

        "comparison_table":
            comparison_table(models),

        "pairwise_comparisons": [
            item
            for item in comparisons
            if item is not None
        ],

        "models": models,

        "threshold_note": (
            "Fixed thresholds for descriptive analysis. "
            "Do not select deployment thresholds "
            "using the held-out test set."
        ),

        "metric_note": (
            "Unclassified predictions count as incorrect "
            "and as false negatives for their true class. "
            "Four-class macro metrics are null "
            "for subsets missing a class."
        )
    }


# ============================================================
# 10. REAL HELD-OUT EVALUATION
# ============================================================

def evaluate_real(
    manifest_path,
    gold_path,
    model_dir,
    weak_path=None
):

    start = time.perf_counter()

    model_dir = Path(model_dir)

    manifest = read_json(manifest_path)
    gold = read_json(gold_path)

    split = read_json(
        model_dir / "split.json"
    )

    weak_document = (
        read_json(weak_path)
        if weak_path is not None
        else None
    )

    train_rows, test_rows, weak_rows = (
        restore_test_rows(
            manifest,
            gold,
            split,
            weak_document
        )
    )

    configurations = ["LR1", "LR1B"]

    if weak_rows:
        configurations.append("LR2")

    artifacts = load_artifacts(
        model_dir,
        split,
        configurations
    )

    result = evaluate_models(
        test_rows,
        artifacts
    )

    return {

        "mode": "real_held_out_evaluation",

        "feature_version": FEATURE_VERSION,

        "split_digest": dataset_digest(split),

        "manual_train_samples": len(train_rows),

        "weak_train_samples": len(weak_rows),

        "weak_test_samples": 0,

        "train_test_group_overlap": 0,

        "weak_test_group_overlap": 0,

        "models_retrained": 0,

        **result,

        "elapsed_seconds": round(
            time.perf_counter() - start,
            4
        ),

        "warning": (
            "Pilot test results may have high uncertainty. "
            "Do not tune models on this test set."
        )
    }


# ============================================================
# 11. SYNTHETIC EVALUATION DEMO
# ============================================================

def run_evaluation_demo():

    start = time.perf_counter()

    rows, weak_rows = make_demo_data()

    train_rows, test_rows = split_manual_rows(
        rows
    )

    artifacts = fit_configurations(
        train_rows,
        weak_rows
    )

    result = evaluate_models(
        test_rows,
        artifacts
    )

    return {

        "mode": "synthetic_evaluation_demo",

        "synthetic_samples": len(rows),

        "train_samples": len(train_rows),

        "weak_demo_samples": len(weak_rows),

        "models_trained_in_memory": len(artifacts),

        **result,

        "model_files_written": 0,

        "elapsed_seconds": round(
            time.perf_counter() - start,
            4
        ),

        "warning": (
            "Synthetic data only. "
            "Not evidence of real-world model quality."
        )
    }


# ============================================================
# 12. COMMAND LINE
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description="Compare Owner Score models"
    )

    sub = parser.add_subparsers(
        dest="command",
        required=True
    )

    demo = sub.add_parser("demo")

    demo.add_argument(
        "--output",
        default=None
    )

    real = sub.add_parser("evaluate")

    real.add_argument("--manifest", required=True)
    real.add_argument("--gold", required=True)
    real.add_argument("--models", required=True)
    real.add_argument("--weak", default=None)
    real.add_argument("--output", default=None)

    args = parser.parse_args()

    print("=" * 60)

    print(
        "COMMIT 20 - OWNER MODEL EVALUATION"
    )

    print("=" * 60)

    try:

        if args.command == "demo":

            report = run_evaluation_demo()

        else:

            report = evaluate_real(
                manifest_path=args.manifest,
                gold_path=args.gold,
                model_dir=args.models,
                weak_path=args.weak
            )

        if args.output is not None:

            write_json(
                args.output,
                report
            )

    except (ValueError, FileNotFoundError, KeyError) as error:

        raise SystemExit(
            f"EVALUATION BLOCKED: {error}"
        ) from None

    print(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=4,
            allow_nan=False
        )
    )


if __name__ == "__main__":

    main()
