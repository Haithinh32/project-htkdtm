"""Gọi API AI của phase 4 (POST /extract, POST /score). Hợp đồng: docs/api-ai.md.

- AI_API_URL trống -> bỏ qua (ETL vẫn chạy, chưa có Owner Score).
- API lỗi/timeout -> ghi cảnh báo và bỏ qua, KHÔNG làm hỏng lượt ETL.
- SĐT luôn được che thành [SĐT] trước khi gửi đi.
"""
import json
import logging

import httpx

from config import settings
from etl.normalize import parse_area, parse_price
from etl.owner_decision import refresh_poster_group
from etl.phone import mask_phone
from etl.transform import ListingRecord

log = logging.getLogger(__name__)

PROPERTY_TYPE_CODES = {"nha_nguyen_can": 1, "chung_cu": 2, "can_ho_mini": 3, "phong_tro": 4}
GROUPS = {"chinh_chu", "moi_gioi", "pass_phong", "van_hanh_mini"}
MAX_TEXTS_PER_POSTER = 5

# Tên mô hình trong dw.dim_model theo đề cương (mục 9.2, 8.2): mô hình chính Owner Score
# (Logistic Regression) tên "owner_score", baseline chỉ dùng từ khóa tên "keyword_baseline".
# Tên API trả về (của phase 4) được giữ trong cột version để truy vết.
MAIN_MODEL = "owner_score"
BASELINE_MODEL = "keyword_baseline"
API_MODEL_NAMES = {
    "owner_score_logistic": MAIN_MODEL,
    "owner_score_baseline": BASELINE_MODEL,
}


# Loại hình mà thiếu số phòng ngủ là thiếu thật (dim_property_type: 1 nhà nguyên căn, 2 chung cư)
BEDROOM_TYPE_KEYS = {PROPERTY_TYPE_CODES["nha_nguyen_can"], PROPERTY_TYPE_CODES["chung_cu"]}


def needs_extract(rec: ListingRecord) -> bool:
    if not (rec.price_vnd and rec.area_m2 and rec.property_type_key):
        return True
    return rec.bedrooms is None and rec.property_type_key in BEDROOM_TYPE_KEYS


def dw_model(out: dict) -> tuple[str, str]:
    """(name, version) ghi vào dw.dim_model từ phản hồi /score."""
    api_name = str(out.get("model_name") or MAIN_MODEL)
    version = str(out.get("model_version") or "unknown")
    name = API_MODEL_NAMES.get(api_name, api_name)
    if name != api_name:
        version = f"{api_name}@{version}"
    return name, version


