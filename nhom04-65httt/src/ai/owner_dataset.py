
"""Commit 16: export DW owner samples and import reviewed Label Studio labels.

All generated datasets stay local. This module never changes PostgreSQL.
"""

import argparse
import json
import random
import re
import sys

from collections import Counter
from pathlib import Path
from uuid import uuid4


# ============================================================
# 1. CAU HINH DU LIEU OWNER SCORE
# ============================================================

GROUPS = (
    "chinh_chu",
    "moi_gioi",
    "pass_phong",
    "van_hanh_mini"
)

ABSTAIN = "khong_du_can_cu"

SOURCES = (
    "chotot",
    "phongtro123"
)

FEATURES = (
    "n_listings",
    "n_locations",
    "n_property_types",
    "source_active_ads",
    "is_company_ad"
)

BACKEND_DIR = (
    Path(__file__).resolve().parents[1] / "backend"
)


# ============================================================
# 2. TRUY VAN DU LIEU TU DW
# ============================================================

SQL = """
SELECT p.poster_key, p.owner_cluster_id, s.code AS source,
       p.n_listings, p.n_locations, p.n_property_types,
       p.source_active_ads, p.is_company_ad,
       ARRAY(SELECT f.title FROM dw.fact_listing f
             WHERE f.poster_key = p.poster_key
               AND f.title IS NOT NULL AND btrim(f.title) <> ''
             ORDER BY f.updated_at DESC NULLS LAST, f.listing_key DESC
             LIMIT 5) AS texts
FROM dw.dim_poster p
JOIN dw.dim_source s ON s.source_key = p.source_key
ORDER BY p.poster_key
"""


# ============================================================
# 3. CAU HINH LABEL STUDIO
# ============================================================

LABEL_CONFIG = """<View>
  <Header value="$sample_id"/>
  <Text name="meta" value="$meta"/>
  <Text name="text" value="$text"/>
  <Choices name="poster_group" toName="text" choice="single" required="true">
    <Choice value="chinh_chu" hint="Chủ tài sản trực tiếp cho thuê"/>
    <Choice value="moi_gioi" hint="Trung gian, môi giới hoặc nhận ký gửi"/>
    <Choice value="pass_phong" hint="Nhượng phòng hoặc tìm người ở ghép"/>
    <Choice value="van_hanh_mini" hint="Đơn vị quản lý, vận hành nhà cho thuê"/>
    <Choice value="khong_du_can_cu" hint="Không đủ căn cứ hoặc mâu thuẫn"/>
  </Choices>
</View>
"""


# ============================================================
# 4. LOC THONG TIN LIEN HE
# ============================================================

PHONE_RE = re.compile(
    r"(?:\+?84|0)(?:[\s.\-]?\d){8,10}"
)

EMAIL_RE = re.compile(
    r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"
)

URL_RE = re.compile(
    r"(?:https?://|www\.)\S+",
    re.I
)


def mask_text(text):

    text = URL_RE.sub(
        "[LINK]",
        text or ""
    )

    text = EMAIL_RE.sub(
        "[EMAIL]",
        text
    )

    text = PHONE_RE.sub(
        "[SĐT]",
        text
    )

    return " ".join(text.split())


# ============================================================
# 5. DOC DU LIEU POSTGRESQL
# ============================================================

def read_posters():

    sys.path.insert(0, str(BACKEND_DIR))

    try:
        import db

    finally:
        sys.path.pop(0)

    with db.connect() as conn:

        conn.execute(
            "SET TRANSACTION READ ONLY"
        )

        rows = conn.execute(
            SQL
        ).fetchall()

    return rows


# ============================================================
# 6. XAC DINH CUM NGUOI DANG
# ============================================================

def group_id(row):

    cluster = row.get(
        "owner_cluster_id"
    )

    if cluster is not None:

        return f"cluster:{cluster}"

    return f"poster:{row['poster_key']}"


# ============================================================
# 7. LOC NGUOI DANG DU DIEU KIEN
# ============================================================

def eligible_rows(rows):

    result = []

    for row in rows:

        if row.get("source") not in SOURCES:
            continue

        texts = [
            mask_text(t)
            for t in (row.get("texts") or [])
        ]

        texts = list(
            dict.fromkeys(
                t for t in texts if t
            )
        )[:5]

        if not texts:
            continue

        result.append({

            "poster_key": int(
                row["poster_key"]
            ),

            "split_group": group_id(row),

            "source": row["source"],

            "features": {
                key: row.get(key)
                for key in FEATURES
            },

            "texts": texts
        })

    return result


# ============================================================
# 8. LAY MAU CAN BANG THEO NGUON
# ============================================================

