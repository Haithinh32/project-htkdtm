
"""Commit 19 - Train and save Owner Score models."""

import argparse
import hashlib
import json
import math
import random
import time

from pathlib import Path

import joblib

from owner_dataset import (
    GROUPS,
    read_json,
    write_json
)

from owner_features import (
    FEATURE_VERSION,
    WEAK_TRAIN_FEATURE_NAMES,
    build_features
)

from owner_model import (
    class_counts,
    fit_model,
    predict_owner_model,
    model_metadata,
    vector_from_values
)

from evaluate_owner_baseline import (
    classification_metrics
)


# ============================================================
# 1. TRAINING CONFIGURATION
# ============================================================

SEED = 42
TEST_RATIO = 0.2

# Minimum for a pilot training run.
# Not a guarantee of reliable evaluation.

MIN_SAMPLES_PER_CLASS = 5

IMMUTABLE_FIELDS = (

    "sample_id",

    "poster_key",

    "split_group",

    "source",

    "features",

    "texts",
    "description"
)


# ============================================================
# 2. DATASET FINGERPRINT
# ============================================================

def dataset_digest(document):

    content = json.dumps(

        document,

        ensure_ascii=False,

        sort_keys=True,

        separators=(",", ":"),

        allow_nan=False
    )

    return hashlib.sha256(

        content.encode("utf-8")

    ).hexdigest()


# ============================================================
# 3. VALIDATE MANIFEST
# ============================================================

def validate_manifest(manifest):

    if manifest.get("schema_version") != 1:

        raise ValueError(
            "Unsupported manifest schema"
        )

    rows = manifest["rows"]

    if not isinstance(rows, list) or not rows:

        raise ValueError(
            "Empty manifest"
        )

    by_id = {}

    groups = set()

    posters = set()

    for row in rows:

        sid = row["sample_id"]
        group = row["split_group"]
        poster = row["poster_key"]

        if (
            not isinstance(sid, str)
            or not sid
            or not isinstance(group, str)
            or not group
            or type(poster) is not int
        ):
            raise ValueError(
                "Invalid manifest identity"
            )

        if (
            sid in by_id
            or group in groups
            or poster in posters
        ):
            raise ValueError(
                "Duplicate manifest sample"
            )

        by_id[sid] = row

        groups.add(group)

        posters.add(poster)

    return by_id, groups, posters


# ============================================================
# 4. VALIDATE MANUAL GOLD DATA
# ============================================================

def validate_gold_document(
    document,
    manifest
):

    if document.get("schema_version") != 1:

        raise ValueError(
            "Unsupported gold schema"
        )

    if document.get(
        "batch_id"
    ) != manifest.get("batch_id"):

        raise ValueError(
            "Gold and manifest batch mismatch"
        )

    by_id, _, _ = validate_manifest(
        manifest
    )

    rows = document["rows"]

    if not isinstance(rows, list):

        raise ValueError(
            "Invalid gold rows"
        )

    seen = set()

    for row in rows:

        sid = row["sample_id"]

        if sid not in by_id or sid in seen:

            raise ValueError(
                "Unknown or duplicate gold sample"
            )

        seen.add(sid)

        if row.get(
            "label_source"
        ) != "manual":

            raise ValueError(
                "Only manual gold labels are accepted"
            )

        if row.get("label") not in GROUPS:

            raise ValueError(
                "Invalid manual label"
            )

        original = by_id[sid]

        for field in IMMUTABLE_FIELDS:
            if field == "description" and not (field in row or field in original):
                continue
            if field not in row or field not in original:
                raise ValueError("Gold data differs from manifest")

            if dataset_digest(
                row[field]
            ) != dataset_digest(
                original[field]
            ):

                raise ValueError(
                    "Gold data differs from manifest"
                )

    return rows


# ============================================================
# 5. VALIDATE WEAK DATA
# ============================================================

