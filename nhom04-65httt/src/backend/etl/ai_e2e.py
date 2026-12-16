
"""Commit 23 - End-to-end AI, ETL and PostgreSQL integration.

Uses an isolated PostgreSQL test database.

Runs the actual ETL pipeline with synthetic raw records.
All database changes are rolled back.
Never connect this script to the production database.

Run from src/backend:
    python -m etl.ai_e2e
"""

import hashlib
import json
import os
import time

from contextlib import contextmanager
from decimal import Decimal
from unittest.mock import patch

import httpx
import psycopg

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from etl import load
from etl.ai_client import AIClient


# ============================================================
# 1. SAFE TEST CONFIGURATION
# ============================================================

DB_HOST = "127.0.0.1"
DB_PORT = 55432
DB_NAME = "htkdtm_ai_e2e"
DB_USER = "ai_e2e"

API_URL = "http://127.0.0.1:8001"

TABLES = (
    "raw.listing_raw",
    "raw.listing_seen",
    "dw.dim_poster",
    "dw.dim_model",
    "dw.fact_listing",
    "dw.fact_owner_score",
    "dw.dim_location",
    "dw.dim_time",
    "ops.etl_watermark",
    "ops.quality_log",
    "ops.contact"
)


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


# ============================================================
# 2. CONNECT TO THE ISOLATED TEST DATABASE
# ============================================================

def connect_test_database():

    password = os.getenv("AI_E2E_PASSWORD")

    require(
        bool(password),
        "AI_E2E_PASSWORD is missing"
    )

    return psycopg.connect(

        host=DB_HOST,

        port=DB_PORT,

        dbname=DB_NAME,

        user=DB_USER,

        password=password,

        connect_timeout=5,

        row_factory=dict_row
    )


def verify_database_identity(conn):

    identity = conn.execute(
        """
        SELECT current_database() AS database,
               current_user AS username
        """
    ).fetchone()

    require(
        identity["database"] == DB_NAME
        and identity["username"] == DB_USER,
        "Refusing to run outside the test database"
    )


def table_counts(conn):

    return {

        table: conn.execute(
            f"SELECT COUNT(*) AS n FROM {table}"
        ).fetchone()["n"]

        for table in TABLES
    }


def verify_empty_database(counts):

    # dim_time is pre-populated by the schema.

    for table in TABLES:

        if table == "dw.dim_time":
            continue

        require(
            counts[table] == 0,
            f"Test database is not empty: {table}"
        )


# ============================================================
# 3. CHECK THE REAL AI SERVICE
# ============================================================

def check_api_health():

    with httpx.Client(timeout=10) as client:

        response = client.get(
            f"{API_URL}/health"
        )

        response.raise_for_status()

        health = response.json()

    require(
        health.get("status") == "ok",
        "AI Service is unavailable"
    )

    require(
        health.get("service") == "htkdtm-ai",
        "Unexpected AI Service"
    )

    require(
        health.get("score_mode") in ("baseline", "logistic_regression"),
        "Unsupported score mode"
    )

    require(
        health.get("extraction_mode")
        == "M3_verified_local",
        "Unexpected extraction pipeline"
    )

    require(
        health.get("trained_model_loaded") == (health["score_mode"] == "logistic_regression"),
        "Unexpected deployed ML artifact"
    )

    require(
        health.get("gemini_enabled") is False,
        "External Gemini must remain disabled"
    )

    return health


# ============================================================
# 4. BUILD SYNTHETIC RAW RECORDS
# ============================================================

def make_raw_records():

    common = {

        "body": (
            "Diện tích 25m2, "
            "giá 3tr5/tháng, 1 phòng ngủ."
        ),

        "price": None,

        "price_string": None,

        "size": 25,

        "category": 1050,

        "region_name": "Hà Nội",

        "area_name": "Quận Cầu Giấy",

        "company_ad": False
    }

    return [

        (
            "ai-e2e-listing-01",

            {
                **common,

                "subject":
                    "Chính chủ cho thuê phòng trọ",

                "account_id": 900001
            }
        ),

        (
            "ai-e2e-listing-02",

            {
                **common,

                "subject":
                    "Cho thuê phòng đẹp 25m2",

                "account_id": 900002
            }
        )
    ]


