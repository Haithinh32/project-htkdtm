"""Tầng 3 bóc tách (đề cương mục 9.1c): Gemini cho tin còn thiếu trường sau regex + underthesea.

Chỉ xét tin trong kho còn trống diện tích, loại hình, hoặc số phòng ngủ (với nhà nguyên căn /
chung cư; phòng trọ, căn hộ mini không có phòng ngủ là bình thường). Gửi theo lô tới API AI
POST /extract/llm. API tự chạy lại tầng 1-2, chỉ hỏi Gemini những trường có cụm bằng chứng
trong văn bản, và chỉ gửi các cụm bằng chứng đó (không gửi văn bản thô, tên, SĐT).
Giá trị Gemini trả về phải khớp một cụm có thật trong văn bản gốc mới được dùng.

Mỗi tin chỉ xét một lần (ops.llm_extract_log), kể cả khi không có bằng chứng, nên bảng log
cũng cho biết tỉ lệ tin phải gọi Gemini (đề cương mục 9.1, đánh giá). Giá trị đã bổ sung được
áp lại sau mỗi lượt ETL (ETL nạp lại tin từ raw sẽ ghi đè các trường còn trống).

API AI tắt Gemini (thiếu GEMINI_API_KEY) hoặc hết hạn mức ngày -> dừng, lượt sau chạy tiếp.

    python -m etl.extract_gemini [--limit N] [--batch 20]
"""
import argparse
import logging

import httpx

import db
from config import settings
from etl.ai_client import PROPERTY_TYPE_CODES
from etl.phone import mask_phone

log = logging.getLogger(__name__)

DEFAULT_BATCH = 20
TIMEOUT_S = 600.0               # API có thể chờ khi Gemini báo 429 / 503
MAX_TEXT = 6000
BEDROOM_TYPES = ("nha_nguyen_can", "chung_cu")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS ops.llm_extract_log (
    source_key         SMALLINT NOT NULL,
    source_listing_id  TEXT     NOT NULL,
    requested          TEXT[]   NOT NULL,
    status             TEXT     NOT NULL,
    area_m2            NUMERIC(8, 2),
    bedrooms           SMALLINT,
    property_type_key  SMALLINT,
    model              TEXT,
    tried_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (source_key, source_listing_id)
)
"""

CANDIDATE_SQL = """
SELECT f.source_key, f.source_listing_id, s.code AS source, f.title,
       f.area_m2 IS NULL AS need_area,
       f.property_type_key IS NULL AS need_type,
       (f.bedrooms IS NULL AND pt.code = ANY(%(bed_types)s)) AS need_bed,
       (SELECT coalesce(r.payload->'detail'->>'description', r.payload->>'body',
                        r.payload->'jsonld'->>'description', r.payload->>'description')
          FROM raw.listing_raw r
         WHERE r.source = s.code AND r.source_id = f.source_listing_id
         ORDER BY r.raw_id DESC LIMIT 1) AS description
FROM dw.fact_listing f
JOIN dw.dim_source s USING (source_key)
LEFT JOIN dw.dim_property_type pt USING (property_type_key)
WHERE (f.area_m2 IS NULL OR f.property_type_key IS NULL
       OR (f.bedrooms IS NULL AND pt.code = ANY(%(bed_types)s)))
  AND NOT EXISTS (SELECT 1 FROM ops.llm_extract_log l
                  WHERE l.source_key = f.source_key AND l.source_listing_id = f.source_listing_id)
ORDER BY f.listing_key DESC
LIMIT %(limit)s
"""

# Áp lại giá trị đã bổ sung nếu ETL nạp lại tin và làm trống trường
REAPPLY_SQL = """
UPDATE dw.fact_listing f SET
    area_m2 = coalesce(f.area_m2, l.area_m2),
    bedrooms = coalesce(f.bedrooms, l.bedrooms),
    property_type_key = coalesce(f.property_type_key, l.property_type_key),
    price_per_m2 = coalesce(f.price_per_m2,
                            round(f.price_vnd / nullif(coalesce(f.area_m2, l.area_m2), 0), 2)),
    extract_method = 'ai',                     -- bảng tỉ lệ bóc tách (dashboard 1)
    updated_at = now()
FROM ops.llm_extract_log l
WHERE l.source_key = f.source_key AND l.source_listing_id = f.source_listing_id
  AND ((f.area_m2 IS NULL AND l.area_m2 IS NOT NULL)
       OR (f.bedrooms IS NULL AND l.bedrooms IS NOT NULL)
       OR (f.property_type_key IS NULL AND l.property_type_key IS NOT NULL))
"""

LOG_SQL = """
INSERT INTO ops.llm_extract_log (source_key, source_listing_id, requested, status,
                                 area_m2, bedrooms, property_type_key, model)
