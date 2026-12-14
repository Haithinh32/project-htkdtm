
import json
import sys
from collections import Counter
from pathlib import Path


# Duong dan den module backend
BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"


# Truy van du lieu tin dang
LISTINGS_SQL = """
SELECT
    f.listing_key,
    s.code AS source,
    f.title,
    f.price_vnd,
    f.area_m2,
    f.bedrooms,
    t.code AS property_type
FROM dw.fact_listing f
JOIN dw.dim_source s
    ON s.source_key = f.source_key
LEFT JOIN dw.dim_property_type t
    ON t.property_type_key = f.property_type_key
ORDER BY f.listing_key
"""


# Truy van du lieu nguoi dang
POSTERS_SQL = """
SELECT
    p.poster_key,
    p.owner_cluster_id,
    s.code AS source,
    p.n_listings,
    p.n_locations,
    p.n_property_types,
    p.source_active_ads,
    p.is_company_ad,
    p.poster_group
FROM dw.dim_poster p
LEFT JOIN dw.dim_source s
    ON s.source_key = p.source_key
ORDER BY p.poster_key
"""


FIELDS = (
    "price_vnd",
    "area_m2",
    "property_type",
    "bedrooms"
)


# 1. Doc du lieu tu PostgreSQL
def load_data():

    sys.path.insert(0, str(BACKEND_DIR))

    try:
        import db
    finally:
        sys.path.pop(0)

    with db.connect() as conn:

        # Chi doc, khong thay doi co so du lieu
        conn.execute("SET TRANSACTION READ ONLY")

        listings = conn.execute(
            LISTINGS_SQL
        ).fetchall()

        posters = conn.execute(
            POSTERS_SQL
        ).fetchall()

        raw_count = conn.execute(
            "SELECT COUNT(*) AS total FROM raw.listing_raw"
        ).fetchone()["total"]

    return listings, posters, raw_count


# 2. Thong ke va boc tach thong tin
def summarize(listings, posters, raw_count, extract):

    extracted = dict.fromkeys(FIELDS, 0)

    reference_available = dict.fromkeys(FIELDS, 0)

    with_title = 0

    sources = Counter()

    for row in listings:

        sources[row["source"]] += 1

        # Thong ke du lieu co san trong DW
        for field in FIELDS:

            if row.get(field) is not None:

                reference_available[field] += 1

        title = (row.get("title") or "").strip()

        if not title:
            continue

        with_title += 1

        # Su dung module Regex hien tai
        result = extract(title)

        for field in FIELDS:

            if result.get(field) is not None:

                extracted[field] += 1

    # Tinh ty le boc tach
    coverage = {
        field: round(
            100 * count / with_title, 2
        ) if with_title else None

        for field, count in extracted.items()
    }

    return {
        "listings_total": len(listings),

        "listings_with_title": with_title,

        "listings_by_source": dict(sources),

        "raw_listings": raw_count,

        "posters_total": len(posters),

        "poster_groups": dict(
            Counter(
                p["poster_group"]
                for p in posters
            )
        ),

        "dw_reference_available": reference_available,

        "regex_extracted_from_titles": extracted,

        "regex_coverage_percent": coverage,

        "note": (
            "Coverage on titles only; "
            "not accuracy or F1. "
            "DW groups are not verified labels."
        )
    }


# 3. Chay chuong trinh
def main():

    from extractor import extract_information

    listings, posters, raw_count = load_data()

    report = summarize(
        listings,
        posters,
        raw_count,
        extract_information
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
