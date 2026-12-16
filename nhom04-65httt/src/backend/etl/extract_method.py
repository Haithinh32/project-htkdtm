"""Ghi bù dw.fact_listing.extract_method cho tin đã nạp trước khi có cột (chạy lại được, chỉ ghi dòng còn trống).

Chạy lại bước transform và API /extract trên bản thô (giống etl.load, không đổi giá trị trường nào), rồi đánh
dấu 'ai' cho tin tầng 3 đã điền (ops.llm_extract_log).

    python -m etl.extract_method [--all]
"""
import argparse
import logging

import db
from etl.ai_client import AIClient
from etl.transform import OUT_OF_HANOI, TRANSFORMERS, transform

log = logging.getLogger(__name__)
BATCH = 500

PENDING_SQL = """
SELECT f.source_listing_id FROM dw.fact_listing f JOIN dw.dim_source s ON s.source_key = f.source_key
WHERE s.code = %(source)s AND (%(all)s OR f.extract_method IS NULL)
"""
UPDATE_SQL = """
UPDATE dw.fact_listing f SET extract_method = %(method)s
FROM dw.dim_source s
WHERE s.source_key = f.source_key AND s.code = %(source)s AND f.source_listing_id = %(sid)s
  AND f.extract_method IS DISTINCT FROM 'ai'
"""
TIER3_SQL = """
UPDATE dw.fact_listing f SET extract_method = 'ai'
FROM ops.llm_extract_log l
WHERE l.source_key = f.source_key AND l.source_listing_id = f.source_listing_id
  AND l.status IN ('local', 'completed') AND f.extract_method IS DISTINCT FROM 'ai'
"""


def run(all_rows: bool = False, ai: AIClient | None = None) -> dict:
    ai = ai or AIClient()
    stats = {"updated": 0}
    with db.connect() as conn:
        for source in TRANSFORMERS:
            ids = [r["source_listing_id"] for r in conn.execute(
                PENDING_SQL, {"source": source, "all": all_rows}).fetchall()]
            for i in range(0, len(ids), BATCH):
                versions: dict[str, list[dict]] = {}
                for r in conn.execute(
                    "SELECT source_id, payload FROM raw.listing_raw WHERE source = %s AND source_id = ANY(%s) "
                    "ORDER BY raw_id", (source, ids[i:i + BATCH]),
                ).fetchall():
                    versions.setdefault(r["source_id"], []).append(r["payload"])
                for sid, payloads in versions.items():
                    rec = transform(source, sid, payloads)
                    if rec.reject_reason != OUT_OF_HANOI:
                        ai.fill_missing(rec)
                    stats["updated"] += conn.execute(
                        UPDATE_SQL, {"method": rec.extract_method, "source": source, "sid": sid}).rowcount
                conn.commit()
        stats["tier3"] = conn.execute(TIER3_SQL).rowcount
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--all", action="store_true", help="tính lại mọi tin, không chỉ tin còn trống")
    print(run(all_rows=ap.parse_args().all))