class AIClient:
    def __init__(self, base_url: str | None = None, transport: httpx.BaseTransport | None = None):
        self.base_url = (settings.ai_api_url if base_url is None else base_url).rstrip("/")
        self.enabled = bool(self.base_url)
        self._client = (
            httpx.Client(base_url=self.base_url, timeout=30, transport=transport)
            if self.enabled else None
        )
        self.failures = 0

    def _post(self, path: str, body: dict) -> dict | None:
        if not self.enabled:
            return None
        try:
            resp = self._client.post(path, json=body)
            resp.raise_for_status()
            return resp.json()
        except (httpx.HTTPError, ValueError) as e:
            self.failures += 1
            log.warning("AI API %s lỗi: %s", path, e)
            return None

    # ------------------------------------------------------------ /extract
    def fill_missing(self, rec: ListingRecord) -> bool:
        """Chỉ gọi khi tin thiếu giá, diện tích, loại hình, hoặc số phòng ngủ (nhà nguyên căn /
        chung cư; phòng trọ, căn hộ mini không có phòng ngủ là bình thường). Chỉ điền trường trống."""
        if not self.enabled or not needs_extract(rec):
            return False
        out = self._post("/extract", {
            "source": rec.source,
            "title": mask_phone(rec.title),
            "text": mask_phone(rec.description),
        })
        if not out:
            return False
        before = (rec.price_vnd, rec.area_m2, rec.property_type_key, rec.bedrooms)
        if rec.price_vnd is None:
            rec.price_vnd = parse_price(out.get("price_vnd"))
        if rec.area_m2 is None:
            rec.area_m2 = parse_area(out.get("area_m2"))
        if rec.property_type_key is None:
            rec.property_type_key = PROPERTY_TYPE_CODES.get(out.get("property_type"))
        if rec.bedrooms is None and isinstance(out.get("bedrooms"), int):
            rec.bedrooms = out["bedrooms"]
        if rec.price_vnd and rec.area_m2:
            rec.price_per_m2 = round(rec.price_vnd / rec.area_m2, 2)
        after = (rec.price_vnd, rec.area_m2, rec.property_type_key, rec.bedrooms)
        rec.ai_filled = any(b is None and a is not None for b, a in zip(before, after))
        return True

    # ------------------------------------------------------------ /score
    def score_posters(self, conn, poster_keys: list[int]) -> int:
        """Chấm Owner Score cho các người đăng; ghi fact_owner_score, rồi cập nhật dim_poster.poster_group
        theo etl/owner_decision.py (baseline không đè kết quả Gemini / Logistic Regression)."""
        if not self.enabled or not poster_keys:
            return 0
        n = 0
        scored: list[int] = []
        for row in conn.execute(
            """
            SELECT p.poster_key, s.code AS source, p.n_listings, p.n_locations, p.n_property_types,
                   p.source_active_ads, p.is_company_ad,
                   ARRAY(SELECT f.title FROM dw.fact_listing f
                         WHERE f.poster_key = p.poster_key AND btrim(f.title) <> ''
                         ORDER BY f.updated_at DESC NULLS LAST, f.listing_key DESC
                         LIMIT %(k)s) AS titles,
                   (SELECT left(coalesce(r.payload->'detail'->>'description',
                                         r.payload->'jsonld'->>'description',
                                         r.payload->>'description', r.payload->>'body'), 700)
                    FROM dw.fact_listing f
                    JOIN dw.dim_source s2 ON s2.source_key = f.source_key
                    JOIN LATERAL (SELECT payload FROM raw.listing_raw r
                                  WHERE r.source = s2.code AND r.source_id = f.source_listing_id
                                  ORDER BY r.raw_id DESC LIMIT 1) r ON TRUE
                    WHERE f.poster_key = p.poster_key
                    ORDER BY f.updated_at DESC NULLS LAST, f.listing_key DESC
                    LIMIT 1) AS description
            FROM dw.dim_poster p
            JOIN dw.dim_source s ON s.source_key = p.source_key
            WHERE p.poster_key = ANY(%(keys)s)
            """,
            {"keys": poster_keys, "k": MAX_TEXTS_PER_POSTER},
        ).fetchall():
            out = self._post("/score", {
                "poster_key": row["poster_key"],
                "source": row["source"],
                "features": {
                    "n_listings": row["n_listings"],
                    "n_locations": row["n_locations"],
                    "n_property_types": row["n_property_types"],
                    "source_active_ads": row["source_active_ads"],
                    "is_company_ad": row["is_company_ad"],
                },
                "description": mask_phone(row.get("description") or "")[:700] or None,
                "texts": [mask_phone(t) for t in (row["titles"] or [])],
            })
            if not out or out.get("predicted_group") not in GROUPS or "owner_score" not in out:
                continue
            model_key = conn.execute(
                """
                INSERT INTO dw.dim_model (name, version) VALUES (%s, %s)
                ON CONFLICT (name, version) DO UPDATE SET name = EXCLUDED.name
                RETURNING model_key
                """,
                dw_model(out),
            ).fetchone()["model_key"]
            conn.execute(
                """
                INSERT INTO dw.fact_owner_score
                    (poster_key, model_key, scored_date_key, owner_score, predicted_group, reasons)
                VALUES (%s, %s, to_char(now() AT TIME ZONE 'Asia/Ho_Chi_Minh', 'YYYYMMDD')::int,
                        %s, %s, %s::jsonb)
                """,
                (row["poster_key"], model_key, max(0, min(100, float(out["owner_score"]))),
                 out["predicted_group"], json.dumps(out.get("reasons", []), ensure_ascii=False)),
            )
            scored.append(row["poster_key"])
            n += 1
        # Nhóm người đăng theo mô hình có quyền cao nhất: baseline chấm sau không đè Gemini / LR
        refresh_poster_group(conn, scored)
        return n
