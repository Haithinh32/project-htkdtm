"""Commit 27 - Targeted sampling for Owner Score."""

import argparse
import json
import random

from collections import Counter
from pathlib import Path
from uuid import uuid4

from owner_dataset import (
    GROUPS,
    LABEL_CONFIG,
    read_posters,
    eligible_rows,
    read_json,
    write_json,
    task_data
)

from owner_features import build_features


TARGETS = (
    "moi_gioi",
    "van_hanh_mini"
)


# ============================================================
# 1. XAC DINH UNG VIEN
# ============================================================

def candidate_priority(row, weak_groups):

    values = build_features(
        row["features"],
        row["texts"]
    )

    signals = {
        group: values[f"keyword_{group}_count"]
        for group in GROUPS
    }

    active = [
        group for group in GROUPS
        if signals[group] > 0
    ]

    # Uu tien tin hieu ro rang.
    # Khong tu dong gan nhan.

    if len(active) == 1 and active[0] in TARGETS:
        return active[0], 1

    # Bo qua tin hieu mau thuan.
    if active:
        return None, None

    broker = values["broker_mention"] > 0
    operator = values["operator_mention"] > 0

    if broker and operator:
        return None, None

    # Tin hieu mo rong: chi de chon mau.

    if broker:
        return "moi_gioi", 2

    if operator:
        return "van_hanh_mini", 2

    # Weak label chi la nguon ung vien.

    if row["split_group"] in weak_groups:
        return "moi_gioi", 3

    return None, None


# ============================================================
# 2. LAY MAU BO SUNG
# ============================================================

def select_candidates(
    rows,
    manifest,
    weak,
    per_class=40,
    seed=42
):

    if per_class <= 0:
        raise ValueError("per_class must be positive")

    reserved_groups = {
        row["split_group"]
        for row in manifest["rows"]
    }

    reserved_posters = {
        row["poster_key"]
        for row in manifest["rows"]
    }

    weak_groups = {
        row["split_group"]
        for row in weak["rows"]
    }

    pools = {
        target: [] for target in TARGETS
    }

    excluded = 0

    for row in rows:

        if (
            row["split_group"] in reserved_groups
            or row["poster_key"] in reserved_posters
        ):
            excluded += 1
            continue

        target, priority = candidate_priority(
            row,
            weak_groups
        )

        if target is None:
            continue

        pools[target].append(
            (priority, row)
        )

    rng = random.Random(seed)

    selected = []
    seen_groups = set(reserved_groups)
    seen_posters = set(reserved_posters)

    selected_counts = Counter()
    priority_counts = Counter()

    for target in TARGETS:

        pool = sorted(
            pools[target],
            key=lambda item: item[1]["poster_key"]
        )

        rng.shuffle(pool)

        pool.sort(key=lambda item: item[0])

        for priority, row in pool:

            if selected_counts[target] >= per_class:
                break

            group = row["split_group"]
            poster = row["poster_key"]

            if group in seen_groups or poster in seen_posters:
                continue

            seen_groups.add(group)
            seen_posters.add(poster)

            selected.append(row)

            selected_counts[target] += 1

            priority_counts[
                f"{target}_priority_{priority}"
            ] += 1

    rng.shuffle(selected)

    report = {
        "original_manifest_samples": len(
            manifest["rows"]
        ),

        "eligible_rows": len(rows),

        "excluded_existing_rows": excluded,

        "candidate_pool": {
            target: len({
                row["split_group"]
                for _, row in pools[target]
            })
            for target in TARGETS
        },

        "selected_candidates": {
            target: selected_counts[target]
            for target in TARGETS
        },

        "selected_by_priority": dict(
            priority_counts
        ),

        "supplementary_samples": len(selected),

        "manual_group_overlap": 0,

        "automatic_labels_created": 0,

        "database_writes": 0
    }

    return selected, report


# ============================================================
# 3. TAO MANIFEST VA TASKS MOI
# ============================================================

def export_supplement(
    manifest_path,
    weak_path,
    out,
    per_class=40,
    seed=42
):

    manifest = read_json(manifest_path)
    weak = read_json(weak_path)

    if manifest.get("schema_version") != 1:
        raise ValueError("Invalid manifest schema")

    if (
        weak.get("schema_version") != 1
        or weak.get("dataset_type") != "weak_candidates"
    ):
        raise ValueError("Invalid weak dataset")

    original_rows = manifest["rows"]

    for field in (
        "sample_id",
        "split_group",
        "poster_key"
    ):
        if len({
            row[field] for row in original_rows
        }) != len(original_rows):
            raise ValueError(
                f"Duplicate {field} in original manifest"
            )

    print(
        "Dang doc du lieu PostgreSQL...",
        flush=True
    )

    rows = eligible_rows(
        read_posters()
    )

    selected, report = select_candidates(
        rows,
        manifest,
        weak,
        per_class,
        seed
    )

    if not selected:
        return report

    batch_id = uuid4().hex

    new_rows = [
        {
            **row,
            "sample_id": f"{batch_id}-{i:03d}"
        }
        for i, row in enumerate(selected, 1)
    ]

    combined_rows = original_rows + new_rows

    for field in (
        "sample_id",
        "split_group",
        "poster_key"
    ):
        if len({
            row[field] for row in combined_rows
        }) != len(combined_rows):
            raise ValueError(
                f"Duplicate {field} in combined manifest"
            )

    report["combined_samples"] = len(
        combined_rows
    )

    combined_manifest = {

        "schema_version": 1,

        "batch_id": batch_id,

        "original_batch_id": manifest["batch_id"],

        "sampling": {
            **report,
            "seed": seed,
            "target_per_class": per_class,
            "sampling_method": "targeted",
            "manual_labels": 0
        },

        "rows": combined_rows
    }

    # Chi import task moi vao Label Studio.
    # Khong hien thi nhan muc tieu hay priority.

    tasks = [
        {"data": task_data(row)}
        for row in new_rows
    ]

    out = Path(out)

    out.mkdir(
        parents=True,
        exist_ok=False
    )

    write_json(
        out / "manifest.json",
        combined_manifest
    )

    write_json(
        out / "tasks.json",
        tasks
    )

    write_json(
        out / "sampling_report.json",
        report
    )

    (out / "label_config.xml").write_text(
        LABEL_CONFIG,
        encoding="utf-8"
    )

    return {
        **report,
        "output_dir": str(out)
    }


# ============================================================
# 4. CLI
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description="Targeted Owner Score sampling"
    )

    parser.add_argument(
        "--manifest",
        required=True
    )

    parser.add_argument(
        "--weak",
        required=True
    )

    parser.add_argument(
        "--out",
        required=True
    )

    parser.add_argument(
        "--per-class",
        type=int,
        default=40
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42
    )

    args = parser.parse_args()

    print("=" * 60)
    print("COMMIT 27 - TARGETED OWNER SAMPLING")
    print("=" * 60)

    report = export_supplement(
        args.manifest,
        args.weak,
        args.out,
        args.per_class,
        args.seed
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