def validate_weak_document(
    document,
    manifest
):

    if (

        document.get("schema_version") != 1

        or document.get(
            "feature_version"
        ) != FEATURE_VERSION

        or document.get(
            "dataset_type"
        ) != "weak_candidates"

        or tuple(
            document.get("feature_names", [])
        ) != WEAK_TRAIN_FEATURE_NAMES

    ):

        raise ValueError(
            "Invalid weak dataset schema"
        )

    _, reserved_groups, reserved_posters = (
        validate_manifest(manifest)
    )

    rows = document["rows"]

    if not isinstance(rows, list):

        raise ValueError(
            "Invalid weak rows"
        )

    seen_groups = set()

    seen_posters = set()

    for row in rows:

        group = row["split_group"]

        poster = row["poster_key"]

        if (

            not isinstance(group, str)

            or not group

            or type(poster) is not int

            or row.get("source") != "chotot"

            or row.get("label_source") != "weak"

            or row.get("label") != "moi_gioi"

            or row.get("label_verified") is not False

            or row.get("weak_rule")
                != "chotot_company_ad_true"

        ):

            raise ValueError(
                "Invalid weak label metadata"
            )

        if (

            group in reserved_groups

            or poster in reserved_posters

            or group in seen_groups

            or poster in seen_posters

        ):

            raise ValueError(
                "Weak/manual overlap or duplicate"
            )

        values = row["feature_values"]

        if set(values) != set(
            WEAK_TRAIN_FEATURE_NAMES
        ):

            raise ValueError(
                "Invalid weak feature schema"
            )

        vector_from_values(

            values,

            WEAK_TRAIN_FEATURE_NAMES
        )

        seen_groups.add(group)

        seen_posters.add(poster)

    return rows


# ============================================================
# 6. STRATIFIED GROUP SPLIT
# ============================================================

def split_manual_rows(
    rows,
    seed=SEED
):

    counts = class_counts([

        row["label"]

        for row in rows
    ])

    if any(
        row["label"] not in GROUPS
        for row in rows
    ):

        raise ValueError(
            "Unknown manual class"
        )

    if not all(

        count >= MIN_SAMPLES_PER_CLASS

        for count in counts.values()
    ):

        raise ValueError(
            "Need at least 5 manual samples "
            "per class for pilot training"
        )

    groups = {

        row["split_group"]

        for row in rows
    }

    posters = {

        row["poster_key"]

        for row in rows
    }

    if (

        len(groups) != len(rows)

        or len(posters) != len(rows)
    ):

        raise ValueError(
            "Duplicate manual groups or posters"
        )

    rng = random.Random(seed)

    train = []

    test = []

    # Each row represents a unique group.
    # Stratify separately for each class.

    for label in GROUPS:

        candidates = sorted(

            (

                row

                for row in rows

                if row["label"] == label
            ),

            key=lambda row: row["split_group"]
        )

        rng.shuffle(candidates)

        n_test = max(

            2,

            math.ceil(
                len(candidates) * TEST_RATIO
            )
        )

        test.extend(
            candidates[:n_test]
        )

        train.extend(
            candidates[n_test:]
        )

    rng.shuffle(train)
    rng.shuffle(test)

    train_groups = {
        row["split_group"]
        for row in train
    }

    test_groups = {
        row["split_group"]
        for row in test
    }

    if train_groups & test_groups:

        raise ValueError(
            "Train/test group leakage"
        )

    return train, test


# ============================================================
# 7. CHECK TRAINING READINESS
# ============================================================

def check_readiness(
    manifest_path,
    gold_path,
    weak_path=None
):

    manifest = read_json(
        manifest_path
    )

    _, groups, _ = validate_manifest(
        manifest
    )

    gold_exists = Path(
        gold_path
    ).is_file()

    manual_rows = []

    if gold_exists:

        manual_rows = validate_gold_document(

            read_json(gold_path),

            manifest
        )

    weak_rows = []

    if weak_path is not None:

        weak_rows = validate_weak_document(

            read_json(weak_path),

            manifest
        )

    counts = class_counts([

        row["label"]

        for row in manual_rows
    ])

    missing = {

        group: max(

            0,

            MIN_SAMPLES_PER_CLASS
            - counts[group]
        )

        for group in GROUPS
    }

    ready = (

        gold_exists

        and all(
            value == 0
            for value in missing.values()
        )
    )

    return {

        "mode": "training_readiness",

        "reserved_manual_groups":
            len(groups),

        "gold_file_exists": gold_exists,

        "manual_labels":
            len(manual_rows),

        "manual_class_counts": counts,

        "weak_candidates":
            len(weak_rows),

        "minimum_per_class":
            MIN_SAMPLES_PER_CLASS,

        "additional_labels_needed":
            missing,

        "ready_for_pilot_training": ready,

        "ready_for_LR2":

            ready and bool(weak_rows),

        "models_trained": 0,

        "note": (
            "Weak labels cannot replace "
            "the four manual classes. "
            "Minimum counts are only a "
            "pilot-training threshold."
        )
    }


# ============================================================
# 8. FIT MODEL CONFIGURATIONS
# ============================================================

