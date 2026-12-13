
"""Evaluate the keyword-based Owner Score baseline."""

import argparse
import json
import time

from collections import Counter

from owner_dataset import (
    GROUPS,
    read_posters,
    eligible_rows,
    read_json
)

from owner_baseline import (
    predict_owner,
    MODEL_NAME,
    MODEL_VERSION
)


UNCLASSIFIED = "unclassified"


# ============================================================
# 1. HAM TINH TY LE
# ============================================================

def percentage(value, total):

    if not total:
        return None

    return round(
        100 * value / total,
        2
    )


# ============================================================
# 2. DANH GIA DU DOAN THEO TUNG NHOM
# ============================================================

def classification_metrics(
    gold_labels,
    predictions
):

    if len(gold_labels) != len(predictions):

        raise ValueError(
            "Gold and prediction size mismatch"
        )

    if not gold_labels:

        raise ValueError(
            "No labeled samples"
        )

    columns = (
        *GROUPS,
        UNCLASSIFIED
    )

    confusion = {

        group: {

            predicted: 0

            for predicted in columns
        }

        for group in GROUPS
    }

    for gold, predicted in zip(

        gold_labels,

        predictions
    ):

        if gold not in GROUPS:

            raise ValueError(
                "Invalid gold label"
            )

        if predicted is None:

            predicted = UNCLASSIFIED

        if predicted not in columns:

            raise ValueError(
                "Invalid prediction"
            )

        confusion[gold][predicted] += 1

    metrics = {}

    f1_values = []

    for group in GROUPS:

        tp = confusion[group][group]

        fp = sum(

            confusion[other][group]

            for other in GROUPS

            if other != group
        )

        fn = sum(

            confusion[group][other]

            for other in columns

            if other != group
        )

        support = tp + fn

        denominator = (
            2 * tp + fp + fn
        )

        f1 = (

            2 * tp / denominator

            if denominator

            else None
        )

        if f1 is not None:

            f1_values.append(f1)

        metrics[group] = {

            "support": support,

            "tp": tp,

            "fp": fp,

            "fn": fn,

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

                denominator
            )
        }

    total = len(gold_labels)

    correct = sum(

        confusion[group][group]

        for group in GROUPS
    )

    unclassified = sum(

        confusion[group][UNCLASSIFIED]

        for group in GROUPS
    )

    classified = (
        total - unclassified
    )

    all_classes_present = all(

        metrics[group]["support"] > 0

        for group in GROUPS
    )

    # Chi bao cao macro F1 chinh thuc
    # khi co nhan tham chieu cua ca 4 nhom
    macro_f1 = (

        round(

            100 * sum(f1_values)
            / len(GROUPS),

            2
        )

        if all_classes_present

        else None
    )

    return {

        "total_samples": total,

        "classified_samples": classified,

        "unclassified_samples": unclassified,

        "correct_predictions": correct,

        "classification_coverage_percent":
            percentage(
                classified,
                total
            ),

        "overall_accuracy_percent":
            percentage(
                correct,
                total
            ),

        "classified_only_accuracy_percent":
            percentage(
                correct,
                classified
            ),

        "macro_f1_percent": macro_f1,

        "all_four_classes_present":
            all_classes_present,

        "metrics_by_group": metrics,

        "confusion_matrix": confusion,

        "note": (
            "Unclassified predictions count as "
            "false negatives for their gold class. "
            "Classified-only accuracy excludes "
            "unclassified samples."
        )
    }


# ============================================================
# 3. THUC NGHIEM TREN DU LIEU DW
# ============================================================

def evaluate_dw():

    print(
        "Dang doc du lieu PostgreSQL...",
        flush=True
    )

    rows = read_posters()

    eligible = eligible_rows(
        rows
    )

    total = len(eligible)

    group_counts = Counter()

    statuses = Counter()

    source_counts = {}

    signal_counts = Counter()

    weak_owner_count = 0

    negated_matches = 0

    scores = []

    start = time.perf_counter()

    print(
        f"So ban ghi du dieu kien: {total}",
        flush=True
    )

    for index, row in enumerate(
        eligible,
        1
    ):

        result = predict_owner(

            texts=row["texts"],

            source=row["source"],

            features=row["features"]
        )

        group = (

            result["predicted_group"]

            or UNCLASSIFIED
        )

        status = result["status"]

        source = row["source"]

        group_counts[group] += 1

        statuses[status] += 1

        if source not in source_counts:

            source_counts[source] = Counter()

        source_counts[source][group] += 1

        for label in GROUPS:

            if result["signal_counts"][label] > 0:

                signal_counts[label] += 1

        if result["weak_owner_signal"]:

            weak_owner_count += 1

        negated_matches += (
            result["negated_matches"]
        )

        if result["owner_score"] is not None:

            scores.append(
                result["owner_score"]
            )

        if index % 500 == 0 or index == total:

            print(

                f"Dang xu ly: {index}/{total}",

                flush=True
            )

    classified = statuses[
        "classified"
    ]

    unclassified = (
        total - classified
    )

    groups = (
        *GROUPS,
        UNCLASSIFIED
    )

    return {

        "mode": "dw_keyword_baseline",

        "model_name": MODEL_NAME,

        "model_version": MODEL_VERSION,

        "dw_poster_rows": len(rows),

        "eligible_poster_rows": total,

        "skipped_poster_rows":
            len(rows) - total,

        "unique_eligible_split_groups": len({

            row["split_group"]

            for row in eligible
        }),

        "classified_posters": classified,

        "unclassified_posters": unclassified,

        "classification_coverage_percent":
            percentage(
                classified,
                total
            ),

        "coverage_of_all_dw_rows_percent":
            percentage(
                classified,
                len(rows)
            ),

        "predicted_groups": {

            group: group_counts[group]

            for group in groups
        },

        "predicted_group_percent": {

            group: percentage(

                group_counts[group],

                total
            )

            for group in groups
        },

        "predictions_by_source": {

            source: {

                group: counts[group]

                for group in groups
            }

            for source, counts
            in source_counts.items()
        },

        "status_counts": {

            status: statuses[status]

            for status in (

                "classified",

                "no_evidence",

                "conflicting_signals",

                "empty_text"
            )
        },

        "posters_with_signals": {

            group: signal_counts[group]

            for group in GROUPS
        },

        "weak_owner_signal_posters":
            weak_owner_count,

        "negated_keyword_matches":
            negated_matches,

        "owner_score_summary": {

            "count": len(scores),

            "min": min(scores)
                if scores else None,

            "max": max(scores)
                if scores else None,

            "mean": round(

                sum(scores) / len(scores),

                2

            ) if scores else None
        },

        "elapsed_seconds": round(

            time.perf_counter() - start,

            2
        ),

        "manual_labels_used": 0,

        "database_writes": 0,

        "external_requests": 0,

        "note": (
            "Prediction distribution only. "
            "No accuracy or F1 can be inferred "
            "without independent manual labels. "
            "Owner scores are heuristic values."
        )
    }


