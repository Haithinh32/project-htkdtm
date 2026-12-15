"""Commit 28 - Audit available Owner Score evidence."""

import argparse
import json
import sys

from collections import Counter

from owner_dataset import (
    BACKEND_DIR,
    read_json
)


# ============================================================
# 1. TRUY VAN THONG KE RAW VA DW
# ============================================================

TABLES = (
    "raw.listing_raw",
    "raw.poster_raw",
    "dw.fact_listing",
    "dw.dim_poster"
)


def count_tables(conn):

    result = {}

    for table in TABLES:

        row = conn.execute(
            f"SELECT COUNT(*) AS total FROM {table}"
        ).fetchone()

        result[table] = row["total"]

    return result


# ============================================================
# 2. KIEM TRA MO TA TRONG RAW
# ============================================================

RAW_DESCRIPTION_SQL = """
WITH latest_raw AS (
    SELECT DISTINCT ON (source, source_id)
        source,
        source_id,
        payload
    FROM raw.listing_raw
    WHERE source IN ('chotot', 'phongtro123')
    ORDER BY source, source_id, raw_id DESC
),
evidence AS (
    SELECT
        source,
        source_id,

        CASE
            WHEN source = 'chotot'
            THEN NULLIF(
                btrim(payload ->> 'body'),
                ''
            )

            WHEN source = 'phongtro123'
            THEN COALESCE(
                NULLIF(
                    btrim(
                        payload #>> '{detail,description}'
                    ),
                    ''
                ),
                NULLIF(
                    btrim(
                        payload #>> '{jsonld,description}'
                    ),
                    ''
                ),
                NULLIF(
                    btrim(payload ->> 'description'),
                    ''
                )
            )

            ELSE NULL
        END AS description

    FROM latest_raw
)

SELECT
    source,
    COUNT(*) AS unique_listings,

    COUNT(*) FILTER (
        WHERE description IS NOT NULL
    ) AS listings_with_description,

    COUNT(*) FILTER (
        WHERE description IS NULL
    ) AS listings_without_description

FROM evidence

GROUP BY source

ORDER BY source
"""


# ============================================================
# 3. KIEM TRA LIEN KET RAW VA DW
# ============================================================

MATCHED_DESCRIPTION_SQL = """
WITH latest_raw AS (
    SELECT DISTINCT ON (source, source_id)
        source,
        source_id,
        payload
    FROM raw.listing_raw
    WHERE source IN ('chotot', 'phongtro123')
    ORDER BY source, source_id, raw_id DESC
),
evidence AS (
    SELECT
        source,
        source_id,

        CASE
            WHEN source = 'chotot'
            THEN NULLIF(
                btrim(payload ->> 'body'),
                ''
            )

            WHEN source = 'phongtro123'
            THEN COALESCE(
                NULLIF(
                    btrim(
                        payload #>> '{detail,description}'
                    ),
                    ''
                ),
                NULLIF(
                    btrim(
                        payload #>> '{jsonld,description}'
                    ),
                    ''
                ),
                NULLIF(
                    btrim(payload ->> 'description'),
                    ''
                )
            )

            ELSE NULL
        END AS description

    FROM latest_raw
)

SELECT DISTINCT
    p.poster_key,
    p.owner_cluster_id,
    s.code AS source

FROM evidence e

JOIN dw.dim_source s
    ON s.code = e.source

JOIN dw.fact_listing f
    ON f.source_key = s.source_key
    AND f.source_listing_id = e.source_id

JOIN dw.dim_poster p
    ON p.poster_key = f.poster_key

WHERE e.description IS NOT NULL

ORDER BY p.poster_key
"""


# ============================================================
# 4. XAC DINH SPLIT GROUP
# ============================================================

def group_id(row):

    cluster = row["owner_cluster_id"]

    if cluster is not None:
        return f"cluster:{cluster}"

    return f"poster:{row['poster_key']}"


# ============================================================
# 5. KIEM TRA DO PHU DU LIEU
# ============================================================

