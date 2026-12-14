
import argparse
import json
import random
import time

from collections import Counter

from data_loader import load_data

from extraction_pipeline import extract_with_nlp

from gemini_extractor import (
    get_missing_fields,
    prepare_request
)


def percentage(count, total):

    return (
        round(100 * count / total, 2)
        if total
        else None
    )


def evaluate_gemini(limit=500):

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

    complete_listings = 0

    incomplete_listings = 0

    eligible_listings = 0

    no_evidence_listings = 0

    missing_counts = Counter()

    eligible_counts = Counter()

    errors = 0

    successful = 0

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

            # Tang 1 va tang 2
            result = extract_with_nlp(
                title
            )

            missing = get_missing_fields(
                result
            )

            successful += 1

            if not missing:

                complete_listings += 1

            else:

                incomplete_listings += 1

                missing_counts.update(
                    missing
                )

                # Chi chuan bi payload noi bo
                # Khong gui den dich vu ngoai
                payload = prepare_request(
                    title,
                    result
                )

                fields = payload[
                    "missing_fields"
                ]

                if fields:

                    eligible_listings += 1

                    eligible_counts.update(
                        fields
                    )

                else:

                    no_evidence_listings += 1

        except Exception as error:

            errors += 1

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

        "mode": "dry_run",

        "available_listings":
            available,

        "evaluated_listings":
            total,

        "successful_listings":
            successful,

        "raw_listings":
            raw_count,

        "complete_listings":
            complete_listings,

        "complete_percent":
            percentage(
                complete_listings,
                total
            ),

        "incomplete_listings":
            incomplete_listings,

        "incomplete_percent":
            percentage(
                incomplete_listings,
                total
            ),

        "fallback_eligible_listings":
            eligible_listings,

        "fallback_eligible_percent":
            percentage(
                eligible_listings,
                total
            ),

        "no_evidence_listings":
            no_evidence_listings,

        "missing_fields":
            dict(missing_counts),

        "eligible_fields":
            dict(eligible_counts),

        "gemini_calls":
            0,

        "external_requests":
            0,

        "processing_errors":
            errors,

        "elapsed_seconds":
            round(elapsed, 2),

        "note": (
            "Dry run only. "
            "No external API calls. "
            "Eligibility is not measured "
            "Gemini accuracy or actual call rate."
        )
    }


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Evaluate fallback eligibility"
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

    print("COMMIT 13 - GEMINI DRY RUN")

    print("=" * 60)

    report = evaluate_gemini(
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
