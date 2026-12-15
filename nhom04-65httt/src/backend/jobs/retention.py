"""Phase 7 (Thịnh): xóa dữ liệu cá nhân theo hạn và theo yêu cầu.

Đề cương mục 5.4: "Lead không chuyển đổi sẽ tự xóa sau 90 ngày; xóa ngay khi chủ nhà yêu cầu;
xóa toàn bộ dữ liệu thật sau khi kết thúc đồ án."

    python -m jobs.retention run                       # job hằng đêm (scheduler gọi)
    python -m jobs.retention request-delete 0912345678 # chủ nhà yêu cầu xóa (nhập SĐT hoặc phone_hash)
    python -m jobs.retention purge-all --xac-nhan XOA-HET   # kết thúc đồ án: xóa toàn bộ dữ liệu thật

Job hằng đêm:
1. Lead không chuyển đổi quá LEAD_RETENTION_DAYS (mặc định 90) -> xóa trong EspoCRM (crm.lead_admin của Lộc).
2. SĐT đã yêu cầu xóa (ops.contact.delete_requested_at) -> xóa lead, xóa bản mã hóa SĐT, tên người đăng
   và dữ liệu thô của người đó. Dòng ops.contact vẫn giữ phone_hash + mốc yêu cầu để lần thu thập sau
   KHÔNG tạo lại lead (push_leads bỏ qua số đã yêu cầu xóa).
3. SĐT không còn xuất hiện quá hạn và không gắn lead nào -> xóa khỏi ops.contact.

Kho dw chỉ có phone_hash nên các bảng fact vẫn giữ để tính KPI.
"""
from __future__ import annotations

import argparse
import logging
import re
import sys

import db
from config import settings as etl_settings
from etl.phone import normalize_phone, phone_hash

log = logging.getLogger(__name__)

HASH_RE = re.compile(r"^[0-9a-f]{64}$")

# Người đăng (dw) gắn với các SĐT đã yêu cầu xóa
FLAGGED_POSTERS_SQL = """
SELECT p.poster_key, p.source_poster_id, s.code AS source
FROM dw.dim_poster p
JOIN dw.dim_source s ON s.source_key = p.source_key
JOIN ops.contact c   ON c.phone_hash = p.phone_hash
WHERE c.delete_requested_at IS NOT NULL
"""


def _retention_days() -> int:
    from crm.settings import load_settings
    return load_settings().lead_retention_days


# ------------------------------------------------------------------ CRM
def delete_crm_leads(phone_hashes: list[str]) -> tuple[int, int]:
    """(số lead quá hạn đã xóa, số lead theo yêu cầu đã xóa). Thiếu cấu hình EspoCRM thì bỏ qua."""
    try:
        from crm import lead_admin
        from crm.settings import load_settings
        crm_settings = load_settings()
        if not (crm_settings.espo_api_key or crm_settings.espo_admin_user):
            log.warning("Chưa cấu hình EspoCRM (ESPOCRM_API_KEY): bỏ qua bước xóa lead trong CRM")
            return 0, 0
        expired = lead_admin.delete_expired_leads(crm_settings)
        requested = sum(lead_admin.delete_leads_by_phone_hash(h, crm_settings) for h in phone_hashes)
        return expired, requested
    except Exception as exc:   # CRM lỗi không được chặn phần xóa trong kho
        log.error("Xóa lead trong EspoCRM lỗi: %s", exc)
        return 0, 0


# ------------------------------------------------------------------ Kho
def wipe_requested(conn) -> dict:
    """Xóa dữ liệu cá nhân của các SĐT đã yêu cầu xóa (chạy lại nhiều lần không sao)."""
    posters = conn.execute(FLAGGED_POSTERS_SQL).fetchall()
    keys = [p["poster_key"] for p in posters]
    out = {"posters": len(keys), "raw_listing": 0, "raw_poster": 0}
    if keys:
        conn.execute("UPDATE dw.dim_poster SET display_name = NULL WHERE poster_key = ANY(%s)", (keys,))
        # Dữ liệu thô chứa SĐT và tên: xóa các tin của người đăng này
        out["raw_listing"] = conn.execute(
            """
            DELETE FROM raw.listing_raw r
            USING dw.fact_listing f, dw.dim_source s
            WHERE f.poster_key = ANY(%s) AND s.source_key = f.source_key
              AND r.source = s.code AND r.source_id = f.source_listing_id
            """,
            (keys,),
        ).rowcount
        ids = [(p["source"], p["source_poster_id"]) for p in posters if p["source_poster_id"]]
        for source, pid in ids:
            out["raw_poster"] += conn.execute(
                "DELETE FROM raw.poster_raw WHERE source = %s AND source_poster_id = %s", (source, pid)
            ).rowcount
    # Bỏ bản mã hóa SĐT, chỉ giữ phone_hash + mốc yêu cầu làm danh sách chặn
    out["contacts"] = conn.execute(
        "UPDATE ops.contact SET phone_enc = ''::bytea "
        "WHERE delete_requested_at IS NOT NULL AND phone_enc <> ''::bytea"
    ).rowcount
    return out


