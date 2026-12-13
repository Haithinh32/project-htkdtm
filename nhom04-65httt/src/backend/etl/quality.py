"""Nhật ký chất lượng: tỉ lệ thiếu từng trường, số tin bị loại, theo nguồn và lượt ETL."""
from collections import defaultdict

from etl.transform import ListingRecord

FIELDS = {
    "price_vnd": lambda r: r.price_vnd is None,
    "area_m2": lambda r: r.area_m2 is None,
    "location": lambda r: r.location is None,
    "property_type": lambda r: r.property_type_key is None,
    "posted_at": lambda r: r.posted_at is None,
    "phone": lambda r: not r.phones,
    "poster_id": lambda r: r.poster.source_poster_id is None,
}


def compute_quality(records: list[ListingRecord], sources: list[str] | None = None) -> list[dict]:
    """Một dòng cho mỗi (nguồn, trường); field '*' = toàn bản ghi, n_invalid = số tin bị loại.

    Thêm 'area_from_text': n_missing = số tin phải lấy diện tích từ mô tả.
    sources: nguồn luôn có dòng '*' (n_total = 0 nếu lượt này không có tin mới).
    """
    by_source = defaultdict(list)
    for s in sources or []:
        by_source[s]
    for r in records:
        by_source[r.source].append(r)

    rows = []
    for source, recs in sorted(by_source.items()):
        n = len(recs)
        rows.append({"source": source, "field_name": "*", "n_total": n, "n_missing": 0,
                     "n_invalid": sum(r.reject_reason is not None for r in recs)})
        if n == 0:
            continue
        for name, is_missing in FIELDS.items():
            rows.append({"source": source, "field_name": name, "n_total": n,
                         "n_missing": sum(is_missing(r) for r in recs), "n_invalid": 0})
        rows.append({"source": source, "field_name": "area_from_text", "n_total": n,
                     "n_missing": sum(r.area_from_text for r in recs), "n_invalid": 0})
        for reason in sorted({r.reject_reason for r in recs if r.reject_reason}):
            rows.append({"source": source, "field_name": f"reject:{reason}", "n_total": n,
                         "n_missing": 0,
                         "n_invalid": sum(r.reject_reason == reason for r in recs)})
    return rows


def write_quality(conn, rows: list[dict], etl_run_at) -> None:
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO ops.quality_log (etl_run_at, source, field_name, n_total, n_missing, n_invalid)
            VALUES (%(etl_run_at)s, %(source)s, %(field_name)s, %(n_total)s, %(n_missing)s, %(n_invalid)s)
            """,
            [{**r, "etl_run_at": etl_run_at} for r in rows],
        )
