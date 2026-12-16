
"""Commit 22 - HTTP integration smoke tests for ETL and AI Service.

Run from src/backend:
    python -m etl.ai_smoke

Uses the real AIClient and live AI HTTP endpoints.

Database operations are simulated using a recording connection.
No PostgreSQL connection or persistent database writes.
"""

import argparse
import json
import time

import httpx

from etl.ai_client import AIClient
from etl.transform import ListingRecord


# ============================================================
# 1. ASSERTION HELPER
# ============================================================

def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def close_client(client):
    # AIClient does not currently expose a public close method.
    if client._client is not None:
        client._client.close()


# ============================================================
# 2. SYNTHETIC LISTING
# ============================================================

def make_listing(**overrides):

    values = {
        "source": "phongtro123",
        "source_id": "ai-smoke-synthetic",
        "title": "Chính chủ cho thuê phòng trọ",
        "description": (
            "Diện tích 25m2, "
            "giá 3tr5/tháng, 1 phòng ngủ."
        )
    }

    values.update(overrides)

    return ListingRecord(**values)


# ============================================================
# 3. SIMULATED DATABASE CONNECTION
# ============================================================

class FakeCursor:

    def __init__(self, rows=None):
        self.rows = rows or []
        self.rowcount = len(self.rows)

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


class RecordingConnection:

    def __init__(self):
        self.writes = []
        self.select_calls = 0

        self.rows = [
            {
                "poster_key": 12,
                "source": "chotot",
                "n_listings": 1,
                "n_locations": 1,
                "n_property_types": 1,
                "source_active_ads": None,
                "is_company_ad": False,
                "titles": [
                    "Chính chủ cho thuê phòng"
                ]
            },
            {
                "poster_key": 13,
                "source": "phongtro123",
                "n_listings": 1,
                "n_locations": 1,
                "n_property_types": 1,
                "source_active_ads": None,
                "is_company_ad": None,
                "titles": [
                    "Cho thuê phòng đẹp 25m2"
                ]
            }
        ]

    def execute(self, sql, params=None):

        query = " ".join(sql.lower().split())

        if query.startswith("select p.poster_key"):

            self.select_calls += 1

            require(
                params["keys"] == [12, 13],
                "Unexpected poster keys"
            )

            require(
                params["k"] == 5,
                "Unexpected maximum title count"
            )

            return FakeCursor(self.rows)

        if query.startswith("insert into dw.dim_model"):

            self.writes.append(
                ("dim_model", params)
            )

            return FakeCursor([
                {"model_key": 1}
            ])

        if query.startswith("insert into dw.fact_owner_score"):

            self.writes.append(
                ("fact_owner_score", params)
            )

            return FakeCursor()

        if query.startswith("update dw.dim_poster"):

            self.writes.append(
                ("dim_poster", params)
            )

            return FakeCursor()

        raise RuntimeError(
            "Unexpected SQL statement"
        )


# ============================================================
# 4. TEST REAL HTTP EXTRACTION
# ============================================================

def test_fill_missing(client):

    record = make_listing()

    processed = client.fill_missing(record)

    require(processed, "Extraction request failed")

    require(
        record.price_vnd == 3500000,
        "Incorrect extracted price"
    )

    require(
        record.area_m2 == 25.0,
        "Incorrect extracted area"
    )

    require(
        record.property_type_key == 4,
        "Incorrect property type mapping"
    )

    require(
        record.bedrooms == 1,
        "Incorrect bedroom count"
    )

    require(
        record.price_per_m2 == 140000.0,
        "Incorrect price per square meter"
    )

    return {
        "price_vnd": record.price_vnd,
        "area_m2": record.area_m2,
        "property_type_key": record.property_type_key,
        "bedrooms": record.bedrooms,
        "price_per_m2": record.price_per_m2
    }


# ============================================================
# 5. PRESERVE EXISTING ETL VALUES
# ============================================================

def test_preserve_existing(client):

    record = make_listing(
        price_vnd=4000000,
        property_type_key=2,
        bedrooms=2
    )

    require(
        client.fill_missing(record),
        "Extraction request failed"
    )

    require(
        record.price_vnd == 4000000,
        "Existing price was overwritten"
    )

    require(
        record.property_type_key == 2,
        "Existing property type was overwritten"
    )

    require(
        record.bedrooms == 2,
        "Existing bedroom count was overwritten"
    )

    require(
        record.area_m2 == 25.0,
        "Missing area was not filled"
    )

    require(
        record.price_per_m2 == 160000.0,
        "Incorrect recalculated unit price"
    )

    return {
        "existing_price_preserved": True,
        "existing_property_type_preserved": True,
        "existing_bedrooms_preserved": True,
        "missing_area_filled": True
    }


# ============================================================
# 6. SKIP COMPLETE LISTING
# ============================================================

def test_complete_listing(client):

    record = make_listing(
        price_vnd=4000000,
        area_m2=30.0,
        property_type_key=2,
        bedrooms=1
    )

    require(
        client.fill_missing(record) is False,
        "Complete listing should skip extraction"
    )

    require(
        record.price_vnd == 4000000
        and record.area_m2 == 30.0
        and record.property_type_key == 2
        and record.bedrooms == 1,
        "Complete listing was modified"
    )

    return {
        "complete_listing_skipped": True
    }


# ============================================================
# 7. SCORE POSTERS THROUGH REAL HTTP
# ============================================================

