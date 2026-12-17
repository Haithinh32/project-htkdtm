"""Phase 5: tạo / cập nhật lead chủ nhà trong EspoCRM từ ops.v_lead_candidates.

- Mỗi chủ nhà (gộp theo dim_poster.owner_cluster_id) = đúng 1 lead. Ánh xạ lưu ở ops.crm_lead_map,
  nên chạy lại không tạo trùng. Nếu mất ánh xạ, tìm lại lead trong CRM theo phoneHash.
- Lead mới: còn tin đang hiển thị, đăng trong NEW_LEAD_MAX_AGE_DAYS ngày tính đến ngày có dữ liệu
  mới nhất. "Đang hiển thị" (etl/owner_merge.py) đã loại tin quá "Ngày hết hạn" và tin Phongtro123 không rõ
  ngày đăng / cập nhật (danh mục Phongtro123 còn liệt kê tin hết hạn nhiều năm trước).
- Lead đã có: chỉ cập nhật điểm và thông tin tin đăng khi có lần chấm hoặc tin mới hơn;
  KHÔNG đụng trạng thái, người phụ trách, ghi chú của môi giới.
- SĐT chỉ được giải mã (pgp_sym_decrypt) đúng lúc tạo lead mới.

ETL có thể gọi trực tiếp sau mỗi lượt: `from crm.push_leads import run; run()`.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

from . import db
from .espo_client import EspoClient, job_client
from .settings import Settings, load_settings

log = logging.getLogger(__name__)

TEAM_MAP_FILE = Path(__file__).with_name("team_map.json")
MAX_URLS = 10

CANDIDATE_SQL = """
WITH ref AS (               -- ngày có dữ liệu mới nhất (crawler chạy hằng ngày thì = hôm nay)
    SELECT coalesce(max(t.full_date), current_date) AS ref_date
    FROM dw.fact_listing f
    JOIN dw.dim_time t ON t.date_key = f.last_seen_date_key
), cand AS (
    SELECT c.*, CASE WHEN c.owner_cluster_id IS NOT NULL THEN 'c' || c.owner_cluster_id
                     ELSE 'p' || c.poster_key END AS owner_key
    FROM ops.v_lead_candidates c
), best AS (                 -- 1 đại diện cho mỗi chủ nhà: điểm cao nhất, chấm gần nhất
    SELECT DISTINCT ON (owner_key) *
    FROM cand
    ORDER BY owner_key, owner_score DESC, scored_at DESC
), members AS (              -- mọi danh tính cùng cụm (vd tài khoản Chợ Tốt đã gộp)
    SELECT b.owner_key, p.poster_key
    FROM best b
    JOIN dw.dim_poster p
      ON p.poster_key = b.poster_key
      OR (b.owner_cluster_id IS NOT NULL AND p.owner_cluster_id = b.owner_cluster_id)
), lst AS (
    SELECT m.owner_key,
           count(DISTINCT f.listing_key)                              AS listing_count,
           min(t.full_date)                                           AS first_posted,
           max(t.full_date) FILTER (WHERE f.is_active)                AS last_active_posted,
           max(f.updated_at)                                          AS listing_updated_at,
           -- Link chia 2 mục trên lead: tin còn hạn (đang hiển thị) và tin hết hạn / đã gỡ (lịch sử của chủ nhà),
           -- để môi giới không tưởng cả lead đã hết hạn khi thấy link cũ
           (array_agg(f.url ORDER BY t.full_date DESC NULLS LAST, f.listing_key DESC)
                FILTER (WHERE f.url IS NOT NULL AND f.is_active))[1:%(max_urls)s]     AS urls,
           (array_agg(f.url ORDER BY t.full_date DESC NULLS LAST, f.listing_key DESC)
                FILTER (WHERE f.url IS NOT NULL AND NOT f.is_active))[1:%(max_urls)s] AS expired_urls
    FROM members m
    JOIN dw.fact_listing f ON f.poster_key = m.poster_key
    LEFT JOIN dw.dim_time t ON t.date_key = coalesce(f.posted_date_key, f.first_seen_date_key)
    GROUP BY m.owner_key
), latest AS (
    SELECT DISTINCT ON (m.owner_key) m.owner_key, l.ward_new, l.district_old,
           pt.code AS property_type, f.price_vnd, f.area_m2
    FROM members m
    JOIN dw.fact_listing f ON f.poster_key = m.poster_key
    LEFT JOIN dw.dim_location l ON l.location_key = f.location_key
    LEFT JOIN dw.dim_property_type pt ON pt.property_type_key = f.property_type_key
    -- Phường, giá, diện tích lấy từ tin còn hiển thị mới nhất (tin hết hạn chỉ dùng khi không còn tin nào)
    ORDER BY m.owner_key, f.is_active DESC, coalesce(f.posted_date_key, f.first_seen_date_key) DESC NULLS LAST,
             f.listing_key DESC
)
SELECT b.owner_key, b.poster_key, b.phone_hash, b.display_name, b.owner_score, b.reasons, b.scored_at,
       lst.listing_count, lst.first_posted, lst.last_active_posted, lst.urls, lst.expired_urls,
       latest.ward_new, latest.district_old, latest.property_type, latest.price_vnd, latest.area_m2,
       map.espo_lead_id
