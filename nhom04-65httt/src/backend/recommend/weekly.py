"""Phase 6: khuyến nghị hành động hằng tuần (mục 11 đề cương).

4 loại khuyến nghị:
  1. Lead nên gọi trước: điểm chính chủ cao + tin đăng trong 48 giờ + giá gần trung vị phường
  2. Khu vực nên tập trung: phường có số tin chính chủ 7 ngày qua tăng mạnh so với 7 ngày trước
  3. Cảnh báo tin giá thấp bất thường (< 40% trung vị cùng phường x loại hình, có thể là tin mồi)
  4. Cảnh báo lead ở trạng thái Mới quá 3 ngày chưa liên hệ

Kết quả: ghi thứ tự nên gọi lên lead trong EspoCRM (callPriority, recommendationNote) và
gửi email cho từng môi giới + email tổng hợp cho trưởng nhóm (email_report.py).

Mốc "7 ngày qua" mặc định là ngày có dữ liệu mới nhất trong kho (dw.v_kpi_config.ref_date),
nên chạy trên kho chia sẻ 06_dw_snapshot vẫn ra kết quả; crawler chạy hằng ngày thì = hôm nay.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date

from crm import db
from crm.espo_client import EspoClient, job_client
from crm.settings import Settings, load_settings

log = logging.getLogger(__name__)

TOP_PER_BROKER = 10
TOP_UNASSIGNED = 20

CALL_FIRST_SQL = """
SELECT r.*, b.espo_user_id, (m.espo_lead_id IS NOT NULL) AS in_crm
FROM dw.v_reco_call_first r
LEFT JOIN dw.dim_broker b ON b.broker_key = r.broker_key
LEFT JOIN ops.crm_lead_map m ON m.espo_lead_id = r.espo_lead_id
ORDER BY r.priority_score DESC, r.last_posted DESC
"""

# Bỏ tin chưa xác định được phường: không giúp môi giới biết nên đi khu nào
HOT_WARDS_SQL = """
WITH cur AS (
    SELECT ward_name, old_district, sum(is_owner) AS owner_now, count(*) AS total_now
    FROM dw.v_listing_enriched
    WHERE posted_date > %(ref)s::DATE - 7 AND posted_date <= %(ref)s::DATE
      AND nullif(trim(ward_name), '') IS NOT NULL
      AND ward_name NOT IN ('(không rõ)', 'Chưa xác định')
    GROUP BY ward_name, old_district
), prev AS (
    SELECT ward_name, sum(is_owner) AS owner_prev
    FROM dw.v_listing_enriched
    WHERE posted_date > %(ref)s::DATE - 14 AND posted_date <= %(ref)s::DATE - 7
    GROUP BY ward_name
)
SELECT cur.ward_name, cur.old_district, cur.owner_now, cur.total_now,
       coalesce(prev.owner_prev, 0)                AS owner_prev,
       cur.owner_now - coalesce(prev.owner_prev, 0) AS delta