# ============================================================
# 5. INSERT SYNTHETIC RAW DATA
# ============================================================

def insert_raw_records(conn):

    records = make_raw_records()

    for source_id, payload in records:

        serialized = json.dumps(

            payload,

            sort_keys=True,

            ensure_ascii=False
        )

        payload_hash = hashlib.sha256(

            serialized.encode("utf-8")

        ).hexdigest()

        conn.execute(
            """
            INSERT INTO raw.listing_raw (
                source,
                source_id,
                payload,
                payload_hash
            )
            VALUES (%s, %s, %s, %s)
            """,
            (
                "chotot",
                source_id,
                Jsonb(payload),
                payload_hash
            )
        )

        conn.execute(
            """
            INSERT INTO raw.listing_seen (
                source,
                source_id
            )
            VALUES (%s, %s)
            """,
            (
                "chotot",
                source_id
            )
        )

    return len(records)


# ============================================================
# 6. VERIFY ETL EXTRACTION AND DW LISTINGS
# ============================================================

def verify_listings(conn):

    rows = conn.execute(
        """
        SELECT
            f.source_listing_id,
            f.price_vnd,
            f.area_m2,
            f.property_type_key,
            f.bedrooms,
            f.price_per_m2,
            p.poster_group,
            p.n_listings,
            p.n_property_types
        FROM dw.fact_listing f
        JOIN dw.dim_poster p
            ON p.poster_key = f.poster_key
        ORDER BY f.source_listing_id
        """
    ).fetchall()

    require(
        len(rows) == 2,
        "Expected exactly two DW listings"
    )

    results = []

    for row in rows:

        require(
            row["price_vnd"] == 3500000,
            "AI failed to recover the missing rental price"
        )

        require(
            row["area_m2"] == Decimal("25.00"),
            "Incorrect listing area"
        )

        require(
            row["property_type_key"] == 4,
            "Incorrect property type"
        )

        require(
            row["bedrooms"] == 1,
            "Incorrect bedroom count"
        )

        require(
            row["price_per_m2"] == Decimal("140000.00"),
            "Incorrect price per square meter"
        )

        require(
            row["n_listings"] == 1,
            "Incorrect behavioral listing count"
        )

        require(
            row["n_property_types"] == 1,
            "Incorrect behavioral property type count"
        )

        results.append({

            "source_listing_id":
                row["source_listing_id"],

            "price_vnd":
                row["price_vnd"],

            "area_m2":
                float(row["area_m2"]),

            "property_type_key":
                row["property_type_key"],

            "bedrooms":
                row["bedrooms"],

            "price_per_m2":
                float(row["price_per_m2"]),

            "poster_group":
                row["poster_group"],

            "n_listings":
                row["n_listings"]
        })

    return results


# ============================================================
# 7. VERIFY OWNER SCORE AND MODEL METADATA
# ============================================================

