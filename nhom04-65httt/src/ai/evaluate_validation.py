
import argparse
import json
import random
import time

from collections import Counter

from data_loader import load_data

from extraction_pipeline import extract_with_nlp

from gemini_extractor import prepare_request

from evidence_validator import get_verified_evidence


def percentage(count, total):

    return (
        round(100 * count / total, 2)
        if total
        else None
    )


# Danh gia bang chung tren du lieu DW
def evaluate_validation(limit=500):

    print(
        "Dang doc du lieu PostgreSQL...",
        flush=True
    )

    listings, _, raw_count = load_data()

    available = len(listings)

    if 0 < limit < available:

        listings = random.Random(42).sample(
            listings,
            limit
        )

    total = len(listings)

    successful = 0

    eligible_listings = 0

    verified_listings = 0

    rejected_listings = 0

    partially_verified_listings = 0

    errors = 0

    eligible_fields = Counter()

    verified_fields = Counter()

    rejected_fields = Counter()

    start = time.perf_counter()

    print(
        f"So tin duoc chon: {total}/{available}",
        flush=True
    )

    for index, row in enumerate(
        listings,
        start=1
    ):

        title = (
            row.get("title") or ""
        ).strip()

        try:

            result = extract_with_nlp(
                title
            )

            payload = prepare_request(
                title,
                result
            )

            fields = payload[
                "missing_fields"
            ]

            # Thong ke cuc bo truoc
            # de tranh dem trung neu co loi
            accepted = []
            rejected = []

            for field in fields:

                verified = get_verified_evidence(
                    title,
                    field
                )

                allowed = payload[
                    "evidence"
                ].get(field, [])

                valid = any(
                    evidence in verified
                    for evidence in allowed
                )

                if valid:

                    accepted.append(field)

                else:

                    rejected.append(field)

            successful += 1

            if fields:

                eligible_listings += 1

                eligible_fields.update(
                    fields
                )

                verified_fields.update(
                    accepted
                )

                rejected_fields.update(
                    rejected
                )

                if accepted:

                    verified_listings += 1

                    if rejected:

                        partially_verified_listings += 1

                else:

                    rejected_listings += 1

        except Exception as error:

            errors += 1

            # Khong ghi du lieu ca nhan vao log
            print(
                f"Loi ban ghi {index}: "
                f"{type(error).__name__}",
                flush=True
            )

        if index % 500 == 0 or index == total:

            elapsed = (
                time.perf_counter() - start
            )

            print(
                f"Dang xu ly: {index}/{total}"
                f" | {elapsed:.2f}s",
                flush=True
            )

    elapsed = (
        time.perf_counter() - start
    )

    return {

        "mode": "offline_evidence_validation",

        "available_listings":
            available,

        "evaluated_listings":
            total,

        "successful_listings":
            successful,

        "raw_listings":
            raw_count,

        "eligible_listings_before_validation":
            eligible_listings,

        "verified_listings":
            verified_listings,

        "fully_rejected_listings":
            rejected_listings,

        "partially_verified_listings":
            partially_verified_listings,

        "verified_listing_percent":
            percentage(
                verified_listings,
                eligible_listings
            ),

        "verified_percent_of_total":
            percentage(
                verified_listings,
                total
            ),

        "eligible_fields_before_validation":
            dict(eligible_fields),

        "verified_fields":
            dict(verified_fields),

        "rejected_fields":
            dict(rejected_fields),

        "total_eligible_fields":
            sum(eligible_fields.values()),

        "total_verified_fields":
            sum(verified_fields.values()),

        "total_rejected_fields":
            sum(rejected_fields.values()),

        "gemini_calls":
            0,

        "external_requests":
            0,

        "processing_errors":
            errors,

        "elapsed_seconds":
            round(elapsed, 2),

        "note": (
            "Offline evidence validation only. "
            "Verified means accepted by local rules, "
            "not confirmed by ground truth. "
            "No Gemini responses were generated."
        )
    }


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Evaluate evidence validation"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=500
    )

    args = parser.parse_args()

    if args.limit < 0:

        parser.error(
            "--limit must be >= 0"
        )

    print("=" * 60)

    print(
        "COMMIT 14 - EVIDENCE VALIDATION"
    )

    print("=" * 60)

    report = evaluate_validation(
        limit=args.limit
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