def select_sample(
    rows,
    per_source=100,
    seed=42
):

    if per_source <= 0:

        raise ValueError(
            "per_source must be positive"
        )

    rng = random.Random(seed)

    pools = {}

    for source in SOURCES:

        candidates = sorted(
            (
                r for r in rows
                if r["source"] == source
            ),
            key=lambda r: r["poster_key"]
        )

        rng.shuffle(candidates)

        unique = {}

        for row in candidates:

            unique.setdefault(
                row["split_group"],
                row
            )

        pool = list(unique.values())

        rng.shuffle(pool)

        pools[source] = iter(pool)

    seen = set()

    selected = []

    counts = dict.fromkeys(
        SOURCES,
        0
    )

    active = set(SOURCES)

    while active:

        for source in SOURCES:

            if source not in active:
                continue

            if counts[source] >= per_source:

                active.remove(source)

                continue

            for row in pools[source]:

                if row["split_group"] in seen:
                    continue

                seen.add(
                    row["split_group"]
                )

                selected.append(row)

                counts[source] += 1

                break

            else:

                active.remove(source)

    rng.shuffle(selected)

    return selected, counts


# ============================================================
# 9. TAO DU LIEU HIEN THI LABEL STUDIO
# ============================================================

def task_data(row):

    f = row["features"]

    # Khong hien thi company_ad
    # de han che thien lech khi gan nhan

    def show(key):

        return (
            "?"
            if f[key] is None
            else str(f[key])
        )

    return {

        "sample_id": row["sample_id"],

        "source": row["source"],

        "meta": (
            f"Nguồn: {row['source']} | "
            f"Số tin: {show('n_listings')} | "
            f"Khu vực: {show('n_locations')} | "
            f"Loại hình: {show('n_property_types')} | "
            f"Tin hoạt động: {show('source_active_ads')}"
        ),

        "text": "\n".join(
            f"{i}. {t}"
            for i, t in enumerate(
                row["texts"],
                1
            )
        )
    }


# ============================================================
# 10. TAO TAP DU LIEU GAN NHAN
# ============================================================

def make_bundle(
    rows,
    per_source=100,
    seed=42
):

    eligible = eligible_rows(rows)

    selected, counts = select_sample(
        eligible,
        per_source,
        seed
    )

    if not selected:

        raise ValueError(
            "No eligible posters with titles"
        )

    batch_id = uuid4().hex

    manifest_rows = [

        {
            **row,

            "sample_id": (
                f"{batch_id}-{i:03d}"
            )
        }

        for i, row in enumerate(
            selected,
            1
        )
    ]

    report = {

        "dw_poster_rows": len(rows),

        "eligible_poster_rows": len(
            eligible
        ),

        "eligible_split_groups": len({

            r["split_group"]

            for r in eligible
        }),

        "eligible_rows_by_source": dict(

            Counter(

                r["source"]

                for r in eligible
            )
        ),

        "target_samples": 2 * per_source,

        "exported_samples": len(
            manifest_rows
        ),

        "samples_by_source": counts,

        "unique_split_groups": len({

            r["split_group"]

            for r in manifest_rows
        }),

        "samples_without_cluster": sum(

            r["split_group"].startswith(
                "poster:"
            )

            for r in manifest_rows
        ),

        "manual_labels": 0,

        "seed": seed,

        "note": (
            "DW titles only. "
            "No labels inferred from DW "
            "or company_ad. Keep all data local."
        )
    }

    manifest = {

        "schema_version": 1,

        "batch_id": batch_id,

        "sampling": report,

        "rows": manifest_rows
    }

    tasks = [

        {
            "data": task_data(row)
        }

        for row in manifest_rows
    ]

    return manifest, tasks, report


# ============================================================
# 11. DOC VA GHI FILE JSON
# ============================================================

def read_json(path):

    with Path(path).open(
        encoding="utf-8-sig"
    ) as f:

        return json.load(f)


def write_json(path, value):

    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Khong ghi de file da ton tai
    with path.open(
        "x",
        encoding="utf-8"
    ) as f:

        json.dump(
            value,
            f,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        )


# ============================================================
# 12. XUAT DU LIEU LABEL STUDIO
# ============================================================

def export_dataset(
    out,
    per_source=100,
    seed=42
):

    manifest, tasks, report = make_bundle(

        read_posters(),

        per_source,

        seed
    )

    out = Path(out)

    out.mkdir(
        parents=True,
        exist_ok=False
    )

    write_json(
        out / "manifest.json",
        manifest
    )

    write_json(
        out / "tasks.json",
        tasks
    )

    (
        out / "label_config.xml"
    ).write_text(

        LABEL_CONFIG,

        encoding="utf-8"
    )

    return {

        **report,

        "output_dir": str(out)
    }


# ============================================================
# 13. KIEM TRA TRANG THAI GAN NHAN
# ============================================================