def verify_owner_scores(conn, health):

    rows = conn.execute(
        """
        SELECT
            p.source_poster_id,
            p.poster_group,
            s.owner_score,
            s.predicted_group,
            s.true_group,
            s.reasons,
            m.name AS model_name,
            m.version AS model_version
        FROM dw.fact_owner_score s
        JOIN dw.dim_poster p
            ON p.poster_key = s.poster_key
        JOIN dw.dim_model m
            ON m.model_key = s.model_key
        """
    ).fetchall()

    if health["score_mode"] == "logistic_regression":
        require(len(rows) == 2 and {r["source_poster_id"] for r in rows} == {"900001", "900002"},
                "Expected one LR score per test poster")
        for row in rows:
            require(row["model_name"] == "owner_score" and row["model_version"] == health["model_version"],
                    "Incorrect deployed model metadata")
            require(row["predicted_group"] == row["poster_group"] and row["true_group"] is None,
                    "Invalid LR group or ground truth")
            require(0 <= row["owner_score"] <= 100, "Invalid owner score")
        return {"posters_classified": len(rows), "model_name": rows[0]["model_name"],
                "model_version": rows[0]["model_version"],
                "scores": [float(r["owner_score"]) for r in rows]}

    require(
        len(rows) == 1,
        "Expected exactly one classified poster"
    )

    row = rows[0]

    require(
        row["source_poster_id"] == "900001",
        "Incorrect scored poster"
    )

    require(
        row["owner_score"] == Decimal("90.00"),
        "Incorrect baseline Owner Score"
    )

    require(
        row["predicted_group"] == "chinh_chu"
        and row["poster_group"] == "chinh_chu",
        "Incorrect classified poster group"
    )

    require(
        row["true_group"] is None,
        "Prediction must not become manual ground truth"
    )

    require(
        row["model_name"] == "keyword_baseline"
        and row["model_version"] == "owner_score_baseline@0.1",
        "Incorrect model metadata"
    )

    require(
        isinstance(row["reasons"], list)
        and bool(row["reasons"]),
        "Missing prediction reasons"
    )

    unknown = conn.execute(
        """
        SELECT poster_group
        FROM dw.dim_poster
        WHERE source_poster_id = %s
        """,
        ("900002",)
    ).fetchone()

    require(
        unknown is not None
        and unknown["poster_group"] == "chua_xac_dinh",
        "Unclassified poster was incorrectly updated"
    )

    return {

        "posters_total": 2,

        "posters_classified": 1,

        "posters_abstained": 1,

        "owner_score": float(row["owner_score"]),

        "predicted_group": row["predicted_group"],

        "true_group": row["true_group"],

        "model_name": row["model_name"],

        "model_version": row["model_version"],

        "reasons": row["reasons"],

        "unknown_poster_group": unknown["poster_group"]
    }


# ============================================================
# 8. VERIFY ETL WATERMARK AND QUALITY LOG
# ============================================================

def verify_etl_metadata(conn):

    maximum = conn.execute(
        """
        SELECT MAX(raw_id) AS raw_id
        FROM raw.listing_raw
        WHERE source = 'chotot'
        """
    ).fetchone()["raw_id"]

    watermark = conn.execute(
        """
        SELECT last_raw_id
        FROM ops.etl_watermark
        WHERE source = 'chotot'
        """
    ).fetchone()

    require(
        watermark is not None
        and watermark["last_raw_id"] == maximum,
        "ETL watermark was not updated correctly"
    )

    quality = conn.execute(
        """
        SELECT n_total, n_missing
        FROM ops.quality_log
        WHERE source = 'chotot'
          AND field_name = 'price_vnd'
        ORDER BY id DESC
        LIMIT 1
        """
    ).fetchone()

    require(
        quality is not None
        and quality["n_total"] == 2
        and quality["n_missing"] == 0,
        "Incorrect price quality statistics"
    )

    return {

        "max_raw_id": maximum,

        "watermark": watermark["last_raw_id"],

        "price_records_total": quality["n_total"],

        "price_records_missing": quality["n_missing"]
    }


# ============================================================
# 9. RUN THE ACTUAL ETL PIPELINE
# ============================================================

def execute_etl(conn, client):

    # Replace only the connection context in the test.
    #
    # The actual transformation, AIClient, Loader,
    # post-load processing and SQL remain unchanged.
    #
    # The outer test owns the transaction and rollback.

    @contextmanager
    def borrowed_connection(*args, **kwargs):

        yield conn

    with patch.object(
        load.db,
        "connect",
        borrowed_connection
    ):

        return load.run(
            full=False,
            ai=client
        )


# ============================================================
# 10. END-TO-END TEST
# ============================================================