def summarize_coverage(
    matched_rows,
    manifest,
    gold,
    weak
):

    reserved_groups = {
        row["split_group"]
        for row in manifest["rows"]
    }

    gold_groups = {
        row["split_group"]
        for row in gold["rows"]
    }

    weak_groups = {
        row["split_group"]
        for row in weak["rows"]
    }

    reserved_posters = {
        row["poster_key"]
        for row in manifest["rows"]
    }

    weak_posters = {
        row["poster_key"]
        for row in weak["rows"]
    }

    matched_groups = {
        group_id(row)
        for row in matched_rows
    }

    matched_posters = {
        row["poster_key"]
        for row in matched_rows
    }

    source_counts = Counter(
        row["source"]
        for row in matched_rows
    )

    reserved_without_gold = (
        reserved_groups - gold_groups
    )

    return {

        "matched_posters": len(
            matched_posters
        ),

        "matched_split_groups": len(
            matched_groups
        ),

        "matched_posters_by_source": dict(
            source_counts
        ),

        "reserved_manual_groups": len(
            reserved_groups
        ),

        "reserved_groups_with_description": len(
            reserved_groups & matched_groups
        ),

        "gold_groups_with_description": len(
            gold_groups & matched_groups
        ),

        "reserved_without_gold_with_description": len(
            reserved_without_gold & matched_groups
        ),

        "weak_candidates": len(
            weak_groups
        ),

        "weak_groups_with_description": len(
            weak_groups & matched_groups
        ),

        "weak_posters_with_description": len(
            weak_posters & matched_posters
        ),

        "reserved_posters_with_description": len(
            reserved_posters & matched_posters
        ),

        "new_groups_with_description": len(
            matched_groups - reserved_groups
        )
    }


# ============================================================
# 6. THUC HIEN AUDIT
# ============================================================

def audit_evidence(
    manifest_path,
    gold_path,
    weak_path
):

    manifest = read_json(manifest_path)
    gold = read_json(gold_path)
    weak = read_json(weak_path)

    if manifest.get("schema_version") != 1:
        raise ValueError("Invalid manifest schema")

    if gold.get("schema_version") != 1:
        raise ValueError("Invalid gold schema")

    if gold.get("batch_id") != manifest.get("batch_id"):
        raise ValueError("Gold/manifest batch mismatch")

    if (
        weak.get("schema_version") != 1
        or weak.get("dataset_type") != "weak_candidates"
    ):
        raise ValueError("Invalid weak dataset")

    sys.path.insert(0, str(BACKEND_DIR))

    try:
        import db
    finally:
        sys.path.pop(0)

    print(
        "Dang kiem tra nguon du lieu RAW...",
        flush=True
    )

    with db.connect() as conn:

        conn.execute(
            "SET TRANSACTION READ ONLY"
        )

        counts = count_tables(conn)

        raw_rows = conn.execute(
            RAW_DESCRIPTION_SQL
        ).fetchall()

        matched_rows = conn.execute(
            MATCHED_DESCRIPTION_SQL
        ).fetchall()

    raw_stats = {
        row["source"]: {
            "unique_listings": row["unique_listings"],

            "listings_with_description":
                row["listings_with_description"],

            "listings_without_description":
                row["listings_without_description"]
        }
        for row in raw_rows
    }

    coverage = summarize_coverage(
        matched_rows,
        manifest,
        gold,
        weak
    )

    if counts["raw.listing_raw"] == 0:

        status = "raw_empty"

    elif coverage["matched_split_groups"] == 0:

        status = "no_matched_description"

    else:

        status = "description_available"

    return {

        "mode": "owner_evidence_audit",

        "status": status,

        "table_counts": counts,

        "raw_description_by_source": raw_stats,

        "description_coverage": coverage,

        "gold_class_counts":
            gold["report"]["class_counts"],

        "automatic_labels_created": 0,

        "database_writes": 0,

        "external_requests": 0,

        "models_trained": 0,

        "note": (
            "Description availability is not "
            "verified role evidence. "
            "No automatic gold labels created."
        )
    }


# ============================================================
# 7. CLI
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description="Audit Owner Score evidence coverage"
    )

    parser.add_argument(
        "--manifest",
        required=True
    )

    parser.add_argument(
        "--gold",
        required=True
    )

    parser.add_argument(
        "--weak",
        required=True
    )

    args = parser.parse_args()

    print("=" * 60)
    print("COMMIT 28 - OWNER EVIDENCE AUDIT")
    print("=" * 60)

    report = audit_evidence(
        args.manifest,
        args.gold,
        args.weak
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