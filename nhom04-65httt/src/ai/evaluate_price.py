
import json

from data_loader import load_data
from extractor import extract_information


# Commit 09 - Danh gia kha nang boc tach gia thue
def evaluate_price():

    print("Dang doc du lieu tu PostgreSQL...", flush=True)

    listings, _, _ = load_data()

    total = len(listings)

    extracted = 0
    matched = 0
    compared = 0
    ranges = 0

    print(f"Tong so tin dang: {total}", flush=True)

    for index, row in enumerate(listings, start=1):

        title = row.get("title") or ""

        result = extract_information(title)

        price = result["price_vnd"]

        reference = row.get("price_vnd")

        # Dem so khoang gia hop le
        if (
            result["price_min_vnd"] is not None
            and result["price_max_vnd"] is not None
        ):
            ranges += 1

        # Doi chieu gia co dinh voi DW
        if price is not None:

            extracted += 1

            if reference is not None:

                compared += 1

                if price == reference:

                    matched += 1

        # Hien thi tien do
        if index % 1000 == 0 or index == total:

            print(
                f"Dang xu ly: {index}/{total}",
                flush=True
            )

    # Tinh ty le boc tach
    coverage = (
        round(100 * extracted / total, 2)
        if total else None
    )

    # Tinh ty le khop voi DW
    match_rate = (
        round(100 * matched / compared, 2)
        if compared else None
    )

    return {
        "total_listings": total,
        "fixed_prices_extracted": extracted,
        "price_ranges_extracted": ranges,
        "prices_compared": compared,
        "matched_prices": matched,
        "unmatched_prices": compared - matched,
        "price_coverage_percent": coverage,
        "dw_match_percent": match_rate,
        "note": (
            "DW match rate is a reference metric, "
            "not ground-truth accuracy or F1."
        )
    }


# Chay chuong trinh
if __name__ == "__main__":

    print("=" * 50)
    print("COMMIT 09 - DANH GIA REGEX GIA THUE")
    print("=" * 50)

    report = evaluate_price()

    print("=" * 50)
    print("KET QUA DANH GIA")
    print("=" * 50)

    print(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=4
        )
    )
