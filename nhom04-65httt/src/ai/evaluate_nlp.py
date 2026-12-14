
import argparse
import json
import random
import time

from collections import Counter

from importlib.metadata import version

from data_loader import load_data

from extraction_pipeline import extract_with_nlp


FIELDS = (
    "price_vnd",
    "area_m2",
    "property_type",
    "bedrooms",
    "owner_name",
    "address"
)


def percentage(count, total):

    return (
        round(100 * count / total, 2)
        if total else None
    )


# Danh gia NLP tren du lieu thuc te
def evaluate_nlp(limit=500):

    print(
        "Dang doc du lieu PostgreSQL...",
        flush=True
    )

    listings, _, raw_count = load_data()

    available = len(listings)

    # Lay mau co the tai lap
    if limit > 0 and limit < available:

        listings = random.Random(42).sample(
            listings,
            limit
        )

    total = len(listings)

    print(
        f"So tin duoc chon: {total}/{available}",
        flush=True
    )

    counts = dict.fromkeys(
        FIELDS, 0
    )

    sources = Counter()

    person_detected = 0

    location_detected = 0

    tokens = 0

    errors = 0

    successful = 0

    start_time = time.perf_counter()

    for index, row in enumerate(
        listings,
        start=1
    ):

        sources[row["source"]] += 1

        title = (
            row.get("title") or ""
        ).strip()

        try:

            result = extract_with_nlp(
                title
            )

            successful += 1

            for field in FIELDS:

                if result.get(field) is not None:

                    counts[field] += 1

            if result["person_candidates"]:

                person_detected += 1

            if result["location_candidates"]:

                location_detected += 1

            tokens += result["token_count"]

        except Exception as error:

            errors += 1

            # Chi in loai loi, khong in
            # noi dung tin dang hoac du lieu ca nhan
            print(
                f"Loi tai ban ghi {index}: "
                f"{type(error).__name__}",
                flush=True
            )

            # Dung som neu module lien tuc loi
            if errors >= 5 and successful == 0:

                raise RuntimeError(
                    "NLP failed repeatedly."
                ) from error

        if index % 100 == 0 or index == total:

            elapsed = (
                time.perf_counter() - start_time
            )

            print(
                f"Dang xu ly: {index}/{total} "
                f"| {elapsed:.2f}s",
                flush=True
            )

    elapsed = (
        time.perf_counter() - start_time
    )

    return {

        "underthesea_version":
            version("underthesea"),

        "available_listings":
            available,

        "evaluated_listings":
            total,

        "successful_listings":
            successful,

        "raw_listings":
            raw_count,

        "listings_by_source":
            dict(sources),

        "extracted_counts":
            counts,

        "coverage_percent": {
            field: percentage(count, total)
            for field, count in counts.items()
        },

        "person_entity_detected_listings":
            person_detected,

        "location_entity_detected_listings":
            location_detected,

        "person_entity_coverage_percent":
            percentage(person_detected, total),

        "location_entity_coverage_percent":
            percentage(location_detected, total),

        "total_tokens":
            tokens,

        "processing_errors":
            errors,

        "elapsed_seconds":
            round(elapsed, 2),

        "gemini_calls":
            0,

        "note": (
            "Evaluation uses listing titles only. "
            "NER entities are candidates. "
            "Coverage is not accuracy or F1."
        )
    }


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Evaluate Regex and Underthesea"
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

    print("COMMIT 12 - DANH GIA UNDERTHESEA")

    print("=" * 60)

    report = evaluate_nlp(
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