def annotation_status(task):

    votes = []

    for annotation in (
        task.get("annotations") or []
    ):

        if (
            annotation.get("was_cancelled")
            or annotation.get("skipped")
        ):
            continue

        results = (
            annotation.get("result") or []
        )

        choices = [

            r

            for r in results

            if r.get("from_name") == "poster_group"
        ]

        if len(choices) != 1:

            return "invalid_annotation", None

        result = choices[0]

        value = result.get("value") or {}

        labels = value.get("choices")

        if (

            result.get("type") != "choices"

            or not isinstance(labels, list)

            or len(labels) != 1

            or labels[0] not in (
                *GROUPS,
                ABSTAIN
            )
        ):

            return "invalid_annotation", None

        votes.append(
            labels[0]
        )

    if not votes:

        return "unreviewed", None

    if len(set(votes)) != 1:

        return "conflicting", None

    if votes[0] == ABSTAIN:

        return "abstained", None

    return "accepted", votes[0]


# ============================================================
# 14. NHAP VA CHUAN HOA DU LIEU GAN NHAN
# ============================================================

def import_annotations(
    manifest,
    tasks
):

    if (

        manifest.get("schema_version") != 1

        or not isinstance(tasks, list)
    ):

        raise ValueError(
            "Expected schema v1 manifest "
            "and full Label Studio JSON list"
        )

    rows = manifest["rows"]

    by_id = {

        row["sample_id"]: row

        for row in rows
    }

    if (

        len(by_id) != len(rows)

        or len({

            r["split_group"]

            for r in rows

        }) != len(rows)
    ):

        raise ValueError(
            "Duplicate sample or split group in manifest"
        )

    accepted = []

    seen = set()

    statuses = Counter()

    review_queue = []

    for task in tasks:

        data = task.get("data") or {}

        sid = data.get("sample_id")

        if sid not in by_id or sid in seen:

            raise ValueError(
                "Unknown or duplicate sample ID in annotations"
            )

        seen.add(sid)

        row = by_id[sid]

        expected = task_data(row)

        if any(

            data.get(k) != v

            for k, v in expected.items()
        ):

            raise ValueError(
                "Task data differs from manifest"
            )

        status, label = annotation_status(
            task
        )

        statuses[status] += 1

        if label is not None:

            accepted.append({

                **row,

                "label": label,

                "label_source": "manual"
            })

        else:

            review_queue.append({

                "sample_id": sid,

                "status": status
            })

    # Thong ke cac mau chua co annotation
    for sid in sorted(
        set(by_id) - seen
    ):

        statuses["unreviewed"] += 1

        review_queue.append({

            "sample_id": sid,

            "status": "unreviewed"
        })

    counts = Counter(

        r["label"]

        for r in accepted
    )

    report = {

        "manifest_samples": len(rows),

        "imported_tasks": len(tasks),

        "accepted_labels": len(accepted),

        "status_counts": {

            s: statuses[s]

            for s in (

                "accepted",

                "unreviewed",

                "abstained",

                "conflicting",

                "invalid_annotation"
            )
        },

        "class_counts": {

            g: counts[g]

            for g in GROUPS
        },

        "all_four_classes_present": all(

            counts[g] > 0

            for g in GROUPS
        ),

        "note": (
            "Manual labels only; "
            "four classes present does not guarantee "
            "enough data to train/test."
        )
    }

    dataset = {

        "schema_version": 1,

        "batch_id": manifest["batch_id"],

        "rows": accepted,

        "review_queue": review_queue,

        "report": report
    }

    return dataset, report


# ============================================================
# 15. CHUONG TRINH CHINH
# ============================================================

def main():

    parser = argparse.ArgumentParser(

        description="Owner Score labeling dataset"
    )

    sub = parser.add_subparsers(

        dest="command",

        required=True
    )

    exp = sub.add_parser("export")

    exp.add_argument(
        "--out",
        required=True
    )

    exp.add_argument(
        "--per-source",
        type=int,
        default=100
    )

    exp.add_argument(
        "--seed",
        type=int,
        default=42
    )

    imp = sub.add_parser("import")

    imp.add_argument(
        "--manifest",
        required=True
    )

    imp.add_argument(
        "--input",
        required=True
    )

    imp.add_argument(
        "--output",
        required=True
    )

    args = parser.parse_args()

    if args.command == "export":

        report = export_dataset(

            args.out,

            args.per_source,

            args.seed
        )

    else:

        dataset, report = import_annotations(

            read_json(args.manifest),

            read_json(args.input)
        )

        write_json(

            args.output,

            dataset
        )

    print(

        json.dumps(

            report,

            ensure_ascii=False,

            indent=2
        )
    )


if __name__ == "__main__":

    main()
