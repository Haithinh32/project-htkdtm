
"""Commit 18 - Audit owner features and export weak candidates."""

import argparse
import json
import math
import time

from collections import Counter
from statistics import mean

from owner_dataset import (

    read_posters,

    eligible_rows,

    read_json,

    write_json
)

from owner_features import (

    FEATURE_VERSION,

    FEATURE_NAMES,

    WEAK_TRAIN_FEATURE_NAMES,

    MISSING_FEATURES,

    COUNT_FIELDS,

    build_features,

    weak_label_status
)


# ============================================================
# 1. TINH TY LE
# ============================================================

def percentage(value, total):

    if not total:

        return None

    return round(

        100 * value / total,

        2
    )


# ============================================================
# 2. DOC TAP MAU DANH RIENG CHO GAN NHAN
# ============================================================

def load_reserved_groups(manifest_path):

    manifest = read_json(
        manifest_path
    )

    if manifest.get("schema_version") != 1:

        raise ValueError(
            "Unsupported manifest schema"
        )

    rows = manifest["rows"]

    if not rows:

        raise ValueError(
            "Empty manual sample manifest"
        )

    groups = set()

    posters = set()

    for row in rows:

        group = row["split_group"]

        poster = row["poster_key"]

        if (

            not isinstance(group, str)

            or not group

            or type(poster) is not int
        ):

            raise ValueError(
                "Invalid reserved sample"
            )

        if group in groups or poster in posters:

            raise ValueError(
                "Duplicate reserved sample"
            )

        groups.add(group)

        posters.add(poster)

    return groups, posters


# ============================================================
# 3. THONG KE GIA TRI COMPANY_AD
# ============================================================

def company_ad_state(value):

    if value is None:

        return "missing"

    if value is True:

        return "true"

    if value is False:

        return "false"

    return "invalid"


# ============================================================
# 4. THONG KE DAC TRUNG
# ============================================================

def summarize_feature(values):

    if not values:

        return {

            "count": 0,

            "min": None,

            "max": None,

            "mean": None,

            "nonzero": 0,

            "nonzero_percent": None
        }

    nonzero = sum(

        value != 0

        for value in values
    )

    return {

        "count": len(values),

        "min": round(min(values), 4),

        "max": round(max(values), 4),

        "mean": round(mean(values), 4),

        "nonzero": nonzero,

        "nonzero_percent": percentage(

            nonzero,

            len(values)
        )
    }


# ============================================================
# 5. CHUAN BI TAP UNG VIEN NHAN YEU
# ============================================================

def collect_weak_candidates(
    rows,
    vectors,
    reserved_groups,
    reserved_posters
):

    statuses = Counter()

    selected = []

    seen = set()

    # Neu bat ky ban ghi nao trong cung cum
    # co tin hieu manh cua lop khac moi gioi,
    # khong dung cum do lam nhan yeu.

    other_signals = (

        "keyword_chinh_chu_count",

        "keyword_pass_phong_count",

        "keyword_van_hanh_mini_count"
    )

    blocked_groups = {

        row["split_group"]

        for row, values in zip(
            rows,
            vectors,
            strict=True
        )

        if any(

            values[name] > 0

            for name in other_signals
        )
    }

    pairs = sorted(

        zip(
            rows,
            vectors,
            strict=True
        ),

        key=lambda pair: pair[0]["poster_key"]
    )

    for row, values in pairs:

        status = weak_label_status(

            row,

            values,

            reserved_groups,

            reserved_posters
        )

        group = row["split_group"]

        if status != "candidate":

            statuses[status] += 1

            continue

        if group in blocked_groups:

            statuses[
                "conflicting_cluster_signals"
            ] += 1

            continue

        if group in seen:

            statuses[
                "duplicate_weak_cluster"
            ] += 1

            continue

        seen.add(group)

        statuses["selected"] += 1

        # Khong xuat tieu de hay thong tin lien he.
        # Chi xuat vector so va metadata can thiet.

        selected.append({

            "poster_key": row["poster_key"],

            "split_group": group,

            "source": row["source"],

            "feature_values": {

                name: values[name]

                for name in WEAK_TRAIN_FEATURE_NAMES
            },

            "label": "moi_gioi",

            "label_source": "weak",

            "weak_rule": (
                "chotot_company_ad_true"
            ),

            "label_verified": False
        })

    return selected, dict(statuses)


# ============================================================
# 6. THUC NGHIEM FEATURE ENGINEERING
# ============================================================