def fit_configurations(
    train_rows,
    weak_rows,
    seed=SEED
):

    artifacts = {}

    artifacts["LR1"] = fit_model(

        train_rows,

        configuration="LR1",

        seed=seed
    )

    artifacts["LR1B"] = fit_model(

        train_rows,

        configuration="LR1B",

        seed=seed
    )

    if weak_rows:

        artifacts["LR2"] = fit_model(

            train_rows,

            weak_rows=weak_rows,

            configuration="LR2",

            seed=seed
        )

    return artifacts


# ============================================================
# 9. REAL TRAINING
# ============================================================

def train_real(
    manifest_path,
    gold_path,
    output_dir,
    weak_path=None,
    seed=SEED
):

    output_dir = Path(output_dir)

    if output_dir.exists():

        raise ValueError(
            "Model output directory already exists"
        )

    manifest = read_json(
        manifest_path
    )

    gold = read_json(
        gold_path
    )

    manual_rows = validate_gold_document(

        gold,

        manifest
    )

    weak_rows = []

    weak_document = None

    if weak_path is not None:

        weak_document = read_json(
            weak_path
        )

        weak_rows = validate_weak_document(

            weak_document,

            manifest
        )

    train_rows, test_rows = (

        split_manual_rows(

            manual_rows,

            seed
        )
    )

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

        or weak_groups & test_groups

        or weak_groups & train_groups

    ):

        raise ValueError(
            "Detected data leakage"
        )

    start = time.perf_counter()

    artifacts = fit_configurations(

        train_rows,

        weak_rows,

        seed
    )

    # Freeze the split before evaluation.
    # Commit 20 must reuse these exact samples.

    split = {

        "schema_version": 1,

        "dataset_type": "manual_group_split",

        "batch_id": manifest["batch_id"],

        "seed": seed,

        "requested_test_ratio": TEST_RATIO,

        "gold_digest": dataset_digest(gold),

        "manifest_digest":
            dataset_digest(manifest),

        "weak_digest":

            dataset_digest(weak_document)

            if weak_document is not None

            else None,

        "train_sample_ids": [

            row["sample_id"]

            for row in train_rows
        ],

        "test_sample_ids": [

            row["sample_id"]

            for row in test_rows
        ],

        "train_groups": sorted(
            train_groups
        ),

        "test_groups": sorted(
            test_groups
        ),

        "weak_train_groups": sorted(
            weak_groups
        )
    }

    for artifact in artifacts.values():

        artifact["training_mode"] = (
            "manual_real_data"
        )

        artifact["split_digest"] = (
            dataset_digest(split)
        )

    # Never overwrite an existing model run.

    output_dir.mkdir(

        parents=True,

        exist_ok=False
    )

    write_json(

        output_dir / "split.json",

        split
    )

    models = {}

    for configuration, artifact in (
        artifacts.items()
    ):

        filename = (
            f"{configuration}.joblib"
        )

        joblib.dump(

            artifact,

            output_dir / filename
        )

        models[configuration] = {

            "artifact": filename,

            **model_metadata(artifact)
        }

    report = {

        "mode": "real_training",

        "feature_version": FEATURE_VERSION,

        "manual_samples":
            len(manual_rows),

        "manual_train_samples":
            len(train_rows),

        "manual_test_samples":
            len(test_rows),

        "actual_test_ratio": round(

            len(test_rows)
            / len(manual_rows),

            4
        ),

        "manual_train_class_counts":
            class_counts([
                row["label"]
                for row in train_rows
            ]),

        "manual_test_class_counts":
            class_counts([
                row["label"]
                for row in test_rows
            ]),

        "weak_train_samples":
            len(weak_rows),

        "train_test_group_overlap":
            len(train_groups & test_groups),

        "weak_test_group_overlap":
            len(weak_groups & test_groups),

        "models_trained":
            len(artifacts),

        "models": models,

        "test_evaluated": False,

        "output_dir": str(output_dir),

        "elapsed_seconds": round(

            time.perf_counter() - start,

            2
        ),

        "note": (
            "Real models trained. "
            "Manual test samples remain held out "
            "for commit 20."
        )
    }

    write_json(

        output_dir / "training_report.json",

        report
    )

    return report


# ============================================================
# 10. SYNTHETIC DATA
# ============================================================