def delete_stale_contacts(conn, days: int) -> int:
    """SĐT không còn thấy quá hạn, không có lead, không nằm trong danh sách chặn -> xóa."""
    return conn.execute(
        """
        DELETE FROM ops.contact c
        WHERE c.delete_requested_at IS NULL
          AND c.last_seen_at < now() - make_interval(days => %s)
          AND NOT EXISTS (SELECT 1 FROM ops.crm_lead_map m WHERE m.phone_hash = c.phone_hash)
        """,
        (days,),
    ).rowcount


def run() -> dict:
    """Job hằng đêm."""
    days = _retention_days()
    with db.connect() as conn:
        flagged = [r["phone_hash"] for r in conn.execute(
            "SELECT phone_hash FROM ops.contact WHERE delete_requested_at IS NOT NULL "
            "AND phone_enc <> ''::bytea").fetchall()]
    expired, requested = delete_crm_leads(flagged)
    with db.connect() as conn, conn.transaction():
        result = wipe_requested(conn)
        result["stale_contacts"] = delete_stale_contacts(conn, days)
    result.update(crm_expired=expired, crm_requested=requested, retention_days=days)
    log.info("retention: %s", result)
    return result


def to_hash(value: str) -> str:
    value = value.strip()
    if HASH_RE.match(value):
        return value
    phone = normalize_phone(value)
    if not phone:
        raise ValueError("Không nhận ra số điện thoại Việt Nam hoặc phone_hash")
    return phone_hash(phone)


def request_delete(value: str) -> dict:
    """Chủ nhà yêu cầu xóa: đánh dấu rồi xóa ngay, không đợi đến đêm."""
    h = to_hash(value)
    with db.connect() as conn, conn.transaction():
        conn.execute(
            """
            INSERT INTO ops.contact (phone_hash, phone_enc, delete_requested_at)
            VALUES (%s, ''::bytea, now())
            ON CONFLICT (phone_hash) DO UPDATE
                SET delete_requested_at = COALESCE(ops.contact.delete_requested_at, now())
            """,
            (h,),
        )
    _, n_leads = delete_crm_leads([h])
    with db.connect() as conn, conn.transaction():
        result = wipe_requested(conn)
    result["crm_requested"] = n_leads
    log.info("Đã xóa theo yêu cầu (hash %s...): %s", h[:8], result)
    return result


PURGE_CONFIRM = "XOA-HET"


def purge_all() -> dict:
    """Kết thúc đồ án: xóa toàn bộ dữ liệu thật (lead CRM, SĐT mã hóa, tên, dữ liệu thô).

    Giữ lại khung kho dw ẩn danh (chỉ phone_hash). Bản lưu src/database/data/ là file trên máy,
    phải tự xóa tay.
    """
    from crm import lead_admin
    from crm.espo_client import job_client
    from crm.settings import load_settings

    n_leads = 0
    try:
        crm_settings = load_settings()
        espo = job_client(crm_settings)
        with db.connect() as conn:
            ids = [r["espo_lead_id"] for r in conn.execute("SELECT espo_lead_id FROM ops.crm_lead_map").fetchall()]
        for lead_id in ids:
            lead_admin.wipe_and_delete(espo, lead_id)
            n_leads += 1
    except Exception as exc:
        log.error("Xóa lead trong EspoCRM lỗi (%s lead đã xóa): %s", n_leads, exc)
        raise
    with db.connect() as conn, conn.transaction():
        conn.execute("TRUNCATE ops.crm_lead_map, ops.phone_view_log, ops.contact")
        conn.execute("TRUNCATE raw.listing_raw, raw.listing_seen, raw.poster_raw")
        conn.execute("UPDATE dw.dim_poster SET display_name = NULL WHERE display_name IS NOT NULL")
    log.info("Đã xóa toàn bộ dữ liệu thật: %s lead CRM, raw.*, ops.contact, tên người đăng", n_leads)
    return {"crm_leads": n_leads}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jobs.retention", description="Xóa dữ liệu cá nhân theo hạn / theo yêu cầu")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="job hằng đêm")
    sub.add_parser("request-delete", help="chủ nhà yêu cầu xóa").add_argument("phone_or_hash")
    sub.add_parser("purge-all", help="xóa toàn bộ dữ liệu thật khi kết thúc đồ án").add_argument(
        "--xac-nhan", default="", help=f"gõ {PURGE_CONFIRM} để xác nhận")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not etl_settings.phone_hash_salt:
        print("Chưa đặt PHONE_HASH_SALT trong .env")
        return 2

    if args.cmd == "run":
        print(run())
    elif args.cmd == "request-delete":
        print(request_delete(args.phone_or_hash))
    elif args.cmd == "purge-all":
        if args.xac_nhan != PURGE_CONFIRM:
            print(f"Lệnh này xóa toàn bộ dữ liệu thật. Chạy lại với --xac-nhan {PURGE_CONFIRM}")
            return 2
        print(purge_all())
        print("Nhớ xóa tay thư mục src/database/data/ (bản lưu dữ liệu thô) trên mọi máy.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