def evaluate_features(
    manifest_path,
    weak_output=None
):

    reserved_groups, reserved_posters = (

        load_reserved_groups(
            manifest_path
        )
    )

    print(
        "Dang doc du lieu PostgreSQL...",
        flush=True
    )

    raw_rows = read_posters()

    rows = eligible_rows(
        raw_rows
    )

    if not rows:

        raise ValueError(
            "No eligible posters"
        )

    total = len(rows)

    start = time.perf_counter()

    vectors = []

    values_by_feature = {

        name: []

        for name in FEATURE_NAMES
    }

    company_by_source = {}

    invalid_vector_count = 0

    posters_with_multiple_titles = 0

    posters_with_similarity = 0

    posters_high_similarity = 0

    print(

        f"So ban ghi du dieu kien: {total}",

        flush=True
    )

    for index, row in enumerate(
        rows,
        1
    ):

        values = build_features(

            row["features"],

            row["texts"], row.get("description")
        )

        if (

            tuple(values) != FEATURE_NAMES

            or not all(

                math.isfinite(value)

                for value in values.values()
            )
        ):

            invalid_vector_count += 1

            raise ValueError(
                "Invalid feature vector"
            )

        vectors.append(values)

        for name in FEATURE_NAMES:

            values_by_feature[name].append(

                values[name]
            )

        source = row["source"]

        if source not in company_by_source:

            company_by_source[source] = Counter()

        state = company_ad_state(

            row["features"].get(
                "is_company_ad"
            )
        )

        company_by_source[source][state] += 1

        if values["title_count"] >= 2:

            posters_with_multiple_titles += 1

        if values["similarity_pair_count"] > 0:

            posters_with_similarity += 1

            if values["max_jaccard_similarity"] >= 0.8:

                posters_high_similarity += 1

        if index % 500 == 0 or index == total:

            print(

                f"Dang xu ly: {index}/{total}",

                flush=True
            )

    # --------------------------------------------------------
    # Thong ke du lieu thieu
    # --------------------------------------------------------

    missing = {

        name: {

            "count": int(

                sum(
                    values_by_feature[name]
                )
            ),

            "percent": percentage(

                sum(
                    values_by_feature[name]
                ),

                total
            )
        }

        for name in MISSING_FEATURES
    }

    # --------------------------------------------------------
    # Tao ung vien nhan yeu
    # --------------------------------------------------------

    weak_rows, weak_statuses = (

        collect_weak_candidates(

            rows,

            vectors,

            reserved_groups,

            reserved_posters
        )
    )

    weak_groups = {

        row["split_group"]

        for row in weak_rows
    }

    weak_posters = {

        row["poster_key"]

        for row in weak_rows
    }

    group_overlap = len(

        weak_groups & reserved_groups
    )

    poster_overlap = len(

        weak_posters & reserved_posters
    )

    if group_overlap or poster_overlap:

        raise ValueError(
            "Manual/weak data overlap"
        )

    if len(weak_groups) != len(weak_rows):

        raise ValueError(
            "Duplicate weak cluster"
        )

    if weak_output is not None:

        write_json(

            weak_output,

            {

                "schema_version": 1,

                "feature_version": FEATURE_VERSION,

                "dataset_type": "weak_candidates",

                "feature_names": list(
                    WEAK_TRAIN_FEATURE_NAMES
                ),

                "rows": weak_rows,

                "note": (
                    "Unverified weak labels. "
                    "Not ground truth. "
                    "Never use as test labels."
                )
            }
        )

    # --------------------------------------------------------
    # Bao cao tong hop
    # --------------------------------------------------------

    return {

        "mode": "owner_feature_audit",

        "feature_version": FEATURE_VERSION,

        "dw_poster_rows": len(raw_rows),

        "eligible_poster_rows": total,

        "skipped_poster_rows": len(raw_rows) - total,

        "unique_eligible_split_groups": len({

            row["split_group"]

            for row in rows
        }),

        "feature_count": len(
            FEATURE_NAMES
        ),

        "weak_train_feature_count": len(
            WEAK_TRAIN_FEATURE_NAMES
        ),

        "feature_names": list(
            FEATURE_NAMES
        ),

        "valid_feature_vectors": len(
            vectors
        ),

        "invalid_feature_vectors":
            invalid_vector_count,

        "missing_features": missing,

        "feature_statistics": {

            name: summarize_feature(values)

            for name, values
            in values_by_feature.items()
        },

        "similarity_statistics": {

            "posters_with_multiple_titles":
                posters_with_multiple_titles,

            "posters_with_similarity":
                posters_with_similarity,

            "posters_max_similarity_ge_0_8":
                posters_high_similarity,

            "high_similarity_percent": percentage(

                posters_high_similarity,

                posters_with_similarity
            )
        },

        "company_ad_by_source": {

            source: {

                state: counts[state]

                for state in (

                    "true",

                    "false",

                    "missing",

                    "invalid"
                )
            }

            for source, counts
            in company_by_source.items()
        },

        "weak_label_statistics": {

            "reserved_manual_groups": len(
                reserved_groups
            ),

            "reserved_manual_posters": len(
                reserved_posters
            ),

            "weak_candidates": len(
                weak_rows
            ),

            "weak_class_counts": {

                "chinh_chu": 0,

                "moi_gioi": len(weak_rows),

                "pass_phong": 0,

                "van_hanh_mini": 0
            },

            "unique_weak_groups": len(
                weak_groups
            ),

            "manual_group_overlap":
                group_overlap,

            "manual_poster_overlap":
                poster_overlap,

            "status_counts":
                weak_statuses,

            "weak_file_written":
                weak_output is not None,

            "weak_output":

                str(weak_output)

                if weak_output is not None

                else None
        },

        "elapsed_seconds": round(

            time.perf_counter() - start,

            2
        ),

        "models_trained": 0,

        "database_writes": 0,

        "external_requests": 0,

        "note": (

            "Feature engineering and weak-label "

            "candidate audit only. "

            "No model training or accuracy evaluation."
        )
    }


# ============================================================
# 7. CHUONG TRINH CHINH
# ============================================================

def main():

    parser = argparse.ArgumentParser(

        description="Audit Owner Score features"
    )

    parser.add_argument(

        "--manifest",

        required=True
    )

    parser.add_argument(

        "--weak-output",

        default=None
    )

    args = parser.parse_args()

    print("=" * 60)

    print(
        "COMMIT 18 - OWNER FEATURE ENGINEERING"
    )

    print("=" * 60)

    report = evaluate_features(

        manifest_path=args.manifest,

        weak_output=args.weak_output
    )

    print("=" * 60)

    print("KET QUA THUC NGHIEM")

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
