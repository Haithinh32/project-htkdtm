
import json

from data_loader import load_data
from extractor import extract_information
from api_contract import normalize_api_response


FIELDS = (
    "price_vnd",
    "area_m2",
    "property_type",
    "bedrooms"
)

EVALUATION_FIELDS = (
    "property_type",
    "bedrooms"
)


def percentage(value, total):

    return (
        round(100 * value / total, 2)
        if total else None
    )


def evaluate_housing():

    print(
        "Dang doc du lieu PostgreSQL...",
        flush=True
    )

    listings, _, _ = load_data()

    total = len(listings)

    with_title = 0

    raw_counts = dict.fromkeys(
        FIELDS, 0
    )

    api_counts = dict.fromkeys(
        FIELDS, 0
    )

    statistics = {
        field: {
            "reference_available": 0,
            "compared": 0,
            "matched": 0,
            "unmatched": 0
        }
        for field in EVALUATION_FIELDS
    }

    print(
        f"Tong so tin dang: {total}",
        flush=True
    )

    for index, row in enumerate(
        listings, start=1
    ):

        title = (
            row.get("title") or ""
        ).strip()

        if not title:
            continue

        with_title += 1

        raw_result = extract_information(
            title
        )

        api_result = normalize_api_response(
            raw_result
        )

        # Thong ke do bao phu
        for field in FIELDS:

            if raw_result.get(field) is not None:
                raw_counts[field] += 1

            if api_result.get(field) is not None:
                api_counts[field] += 1

        # Doi chieu voi DW
        for field in EVALUATION_FIELDS:

            reference = row.get(field)

            predicted = api_result.get(field)

            stats = statistics[field]

            if reference is not None:

                stats["reference_available"] += 1

                if predicted is not None:

                    stats["compared"] += 1

                    if predicted == reference:

                        stats["matched"] += 1

                    else:

                        stats["unmatched"] += 1

        # Hien thi tien do
        if index % 1000 == 0 or index == total:

            print(
                f"Dang xu ly: {index}/{total}",
                flush=True
            )

    # Tinh ty le khop voi DW
    for stats in statistics.values():

        stats["dw_match_percent"] = percentage(
            stats["matched"],
            stats["compared"]
        )

    return {

        "total_listings": total,

        "listings_with_title": with_title,

        "raw_extracted_counts": raw_counts,

        "raw_coverage_percent": {
            field: percentage(count, with_title)
            for field, count in raw_counts.items()
        },

        "api_extracted_counts": api_counts,

        "api_coverage_percent": {
            field: percentage(count, with_title)
            for field, count in api_counts.items()
        },

        "dw_comparison": statistics,

        "note": (
            "Coverage is not accuracy. "
            "DW match rate is a reference metric, "
            "not ground-truth accuracy or F1."
        )
    }


if __name__ == "__main__":

    print("=" * 60)

    print(
        "COMMIT 11 - DANH GIA LOAI HINH VA PHONG NGU"
    )

    print("=" * 60)

    report = evaluate_housing()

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