def make_demo_data():

    profiles = {

        "chinh_chu": (
            1,
            1,
            "Chính chủ cho thuê phòng"
        ),

        "moi_gioi": (
            30,
            8,
            "Chuyên môi giới nhận ký gửi nhà đất"
        ),

        "pass_phong": (
            1,
            1,
            "Pass lại phòng đang thuê"
        ),

        "van_hanh_mini": (
            15,
            2,
            "Vận hành hệ thống căn hộ dịch vụ"
        )
    }

    manual_rows = []

    for group in GROUPS:

        listings, locations, title = (
            profiles[group]
        )

        for index in range(12):

            key = len(manual_rows) + 1

            manual_rows.append({

                "sample_id": f"demo-{key}",

                "poster_key": key,

                "split_group": f"demo:{key}",

                "source": "synthetic",

                "features": {

                    "n_listings":
                        listings + index % 3,

                    "n_locations":
                        locations,

                    "n_property_types":
                        1 + index % 2,

                    "source_active_ads":
                        None,

                    "is_company_ad":

                        group in (

                            "moi_gioi",

                            "van_hanh_mini"
                        )
                },

                "texts": [

                    f"{title} {20 + index}m2"
                ],

                "label": group,

                "label_source": "synthetic"
            })

    weak_rows = []

    for index in range(8):

        values = build_features(

            {

                "n_listings": 20 + index,

                "n_locations": 4,

                "n_property_types": 2,

                "source_active_ads": None,

                "is_company_ad": True
            },

            ["Cho thuê căn hộ nhiều khu vực"]
        )

        weak_rows.append({

            "poster_key": 1000 + index,

            "split_group": f"weak-demo:{index}",

            "source": "chotot",

            "feature_values": {

                name: values[name]

                for name in
                WEAK_TRAIN_FEATURE_NAMES
            },

            "label": "moi_gioi",

            "label_source": "weak",

            "label_verified": False,

            "weak_rule":
                "chotot_company_ad_true"
        })

    return manual_rows, weak_rows


# ============================================================
# 11. SYNTHETIC TRAINING DEMO
# ============================================================

def run_demo():

    manual_rows, weak_rows = (
        make_demo_data()
    )

    train_rows, test_rows = (
        split_manual_rows(manual_rows)
    )

    artifacts = fit_configurations(

        train_rows,

        weak_rows
    )

    models = {}

    gold_labels = [

        row["label"]

        for row in test_rows
    ]

    for name, artifact in artifacts.items():

        predictions = [

            predict_owner_model(

                artifact,

                row["features"],

                row["texts"]
            )

            for row in test_rows
        ]

        metrics = classification_metrics(

            gold_labels,

            [

                result["predicted_group"]

                for result in predictions
            ]
        )

        models[name] = {

            "training_report":
                artifact["training_report"],

            "dropped_features":
                artifact["dropped_features"],

            "synthetic_test_accuracy":

                metrics[
                    "overall_accuracy_percent"
                ],

            "synthetic_test_macro_f1":

                metrics["macro_f1_percent"],

            "sample_prediction":
                predictions[0]
        }

    return {

        "mode": "synthetic_training_demo",

        "synthetic_samples":
            len(manual_rows),

        "train_samples":
            len(train_rows),

        "test_samples":
            len(test_rows),

        "weak_demo_samples":
            len(weak_rows),

        "models_trained":
            len(artifacts),

        "models": models,

        "model_files_written": 0,

        "warning": (
            "Synthetic data only. "
            "No real-world quality conclusion "
            "can be inferred."
        )
    }


# ============================================================
# 12. COMMAND LINE
# ============================================================

def main():

    parser = argparse.ArgumentParser(

        description="Train Owner Score models"
    )

    sub = parser.add_subparsers(

        dest="command",

        required=True
    )

    sub.add_parser("demo")

    check = sub.add_parser("check")

    train = sub.add_parser("train")

    for command in (check, train):

        command.add_argument(
            "--manifest",
            required=True
        )

        command.add_argument(
            "--gold",
            required=True
        )

        command.add_argument(
            "--weak",
            default=None
        )

    train.add_argument(
        "--out",
        required=True
    )

    train.add_argument(
        "--seed",
        type=int,
        default=SEED
    )

    args = parser.parse_args()

    print("=" * 60)

    print(
        "COMMIT 19 - OWNER MODEL TRAINING"
    )

    print("=" * 60)

    try:

        if args.command == "demo":

            report = run_demo()

        elif args.command == "check":

            report = check_readiness(

                args.manifest,

                args.gold,

                args.weak
            )

        else:

            report = train_real(

                args.manifest,

                args.gold,

                args.out,

                args.weak,

                args.seed
            )

    except (ValueError, FileNotFoundError) as error:

        raise SystemExit(

            f"TRAINING BLOCKED: {error}"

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
