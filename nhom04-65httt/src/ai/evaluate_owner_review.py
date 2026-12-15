"""Commit 29 - Audit baseline agreement on reviewed samples."""

import argparse
import json

from collections import Counter

from owner_dataset import (
    GROUPS,
    ABSTAIN,
    read_json,
    import_annotations
)

from owner_baseline import (
    predict_owner,
    MODEL_NAME,
    MODEL_VERSION
)

from evaluate_owner_baseline import (
    classification_metrics,
    percentage
)


# ============================================================
# 1. DANH GIA MUC DO DONG THUAN
# ============================================================

def evaluate_review(manifest, tasks):

    gold, import_report = import_annotations(
        manifest,
        tasks
    )

    statuses = import_report["status_counts"]

    # Chi danh gia khi toan bo mau da duoc review
    # va khong co annotation loi.

    for status in (
        "unreviewed",
        "conflicting",
        "invalid_annotation"
    ):
        if statuses[status] > 0:
            raise ValueError(
                f"Unresolved annotations: {status}"
            )

    accepted = {
        row["sample_id"]: row["label"]
        for row in gold["rows"]
    }

    abstained = {
        row["sample_id"]
        for row in gold["review_queue"]
        if row["status"] == "abstained"
    }

    labels = (*GROUPS, ABSTAIN)

    confusion = {
        actual: {
            predicted: 0
            for predicted in labels
        }
        for actual in labels
    }

    reference_counts = Counter()
    prediction_counts = Counter()
    prediction_statuses = Counter()

    source_stats = {}

    gold_labels = []
    gold_predictions = []

    accepted_agreement = 0
    accepted_wrong_class = 0
    accepted_model_abstained = 0

    abstention_agreement = 0
    abstention_model_classified = 0

    for row in manifest["rows"]:

        sid = row["sample_id"]

        if sid in accepted:
            reference = accepted[sid]

        elif sid in abstained:
            reference = ABSTAIN

        else:
            raise ValueError(
                "Missing reviewed reference"
            )

        result = predict_owner(
            texts=row["texts"],
            source=row["source"],
            features=row["features"]
        )

        predicted = (
            result["predicted_group"]
            or ABSTAIN
        )

        if predicted not in labels:
            raise ValueError(
                "Unexpected baseline prediction"
            )

        reference_counts[reference] += 1
        prediction_counts[predicted] += 1

        prediction_statuses[
            result["status"]
        ] += 1

        confusion[reference][predicted] += 1

        source = row["source"]

        if source not in source_stats:
            source_stats[source] = Counter()

        stats = source_stats[source]

        stats["total_samples"] += 1

        if predicted != ABSTAIN:
            stats["classified"] += 1
        else:
            stats["abstained"] += 1

        if reference == predicted:
            stats["agreement"] += 1

        # Danh gia 4 lop tren tap nhan da chap nhan.

        if reference != ABSTAIN:

            gold_labels.append(reference)

            gold_predictions.append(
                None
                if predicted == ABSTAIN
                else predicted
            )

            stats["accepted_reference"] += 1

            if reference == predicted:
                accepted_agreement += 1

            elif predicted == ABSTAIN:
                accepted_model_abstained += 1

            else:
                accepted_wrong_class += 1

        # Abstention khong phai lop thu nam
        # cua Logistic Regression.

        else:

            stats["abstained_reference"] += 1

            if predicted == ABSTAIN:
                abstention_agreement += 1

            else:
                abstention_model_classified += 1

    total = len(manifest["rows"])

    classified = sum(
        prediction_counts[group]
        for group in GROUPS
    )

    agreement = (
        accepted_agreement
        + abstention_agreement
    )

    return {

        "mode": "ai_assisted_reference_audit",

        "model_name": MODEL_NAME,

        "model_version": MODEL_VERSION,

        "label_provenance":
            "AI-assisted, human-submitted",

        "independent_test_set": False,

        "total_reviewed_samples": total,

        "accepted_reference_samples": len(
            gold_labels
        ),

        "abstained_reference_samples": len(
            abstained
        ),

        "reference_counts": {
            label: reference_counts[label]
            for label in labels
        },

        "prediction_counts": {
            label: prediction_counts[label]
            for label in labels
        },

        "prediction_status_counts": dict(
            prediction_statuses
        ),

        "overall_reference_agreement": agreement,

        "overall_reference_agreement_percent":
            percentage(agreement, total),

        "classification_coverage_percent":
            percentage(classified, total),

        "accepted_reference_analysis": {

            "agreement": accepted_agreement,

            "different_class":
                accepted_wrong_class,

            "baseline_abstained":
                accepted_model_abstained,

            "agreement_percent": percentage(
                accepted_agreement,
                len(gold_labels)
            ),

            "diagnostic_metrics": (
                classification_metrics(
                    gold_labels,
                    gold_predictions
                )
                if gold_labels
                else None
            )
        },

        "abstained_reference_analysis": {

            "both_abstained":
                abstention_agreement,

            "baseline_classified":
                abstention_model_classified,

            "abstention_agreement_percent":
                percentage(
                    abstention_agreement,
                    len(abstained)
                )
        },

        "review_confusion_matrix": confusion,

        "by_source": {

            source: {

                **dict(stats),

                "agreement_percent": percentage(
                    stats["agreement"],
                    stats["total_samples"]
                ),

                "coverage_percent": percentage(
                    stats["classified"],
                    stats["total_samples"]
                )
            }

            for source, stats in
            sorted(source_stats.items())
        },

        "models_trained": 0,

        "database_writes": 0,

        "external_requests": 0,

        "warning": (
            "Diagnostic agreement only. "
            "AI-assisted references are not "
            "independent ground truth. "
            "Abstention agreement does not prove "
            "a prediction is correct. "
            "Targeted sampling introduces "
            "selection bias."
        )
    }


# ============================================================
# 2. CLI
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description="Audit Owner Score baseline agreement"
    )

    parser.add_argument(
        "--manifest",
        required=True
    )

    parser.add_argument(
        "--annotations",
        required=True
    )

    args = parser.parse_args()

    print("=" * 60)
    print("COMMIT 29 - BASELINE REFERENCE AUDIT")
    print("=" * 60)

    report = evaluate_review(
        read_json(args.manifest),
        read_json(args.annotations)
    )

    print(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=4
        )
    )


if __name__ == "__main__":
    main()