# ============================================================
# 4. DANH GIA TREN TAP NHAN THU CONG
# ============================================================

def evaluate_gold_rows(rows):

    if not isinstance(rows, list) or not rows:

        raise ValueError(
            "No manual labels available"
        )

    gold_labels = []

    predictions = []

    seen_groups = set()

    seen_posters = set()

    for row in rows:

        if row.get("label_source") != "manual":

            raise ValueError(
                "Only manual labels are allowed"
            )

        label = row.get("label")

        if label not in GROUPS:

            raise ValueError(
                "Invalid manual label"
            )

        group = row.get("split_group")

        poster_key = row.get("poster_key")

        if not isinstance(group, str) or not group:

            raise ValueError(
                "Missing split group"
            )

        if type(poster_key) is not int:

            raise ValueError(
                "Invalid poster key"
            )

        if (

            group in seen_groups

            or poster_key in seen_posters
        ):

            raise ValueError(
                "Duplicate poster or split group"
            )

        seen_groups.add(group)

        seen_posters.add(poster_key)

        result = predict_owner(

            texts=row.get("texts"),

            source=row.get("source"),

            features=row.get("features")
        )

        gold_labels.append(label)

        predictions.append(

            result["predicted_group"]
        )

    return classification_metrics(

        gold_labels,

        predictions
    )


def evaluate_gold_file(input_path):

    document = read_json(
        input_path
    )

    if document.get("schema_version") != 1:

        raise ValueError(
            "Unsupported schema version"
        )

    report = evaluate_gold_rows(

        document["rows"]
    )

    return {

        "mode": "manual_gold_evaluation",

        "model_name": MODEL_NAME,

        "model_version": MODEL_VERSION,

        **report
    }


# ============================================================
# 5. DANH GIA BANG DU LIEU GIA LAP
# ============================================================

def evaluate_demo():

    examples = [

        (
            "Chính chủ cho thuê nhà",
            "chinh_chu"
        ),

        (
            "Phòng nhà mình cho thuê",
            "chinh_chu"
        ),

        (
            "Nhận ký gửi bất động sản",
            "moi_gioi"
        ),

        (
            "Chuyên môi giới nhà đất",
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

    gold_labels = []

    predictions = []

    for text, label in examples:

        result = predict_owner(
            [text]
        )

        gold_labels.append(label)

        predictions.append(

            result["predicted_group"]
        )

    return {

        "mode": "synthetic_demo",

        "model_name": MODEL_NAME,

        "model_version": MODEL_VERSION,

        **classification_metrics(

            gold_labels,

            predictions
        ),

        "warning": (
            "Synthetic examples only. "
            "These examples are designed around "
            "the keyword rules and cannot establish "
            "real-world performance."
        )
    }


# ============================================================
# 6. CHUONG TRINH CHINH
# ============================================================

def main():

    parser = argparse.ArgumentParser(

        description="Evaluate Owner Score baseline"
    )

    sub = parser.add_subparsers(

        dest="command",

        required=True
    )

    sub.add_parser("demo")

    sub.add_parser("dw")

    gold = sub.add_parser("gold")

    gold.add_argument(

        "--input",

        required=True
    )

    args = parser.parse_args()

    print("=" * 60)

    print(
        "COMMIT 17 - OWNER SCORE BASELINE"
    )

    print("=" * 60)

    if args.command == "demo":

        report = evaluate_demo()

    elif args.command == "dw":

        report = evaluate_dw()

    else:

        report = evaluate_gold_file(
            args.input
        )

    print("=" * 60)

    print("KET QUA DANH GIA")

    print("=" * 60)

    print(

        json.dumps(

            report,

            ensure_ascii=False,

            indent=4
        )
    )


if __name__ == "__main__":

    main()