FROM cur LEFT JOIN prev USING (ward_name)
WHERE cur.owner_now >= 3 AND cur.owner_now > coalesce(prev.owner_prev, 0)
ORDER BY delta DESC, cur.owner_now DESC
LIMIT 5
"""

ANOMALY_SQL = """
SELECT * FROM dw.v_price_anomaly
WHERE is_active AND posted_date > %(ref)s::DATE - 7 AND posted_date <= %(ref)s::DATE
ORDER BY pct_of_median
LIMIT 10
"""

STALE_SQL = """
SELECT s.*, b.espo_user_id
FROM dw.v_reco_stale_leads s
LEFT JOIN dw.dim_broker b ON b.broker_key = s.broker_key
ORDER BY s.days_in_status DESC
"""

CONVERSION_SQL = "SELECT * FROM dw.v_broker_conversion ORDER BY conversion_rate DESC NULLS LAST"


@dataclass
class WeeklyRecommendation:
    ref_date: date
    call_first: dict[str | None, list[dict]] = field(default_factory=dict)  # espo_user_id, None = chưa giao
    hot_wards: list[dict] = field(default_factory=list)
    anomalies: list[dict] = field(default_factory=list)
    stale_leads: list[dict] = field(default_factory=list)
    conversion: list[dict] = field(default_factory=list)

    def all_call_first(self) -> list[dict]:
        return [row for rows in self.call_first.values() for row in rows]

    def broker_ids(self) -> set[str]:
        return ({uid for uid in self.call_first if uid}
                | {s["espo_user_id"] for s in self.stale_leads if s.get("espo_user_id")})

    def for_broker(self, user_id: str) -> dict:
        return {"call_first": self.call_first.get(user_id, []),
                "stale_leads": [s for s in self.stale_leads if s.get("espo_user_id") == user_id],
                "hot_wards": self.hot_wards, "anomalies": self.anomalies}


def note_for(row: dict, ref: date) -> str:
    parts = [f"điểm chính chủ {float(row['owner_score'] or 0):.0f}"]
    if row.get("last_posted") and (ref - row["last_posted"]).days <= 2:
        parts.append("tin mới đăng trong 48 giờ")
    if row.get("pct_of_median") is not None:
        parts.append(f"giá bằng {float(row['pct_of_median']):.0f}% trung vị phường")
    return "Nên gọi trước: " + ", ".join(parts) + "."


def data_ref_date(conn) -> date:
    return db.fetch_one(conn, "SELECT ref_date FROM dw.v_kpi_config")["ref_date"]


def build(conn, ref: date | None = None) -> WeeklyRecommendation:
    ref = ref or data_ref_date(conn)
    reco = WeeklyRecommendation(ref_date=ref)
    for row in db.fetch_all(conn, CALL_FIRST_SQL):
        bucket = reco.call_first.setdefault(row["espo_user_id"], [])
        if len(bucket) < (TOP_UNASSIGNED if row["espo_user_id"] is None else TOP_PER_BROKER):
            row["rank"] = len(bucket) + 1
            row["note"] = note_for(row, ref)
            bucket.append(row)
    reco.hot_wards = db.fetch_all(conn, HOT_WARDS_SQL, {"ref": ref})
    reco.anomalies = db.fetch_all(conn, ANOMALY_SQL, {"ref": ref})
    reco.stale_leads = db.fetch_all(conn, STALE_SQL)
    reco.conversion = db.fetch_all(conn, CONVERSION_SQL)
    return reco


def push_to_crm(espo: EspoClient, reco: WeeklyRecommendation) -> int:
    """Ghi thứ tự nên gọi lên lead (chỉ lead có trong CRM); xóa khuyến nghị tuần trước."""
    wanted = {r["espo_lead_id"]: r for r in reco.all_call_first() if r.get("in_crm")}
    for old in espo.iter_all("Lead", where=[{"type": "isNotNull", "attribute": "callPriority"}], select=["id"]):
        if old["id"] not in wanted:
            espo.update("Lead", old["id"], {"callPriority": None, "recommendationNote": None})
    for lead_id, row in wanted.items():
        espo.update("Lead", lead_id, {"callPriority": row["rank"], "recommendationNote": row["note"]})
    return len(wanted)


def run(settings: Settings | None = None, espo: EspoClient | None = None, ref: date | None = None,
        update_crm: bool = True, send_email: bool = True) -> WeeklyRecommendation:
    from . import email_report

    settings = settings or load_settings()
    with db.connect(settings.dsn) as conn:
        reco = build(conn, ref)
    if update_crm or send_email:
        espo = espo or job_client(settings)
    if update_crm:
        log.info("Đã ghi khuyến nghị lên %s lead", push_to_crm(espo, reco))
    if send_email:
        log.info("Đã gửi %s email khuyến nghị", email_report.send_all(settings, espo, reco))
    return reco