def test_score_posters(client):

    connection = RecordingConnection()

    scored = client.score_posters(
        connection,
        [12, 13]
    )

    require(
        connection.select_calls == 1,
        "Unexpected number of SELECT statements"
    )

    health = client._client.get("/health")
    health.raise_for_status()
    metadata = health.json()
    lr = metadata["score_mode"] == "logistic_regression"
    expected = ("owner_score", metadata["model_version"]) if lr else (
        "keyword_baseline", "owner_score_baseline@0.1"
    )
    require(scored == (2 if lr else 1), "Unexpected classified count")
    # owner_decision refreshes all scored posters in one statement.
    require(len(connection.writes) == 2 * scored + 1, "Unexpected number of writes")
    poster = connection.writes[-1]
    require(poster == ("dim_poster", {"keys": [r["poster_key"] for r in connection.rows[:scored]]}),
            "Incorrect batch group refresh")
    for i in range(scored):
        model, fact = connection.writes[2 * i:2 * i + 2]
        require(model == ("dim_model", expected), "Incorrect model metadata")
        require(fact[0] == "fact_owner_score", "Missing score fact")
        key, model_key, score, group, reasons = fact[1]
        require(key == 12 + i and model_key == 1, "Incorrect poster or model")
        require(0 <= score <= 100, "Invalid score")
        if not lr:
            require(score == 90 and group == "chinh_chu", "Incorrect baseline")
        parsed = json.loads(reasons)
        require(isinstance(parsed, list) and parsed, "Missing prediction reasons")


    return {
        "posters_requested": 2,
        "posters_classified": scored,
        "posters_abstained": 2 - scored,
        "simulated_database_writes": len(connection.writes),
        "actual_database_writes": 0
    }


# ============================================================
# 8. AI DISABLED
# ============================================================

def test_disabled_ai():

    client = AIClient(base_url="")

    record = make_listing()

    connection = RecordingConnection()

    require(
        client.enabled is False,
        "AI must be disabled"
    )

    require(
        client.fill_missing(record) is False,
        "Disabled AI should skip extraction"
    )

    require(
        client.score_posters(connection, [12, 13]) == 0,
        "Disabled AI should skip scoring"
    )

    require(
        record.price_vnd is None,
        "Disabled AI modified the listing"
    )

    require(
        not connection.writes
        and connection.select_calls == 0,
        "Disabled AI accessed the database"
    )

    return {
        "ai_enabled": False,
        "extraction_skipped": True,
        "scoring_skipped": True
    }


# ============================================================
# 9. API FAILURE FALLBACK
# ============================================================

def test_api_failure():

    def unavailable(request):
        return httpx.Response(
            503,
            json={"detail": "Service unavailable"}
        )

    client = AIClient(
        base_url="http://synthetic-test.invalid",
        transport=httpx.MockTransport(unavailable)
    )

    try:

        record = make_listing()

        connection = RecordingConnection()

        require(
            client.fill_missing(record) is False,
            "Failed API should skip extraction"
        )

        require(
            record.price_vnd is None,
            "Failed API modified the listing"
        )

        require(
            client.score_posters(connection, [12, 13]) == 0,
            "Failed API should not score posters"
        )

        require(
            not connection.writes,
            "Failed API attempted database writes"
        )

        require(
            client.failures == 3,
            "Incorrect API failure count"
        )

        return {
            "simulated_http_status": 503,
            "api_failures": client.failures,
            "simulated_database_writes": 0,
            "etl_continues": True
        }

    finally:

        close_client(client)


# ============================================================
# 10. RUN ALL SMOKE TESTS
# ============================================================

def run_smoke(base_url=None):

    start = time.perf_counter()

    client = AIClient(base_url=base_url)

    require(
        client.enabled,
        "AI_API_URL is empty. Enable AI before running smoke tests."
    )

    tests = [
        (
            "fill_missing",
            lambda: test_fill_missing(client)
        ),
        (
            "preserve_existing",
            lambda: test_preserve_existing(client)
        ),
        (
            "complete_listing",
            lambda: test_complete_listing(client)
        ),
        (
            "score_posters",
            lambda: test_score_posters(client)
        ),
        (
            "disabled_ai",
            test_disabled_ai
        ),
        (
            "api_failure",
            test_api_failure
        )
    ]

    results = {}

    try:

        for name, test in tests:

            try:

                details = test()

                results[name] = {
                    "status": "PASS",
                    "details": details
                }

            except Exception as error:

                results[name] = {
                    "status": "FAIL",
                    "error": type(error).__name__,
                    "message": str(error)
                }

        passed = sum(
            item["status"] == "PASS"
            for item in results.values()
        )

        return {
            "mode": "etl_ai_http_smoke",
            "tests_total": len(tests),
            "tests_passed": passed,
            "tests_failed": len(tests) - passed,
            "live_api_failures": client.failures,
            "actual_database_writes": 0,
            "external_gemini_calls": 0,
            "results": results,
            "elapsed_seconds": round(
                time.perf_counter() - start,
                4
            ),
            "note": (
                "Live HTTP integration with synthetic data. "
                "SQL operations are simulated. "
                "No real PostgreSQL writes."
            )
        }

    finally:

        close_client(client)


# ============================================================
# 11. COMMAND LINE
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description="Smoke-test ETL and AI HTTP integration"
    )

    parser.add_argument(
        "--url",
        default=None,
        help="Override AI_API_URL for this test"
    )

    args = parser.parse_args()

    print("=" * 60)
    print("COMMIT 22 - ETL AI INTEGRATION")
    print("=" * 60)

    try:

        report = run_smoke(args.url)

    except RuntimeError as error:

        raise SystemExit(
            f"SMOKE TEST BLOCKED: {error}"
        ) from None

    print(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=4
        )
    )

    raise SystemExit(
        0 if report["tests_failed"] == 0 else 1
    )


if __name__ == "__main__":
    main()