VALUES (%(sk)s, %(sid)s, %(requested)s, %(status)s, %(area)s, %(bed)s, %(ptype)s, %(model)s)
ON CONFLICT (source_key, source_listing_id) DO NOTHING
"""


class QuotaExhausted(RuntimeError):
    pass


def requested_fields(row: dict) -> list[str]:
    return [field for field, need in (("area_m2", row["need_area"]),
                                      ("property_type", row["need_type"]),
                                      ("bedrooms", row["need_bed"])) if need]


def item_payload(i: int, row: dict) -> dict:
    """id trong lô là số thứ tự, không phải mã tin; SĐT che trước khi rời ETL."""
    return {"id": str(i), "title": mask_phone(row["title"] or "")[:2000],
            "text": mask_phone(row["description"] or "")[:MAX_TEXT],
            "fields": requested_fields(row)}


def valid_area(value) -> float | None:
    """Cùng ngưỡng với cột NUMERIC(8,2); diện tích phi lý để owner_merge gắn cờ bất thường."""
    return float(value) if isinstance(value, (int, float)) and 0 < value < 1_000_000 else None


class LlmApi:
    def __init__(self, base_url: str | None = None, transport: httpx.BaseTransport | None = None):
        self.base_url = (base_url if base_url is not None else settings.ai_api_url or "").rstrip("/")
        self.enabled = bool(self.base_url)
        self._client = httpx.Client(base_url=self.base_url or "http://ai", timeout=TIMEOUT_S, transport=transport)

    def health(self) -> bool:
        resp = self._client.get("/health")
        resp.raise_for_status()
        return bool(resp.json().get("gemini_enabled"))

    def extract(self, items: list[dict]) -> dict:
        resp = self._client.post("/extract/llm", json={"items": items})
        if resp.status_code == 429:
            raise QuotaExhausted("Gemini hết hạn mức ngày")
        resp.raise_for_status()
        return resp.json()


def run(limit: int = 400, batch: int = DEFAULT_BATCH, api: LlmApi | None = None) -> dict:
    api = api or LlmApi()
    stats = {"candidates": 0, "sent_to_gemini": 0, "no_evidence": 0, "filled_local": 0, "filled_listings": 0,
             "filled_fields": 0, "calls": 0, "rows_updated": 0, "stopped": None}
    if not api.enabled:
        stats["stopped"] = "AI_API_URL trống, bỏ qua"
        return stats
    try:
        if not api.health():
            stats["stopped"] = "API AI chưa bật Gemini (GEMINI_API_KEY trống), bỏ qua"
            return stats
    except httpx.HTTPError as e:
        stats["stopped"] = f"API AI không phản hồi ({type(e).__name__})"
        return stats

    with db.connect() as conn:
        conn.execute(SCHEMA_SQL)
        stats["rows_updated"] = conn.execute(REAPPLY_SQL).rowcount
        rows = conn.execute(CANDIDATE_SQL, {"bed_types": list(BEDROOM_TYPES), "limit": limit}).fetchall()
        conn.commit()
        stats["candidates"] = len(rows)
        for i in range(0, len(rows), batch):
            chunk = rows[i:i + batch]
            try:
                out = api.extract([item_payload(j, r) for j, r in enumerate(chunk)])
            except QuotaExhausted as e:
                stats["stopped"] = str(e)
                break
            except (httpx.HTTPError, ValueError) as e:
                log.warning("Lô %d lỗi: %s", i // batch, type(e).__name__)
                continue
            stats["calls"] += out.get("gemini_calls", 0)
            stats["sent_to_gemini"] += out.get("sent_to_gemini", 0)
            results = {r["id"]: r for r in out.get("results", [])}
            for j, row in enumerate(chunk):
                res = results.get(str(j))
                if res is None:
                    continue                    # không có kết quả: để lượt sau xét lại
                # Gemini (đã kiểm chứng) trước, rồi giá trị tầng 1-2 tự tìm được
                added = {**{k: v for k, v in (res.get("local") or {}).items() if v is not None},
                         **{k: v for k, v in (res.get("added") or {}).items() if v is not None}}
                area = valid_area(added.get("area_m2")) if row["need_area"] else None
                bed = added.get("bedrooms") if row["need_bed"] and isinstance(added.get("bedrooms"), int) else None
                ptype = PROPERTY_TYPE_CODES.get(added.get("property_type")) if row["need_type"] else None
                if res["status"] == "no_evidence":
                    stats["no_evidence"] += 1
                if res["status"] == "local":
                    stats["filled_local"] += 1
                conn.execute(LOG_SQL, {"sk": row["source_key"], "sid": row["source_listing_id"],
                                       "requested": requested_fields(row), "status": res["status"],
                                       "area": area, "bed": bed, "ptype": ptype, "model": out.get("model")})
                filled = sum(v is not None for v in (area, bed, ptype))
                if filled:
                    stats["filled_listings"] += 1
                    stats["filled_fields"] += filled
            stats["rows_updated"] += conn.execute(REAPPLY_SQL).rowcount
            conn.commit()                       # lưu từng lô: dừng giữa chừng không mất kết quả
            log.info("Tầng 3: %d/%d tin", min(i + batch, len(rows)), len(rows))
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    ap = argparse.ArgumentParser(description="Gemini bóc tách trường còn thiếu (tầng 3)")
    ap.add_argument("--limit", type=int, default=400, help="tối đa N tin mỗi lượt")
    ap.add_argument("--batch", type=int, default=DEFAULT_BATCH)
    args = ap.parse_args()
    print(run(limit=args.limit, batch=args.batch))
