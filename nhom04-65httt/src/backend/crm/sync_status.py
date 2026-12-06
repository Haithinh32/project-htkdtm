"""Phase 5: đồng bộ ngược từ EspoCRM về kho (chạy hằng ngày, chạy lại an toàn).

1. LeadStatusLog (hook PHP ghi mỗi lần đổi trạng thái) -> dw.fact_lead_activity (+ dw.dim_broker).
2. Lead thay đổi gần đây -> nhóm thật đã xác minh -> dw.fact_owner_score.true_group
   (ghi cho mọi danh tính cùng cụm chủ nhà) để đo độ chính xác Owner Score.
3. PhoneRevealLog (mỗi lần bấm "Liên hệ") -> ops.phone_view_log.
Mốc tăng dần lưu ở ops.job_state; trùng lặp được chặn bằng ràng buộc UNIQUE.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from . import db
from .espo_client import EspoClient, EspoError, job_client
from .settings import Settings, load_settings

log = logging.getLogger(__name__)

EPOCH = "2000-01-01 00:00:00"
VN_TZ = timezone(timedelta(hours=7))   # Việt Nam không đổi giờ theo mùa
VERIFIED_BY_STATUS = {             # nhóm thật suy ra từ trạng thái nếu môi giới không chọn
    "xac_minh_chinh_chu": "chinh_chu",
    "da_ky_gui": "chinh_chu",
    "da_cho_thue": "chinh_chu",
    "loai_moi_gioi": "moi_gioi",
}
VALID_GROUPS = {"chinh_chu", "moi_gioi", "pass_phong", "van_hanh_mini"}


def parse_dt(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def verified_group(status: str | None, explicit: str | None) -> str | None:
    if explicit in VALID_GROUPS:
        return explicit
    return VERIFIED_BY_STATUS.get(status or "")


@dataclass
class SyncResult:
    activities: int = 0
    verified: int = 0
    phone_views: int = 0
    skipped: int = 0


class Brokers:
    """espo user id -> dw.dim_broker.broker_key (thêm mới khi gặp môi giới lạ)."""

    def __init__(self, conn, espo: EspoClient):
        self.conn, self.espo = conn, espo
        self.cache = {r["espo_user_id"]: r["broker_key"]
                      for r in db.fetch_all(conn, "SELECT espo_user_id, broker_key FROM dw.dim_broker")}

    def key(self, user_id: str | None) -> int | None:
        if not user_id:
            return None
        if user_id not in self.cache:
            user = self.espo.get(f"User/{user_id}")
            team = user.get("defaultTeamName") or next(iter((user.get("teamsNames") or {}).values()), None)
            row = db.fetch_one(self.conn, """
                INSERT INTO dw.dim_broker (espo_user_id, name, team) VALUES (%s, %s, %s)
                ON CONFLICT (espo_user_id) DO UPDATE SET name = EXCLUDED.name, team = EXCLUDED.team
                RETURNING broker_key
            """, (user_id, user.get("name") or user.get("userName") or user_id, team))
            self.cache[user_id] = row["broker_key"]
        return self.cache[user_id]


def lead_poster(conn, espo: EspoClient, lead_id: str) -> int | None:
    row = db.fetch_one(conn, "SELECT poster_key FROM ops.crm_lead_map WHERE espo_lead_id = %s", (lead_id,))
    if row:
        return row["poster_key"]
    try:   # lead do người dùng tạo tay trong CRM: tìm theo phoneHash
        phone_hash = espo.get(f"Lead/{lead_id}").get("phoneHash")
    except EspoError:
        return None
    if not phone_hash:
        return None
    p = db.fetch_one(conn, "SELECT poster_key FROM dw.dim_poster WHERE phone_hash = %s ORDER BY poster_key LIMIT 1",
                     (phone_hash,))
    return p["poster_key"] if p else None


def sync_status_logs(conn, espo: EspoClient, brokers: Brokers, status_keys: dict,
                     result: SyncResult) -> None:
    job = "crm_sync_status_log"
    since = last = db.get_state(conn, job) or EPOCH
    for item in espo.iter_all("LeadStatusLog",
                              where=[{"type": "greaterThanOrEquals", "attribute": "createdAt", "value": since}],
                              select=["id", "leadId", "fromStatus", "toStatus", "assignedUserId", "createdAt"],
                              order_by="createdAt"):
        last = item["createdAt"]
        to_key = status_keys.get(item.get("toStatus"))
        if to_key is None or not item.get("leadId"):
            result.skipped += 1
            continue
        changed_at = parse_dt(item["createdAt"])
        prev = db.fetch_one(conn, """
            SELECT max(changed_at) AS t FROM dw.fact_lead_activity WHERE espo_lead_id = %s AND changed_at < %s
        """, (item["leadId"], changed_at))
        hours = round((changed_at - prev["t"]).total_seconds() / 3600, 2) if prev and prev["t"] else None
        result.activities += db.execute(conn, """
            INSERT INTO dw.fact_lead_activity (espo_lead_id, poster_key, broker_key, from_status_key,
                to_status_key, changed_date_key, changed_at, hours_in_prev_status, is_conversion)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (espo_lead_id, changed_at, to_status_key) DO NOTHING
        """, (item["leadId"], lead_poster(conn, espo, item["leadId"]), brokers.key(item.get("assignedUserId")),
              status_keys.get(item.get("fromStatus")), to_key,
              db.ensure_date_key(conn, changed_at.astimezone(VN_TZ).date()), changed_at, hours,
              item.get("toStatus") == "da_ky_gui"))
    db.set_state(conn, job, last)


def sync_verified_groups(conn, espo: EspoClient, result: SyncResult) -> None:
    job = "crm_sync_verified"
    since = last = db.get_state(conn, job) or EPOCH
    for lead in espo.iter_all("Lead",
                              where=[{"type": "greaterThanOrEquals", "attribute": "modifiedAt", "value": since}],
                              select=["id", "status", "verifiedGroup", "modifiedAt"], order_by="modifiedAt"):
        last = lead["modifiedAt"]
        group = verified_group(lead.get("status"), lead.get("verifiedGroup"))
        if not group:
            continue
        # Mọi danh tính cùng cụm chủ nhà của lead này
        n = db.execute(conn, """
            UPDATE dw.fact_owner_score s SET true_group = %(g)s
            FROM ops.crm_lead_map m
            JOIN dw.dim_poster p
              ON p.poster_key = m.poster_key
              OR (m.owner_key LIKE 'c%%' AND p.owner_cluster_id = substr(m.owner_key, 2)::INT)
            WHERE m.espo_lead_id = %(lead)s AND s.poster_key = p.poster_key
              AND s.true_group IS DISTINCT FROM %(g)s
        """, {"g": group, "lead": lead["id"]})
        result.verified += 1 if n else 0
    db.set_state(conn, job, last)


def sync_phone_views(conn, espo: EspoClient, result: SyncResult) -> None:
    job = "crm_sync_phone_view"
    since = last = db.get_state(conn, job) or EPOCH
    for item in espo.iter_all("PhoneRevealLog",
                              where=[{"type": "greaterThanOrEquals", "attribute": "createdAt", "value": since}],
                              select=["id", "phoneHash", "createdById", "createdAt"], order_by="createdAt"):
        last = item["createdAt"]
        if not item.get("phoneHash"):
            continue
        result.phone_views += db.execute(conn, """
            INSERT INTO ops.phone_view_log (phone_hash, viewed_by, viewed_at, espo_log_id)
            VALUES (%s, %s, %s, %s) ON CONFLICT (espo_log_id) DO NOTHING
        """, (item["phoneHash"], item.get("createdById") or "?", parse_dt(item["createdAt"]), item["id"]))
    db.set_state(conn, job, last)


def run(settings: Settings | None = None, espo: EspoClient | None = None) -> SyncResult:
    settings = settings or load_settings()
    espo = espo or job_client(settings)
    result = SyncResult()
    with db.connect(settings.dsn) as conn:
        status_keys = {r["code"]: r["lead_status_key"]
                       for r in db.fetch_all(conn, "SELECT code, lead_status_key FROM dw.dim_lead_status")}
        brokers = Brokers(conn, espo)
        sync_status_logs(conn, espo, brokers, status_keys, result)
        conn.commit()
        sync_verified_groups(conn, espo, result)
        conn.commit()
        sync_phone_views(conn, espo, result)
    log.info("sync_status: %s", result)
    return result