def run_e2e():

    start = time.perf_counter()

    health = check_api_health()

    client = AIClient(
        base_url=API_URL
    )

    conn = None

    try:

        conn = connect_test_database()

        verify_database_identity(conn)

        before = table_counts(conn)

        verify_empty_database(before)

        # All synthetic operations remain inside
        # one uncommitted transaction.

        raw_inserted = insert_raw_records(conn)

        first_run = execute_etl(
            conn,
            client
        )

        require(
            first_run["loaded"] == 2,
            "Expected two loaded listings"
        )

        require(
            first_run["rejected"] == 0,
            "Unexpected rejected listings"
        )

        require(
            first_run["ai_extracted"] == 2,
            "Expected two AI extraction requests"
        )

        require(
            first_run["scored"] == (2 if health["trained_model_loaded"] else 1),
            "Unexpected scored poster count"
        )

        require(
            first_run["ai_failures"] == 0,
            "Unexpected live API failures"
        )

        listings = verify_listings(conn)

        scores = verify_owner_scores(conn, health)

        metadata = verify_etl_metadata(conn)

        first_counts = table_counts(conn)

        require(
            first_counts["dw.dim_poster"] == 2,
            "Incorrect number of posters"
        )

        require(
            first_counts["dw.dim_model"] == 1,
            "Incorrect number of registered models"
        )

        require(
            first_counts["ops.contact"] == 0,
            "Synthetic test must not store phone contacts"
        )

        # Run ETL again without new raw records.
        # Verify incremental behavior.

        second_run = execute_etl(
            conn,
            client
        )

        for field in (
            "loaded",
            "rejected",
            "ai_extracted",
            "scored",
            "ai_failures"
        ):

            require(
                second_run[field] == 0,
                f"Unexpected second-run value: {field}"
            )

        during = table_counts(conn)

        stable_tables = (

            "raw.listing_raw",

            "raw.listing_seen",

            "dw.dim_poster",

            "dw.dim_model",

            "dw.fact_listing",

            "dw.fact_owner_score"
        )

        for table in stable_tables:

            require(
                during[table] == first_counts[table],
                f"Unexpected duplicate records: {table}"
            )

    finally:

        # Roll back even if the test raises an error.

        if conn is not None:

            try:
                conn.rollback()
            finally:
                conn.close()

        if client._client is not None:

            client._client.close()

    # Verify rollback with an independent connection.

    verification = connect_test_database()

    try:

        verify_database_identity(verification)

        after = table_counts(verification)

    finally:

        verification.close()

    require(
        before == after,
        "Rollback verification failed"
    )

    return {

        "mode": "isolated_postgresql_e2e",

        "status": "PASS",

        "api_health": health,

        "raw_records_inserted": raw_inserted,

        "first_etl_run": first_run,

        "second_etl_run": second_run,

        "listing_results": listings,

        "owner_score_results": scores,

        "etl_metadata": metadata,

        "database_counts_before": before,

        "database_counts_during": during,

        "database_counts_after_rollback": after,

        "rollback_verified": True,

        "persistent_test_rows": 0,

        "elapsed_seconds": round(
            time.perf_counter() - start,
            4
        ),

        "note": (
            "Synthetic data and a real isolated PostgreSQL. "
            "The ETL connection context was replaced "
            "to keep all operations in one transaction. "
            "Production database was not used."
        )
    }


# ============================================================
# 11. COMMAND LINE
# ============================================================

def main():

    print("=" * 60)
    print("COMMIT 23 - END-TO-END INTEGRATION")
    print("=" * 60)

    try:

        report = run_e2e()

    except Exception as error:

        print(
            json.dumps(
                {
                    "status": "FAIL",
                    "error": type(error).__name__,
                    "message": str(error)
                },
                ensure_ascii=False,
                indent=4
            )
        )

        raise SystemExit(1) from None

    print(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=4
        )
    )


if __name__ == "__main__":

    main()