FROM best b
JOIN lst    ON lst.owner_key = b.owner_key
JOIN latest ON latest.owner_key = b.owner_key
CROSS JOIN ref
LEFT JOIN ops.crm_lead_map map ON map.owner_key = b.owner_key
WHERE (map.espo_lead_id IS NULL
       AND lst.last_active_posted >= ref.ref_date - %(max_age)s)
   OR (map.espo_lead_id IS NOT NULL
       AND GREATEST(b.scored_at, lst.listing_updated_at) > map.last_pushed_at)
ORDER BY b.owner_score DESC
"""


@dataclass
class PushResult:
    created: int = 0
    updated: int = 0
    relinked: int = 0       # lead đã có trong CRM (theo phoneHash) nhưng mất ánh xạ
    failed: int = 0
    errors: list[str] = field(default_factory=list)


def format_reasons(reasons) -> str | None:
    """reasons (JSONB) có thể là list, dict hoặc chuỗi."""
    if reasons is None:
        return None
    if isinstance(reasons, str):
        try:
            reasons = json.loads(reasons)
        except ValueError:
            return reasons
    if isinstance(reasons, dict):
        return "; ".join(f"{k}: {v}" for k, v in reasons.items())
    if isinstance(reasons, list):
        return "; ".join(str(r) for r in reasons)
    return str(reasons)


def espo_date(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def update_payload(row: dict) -> dict:
    """Trường do hệ thống ghi (lead mới và lead đã có)."""
    return {
        "ownerScore": int(round(float(row["owner_score"]))),
        "ownerReason": format_reasons(row.get("reasons")),
        "ward": row.get("ward_new"),
        "oldDistrict": row.get("district_old"),
        "propertyType": row.get("property_type") or "",
        "rentPrice": int(row["price_vnd"]) if row.get("price_vnd") is not None else None,
        "areaM2": float(row["area_m2"]) if row.get("area_m2") is not None else None,
        "listingCount": int(row["listing_count"]),
        "listingUrls": "\n".join(u for u in (row.get("urls") or []) if u) or None,
        "expiredListingUrls": "\n".join(u for u in (row.get("expired_urls") or []) if u) or None,
        "firstPostedAt": espo_date(row.get("first_posted")),
        "lastPostedAt": espo_date(row.get("last_active_posted")),
    }


def create_payload(row: dict, phone: str, team_id: str | None) -> dict:
    name = (row.get("display_name") or "").strip() or f"Chủ nhà {row.get('ward_new') or ''}".strip()
    data = {
        "lastName": name[:100],
        "phoneNumber": phone,
        "phoneHash": row["phone_hash"].strip(),
        "ownerKey": row["owner_key"],
        "status": "moi",
        "source": "Web Site",
        **update_payload(row),
    }
    if team_id:
        data["teamsIds"] = [team_id]
    return data


class TeamResolver:
    """Quận cũ -> id team EspoCRM theo team_map.json (giá trị là tên team, '*' là mặc định)."""

    def __init__(self, espo: EspoClient, path: Path = TEAM_MAP_FILE):
        self.team_map = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.ids = {t["name"]: t["id"] for t in espo.iter_all("Team", select=["id", "name"])} if self.team_map else {}

    @staticmethod
    def district_key(district_old: str | None) -> str:
        """'Quận Cầu Giấy' / 'Huyện Gia Lâm' / 'Thị xã Sơn Tây' (như trong kho) -> 'Cầu Giấy'."""
        name = (district_old or "").strip()
        for prefix in ("Quận ", "Huyện ", "Thị xã "):
            if name.startswith(prefix):
                return name[len(prefix):]
        return name

    def resolve(self, district_old: str | None) -> str | None:
        name = self.team_map.get(self.district_key(district_old), self.team_map.get("*"))
        return self.ids.get(name) if name else None


def remember(conn, lead_id: str, row: dict) -> None:
    db.execute(conn, """
        INSERT INTO ops.crm_lead_map (espo_lead_id, owner_key, poster_key, phone_hash)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (owner_key) DO UPDATE
            SET espo_lead_id = EXCLUDED.espo_lead_id, poster_key = EXCLUDED.poster_key,
                phone_hash = EXCLUDED.phone_hash, last_pushed_at = now()
    """, (lead_id, row["owner_key"], row["poster_key"], row["phone_hash"]))


def decrypt_phone(conn, phone_hash: str, key: str) -> str:
    row = db.fetch_one(conn, """
        SELECT pgp_sym_decrypt(phone_enc, %s) AS phone FROM ops.contact
        WHERE phone_hash = %s AND delete_requested_at IS NULL
    """, (key, phone_hash))
    if not row or not row["phone"]:
        raise ValueError("không giải mã được SĐT (hoặc chủ nhà đã yêu cầu xóa)")
    return row["phone"]


def process(conn, espo: EspoClient, teams: TeamResolver, settings: Settings, row: dict, result: PushResult) -> None:
    if row.get("espo_lead_id"):
        espo.update("Lead", row["espo_lead_id"], update_payload(row))
        db.execute(conn, "UPDATE ops.crm_lead_map SET last_pushed_at = now() WHERE espo_lead_id = %s",
                   (row["espo_lead_id"],))
        result.updated += 1
        return

    existing = espo.find_by("Lead", "phoneHash", row["phone_hash"].strip(), select=["id"])
    if existing:
        espo.update("Lead", existing["id"], update_payload(row))
        remember(conn, existing["id"], row)
        result.relinked += 1
        return

    if not settings.phone_enc_key:
        raise RuntimeError("thiếu PHONE_ENC_KEY")
    phone = decrypt_phone(conn, row["phone_hash"], settings.phone_enc_key)
    created = espo.create("Lead", create_payload(row, phone, teams.resolve(row.get("district_old"))),
                          skip_duplicate_check=True)
    remember(conn, created["id"], row)
    result.created += 1


def run(settings: Settings | None = None, espo: EspoClient | None = None) -> PushResult:
    settings = settings or load_settings()
    espo = espo or job_client(settings)
    result = PushResult()
    teams = TeamResolver(espo)
    with db.connect(settings.dsn) as conn:
        rows = db.fetch_all(conn, CANDIDATE_SQL, {"max_age": settings.new_lead_max_age_days, "max_urls": MAX_URLS})
        conn.commit()
        for row in rows:
            try:
                process(conn, espo, teams, settings, row, result)
                conn.commit()
            except Exception as exc:          # 1 lead lỗi không chặn cả lô; lần sau thử lại
                conn.rollback()
                result.failed += 1
                result.errors.append(f"{row['owner_key']}: {exc}")
                log.warning("Tạo/cập nhật lead %s lỗi: %s", row["owner_key"], exc)
    log.info("push_leads: tạo %s, cập nhật %s, nối lại %s, lỗi %s",
             result.created, result.updated, result.relinked, result.failed)
    return result
