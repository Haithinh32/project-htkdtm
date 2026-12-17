"""Hàm xóa lead phía CRM cho job xóa dữ liệu theo hạn (phase 7, src/backend/jobs/retention.py của Thịnh).

EspoCRM chỉ xóa "mềm" (đánh dấu deleted), nên trước khi xóa phải ghi đè các trường
cá nhân để số điện thoại, tên thật không còn trong CSDL của CRM.
Lịch sử dw.fact_lead_activity không chứa dữ liệu cá nhân nên được giữ cho KPI.

Ví dụ trong retention.py:
    from crm import lead_admin
    lead_admin.delete_expired_leads()                 # lead không chuyển đổi quá LEAD_RETENTION_DAYS
    lead_admin.delete_leads_by_phone_hash(phone_hash)  # khi ops.contact.delete_requested_at được đặt
"""
from __future__ import annotations

import logging

from . import db
from .espo_client import EspoClient, EspoError, job_client
from .settings import Settings, load_settings

log = logging.getLogger(__name__)

PII_BLANK = {
    "firstName": None, "lastName": "(đã xóa)", "phoneNumber": None, "emailAddress": None,
    "phoneHash": None, "listingUrls": None, "expiredListingUrls": None, "description": None, "ownerReason": None,
    "recommendationNote": None,
}

# Lead chưa từng "Đã ký gửi", tạo quá hạn và không đổi trạng thái trong cùng khoảng hạn
EXPIRED_SQL = """
SELECT m.espo_lead_id
FROM ops.crm_lead_map m
LEFT JOIN LATERAL (
    SELECT max(a.changed_at) AS last_change,
           bool_or(s.code IN ('da_ky_gui', 'da_cho_thue')) AS converted
    FROM dw.fact_lead_activity a
    JOIN dw.dim_lead_status s ON s.lead_status_key = a.to_status_key
    WHERE a.espo_lead_id = m.espo_lead_id
) act ON TRUE
WHERE m.created_at < now() - make_interval(days => %(days)s)
  AND coalesce(act.last_change, m.created_at) < now() - make_interval(days => %(days)s)
  AND NOT coalesce(act.converted, FALSE)
"""


def wipe_and_delete(espo: EspoClient, lead_id: str) -> None:
    try:
        espo.update("Lead", lead_id, PII_BLANK)
        espo.remove("Lead", lead_id)
    except EspoError as exc:
        if exc.status != 404:          # đã bị xóa trong CRM thì coi như xong
            raise


def delete_expired_leads(settings: Settings | None = None, espo: EspoClient | None = None) -> int:
    settings = settings or load_settings()
    espo = espo or job_client(settings)
    done = 0
    with db.connect(settings.dsn) as conn:
        for row in db.fetch_all(conn, EXPIRED_SQL, {"days": settings.lead_retention_days}):
            try:
                wipe_and_delete(espo, row["espo_lead_id"])
                db.execute(conn, "DELETE FROM ops.crm_lead_map WHERE espo_lead_id = %s", (row["espo_lead_id"],))
                conn.commit()
                done += 1
            except Exception as exc:
                conn.rollback()
                log.warning("Không xóa được lead %s: %s", row["espo_lead_id"], exc)
    log.info("Đã xóa %s lead quá hạn %s ngày", done, settings.lead_retention_days)
    return done


def delete_leads_by_phone_hash(phone_hash: str, settings: Settings | None = None,
                               espo: EspoClient | None = None) -> int:
    """Xóa mọi lead của một số điện thoại (chủ nhà yêu cầu xóa)."""
    settings = settings or load_settings()
    espo = espo or job_client(settings)
    phone_hash = phone_hash.strip()
    with db.connect(settings.dsn) as conn:
        ids = {r["espo_lead_id"] for r in db.fetch_all(
            conn, "SELECT espo_lead_id FROM ops.crm_lead_map WHERE phone_hash = %s", (phone_hash,))}
        ids |= {lead["id"] for lead in espo.iter_all(
            "Lead", where=[{"type": "equals", "attribute": "phoneHash", "value": phone_hash}], select=["id"])}
        for lead_id in ids:
            wipe_and_delete(espo, lead_id)
        db.execute(conn, "DELETE FROM ops.crm_lead_map WHERE phone_hash = %s", (phone_hash,))
    return len(ids)
