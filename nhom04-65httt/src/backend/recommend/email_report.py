"""Phase 6/7 (Lộc): email khuyến nghị hằng tuần.

- Mỗi môi giới: lead của mình nên gọi trước, lead bị bỏ quên, khu vực nên tập trung, tin giá bất thường.
- Trưởng nhóm (LEADER_EMAIL_TO): lead chưa giao nên giao trước, lead bị bỏ quên của cả nhóm,
  chuyển đổi theo môi giới, khu vực nóng, tin giá bất thường.
"""
from __future__ import annotations

import logging

from crm.espo_client import EspoClient
from crm.settings import Settings
from notify import mailer
from notify.mailer import esc, money

log = logging.getLogger(__name__)


def lead_link(settings: Settings, lead_id: str) -> str:
    # địa chỉ trình duyệt mở được (không phải tên service Docker http://espocrm)
    base = settings.espo_public_url or settings.espo_url
    return mailer.link(f"{base}/#Lead/view/{lead_id}", "Mở lead")


def section_call_first(settings: Settings, rows: list[dict], title: str) -> str:
    return f"<h2>{esc(title)}</h2>" + mailer.table(
        ["#", "Phường", "Loại hình", "Điểm", "Giá", "% trung vị", "Trạng thái", ""],
        ([r["rank"], esc(r["ward_name"]), esc(r["property_type"]), f"{float(r['owner_score'] or 0):.0f}",
          money(r["price_vnd"]), esc(r["pct_of_median"]), esc(r["status_name"]),
          lead_link(settings, r["espo_lead_id"])] for r in rows),
        numeric={0, 3, 4, 5})


def section_hot_wards(rows: list[dict]) -> str:
    return "<h2>Khu vực nên tập trung khai thác</h2>" + mailer.table(
        ["Phường", "Quận cũ", "Tin chính chủ 7 ngày qua", "7 ngày trước đó", "Tăng"],
        ([esc(r["ward_name"]), esc(r["old_district"]), r["owner_now"], r["owner_prev"], f"+{r['delta']}"]
         for r in rows),
        numeric={2, 3, 4})


def section_anomalies(rows: list[dict]) -> str:
    return "<h2>Tin giá thấp bất thường (có thể là tin mồi)</h2>" + mailer.table(
        ["Phường", "Loại hình", "Giá", "Trung vị", "% trung vị", "Nguồn", ""],
        ([esc(r["ward_name"]), esc(r["property_type"]), money(r["price_vnd"]), money(r["median_price"]),
          f"{esc(r['pct_of_median'])}%", esc(r["source_name"]), mailer.link(r.get("url"), "Xem tin")]
         for r in rows),
        numeric={2, 3, 4})


def section_stale(settings: Settings, rows: list[dict], show_broker: bool) -> str:
    head = (["Môi giới"] if show_broker else []) + ["Phường", "Điểm", "Số ngày ở trạng thái Mới", ""]
    offset = 1 if show_broker else 0
    return "<h2>Lead ở trạng thái Mới quá lâu</h2>" + mailer.table(
        head,
        (([esc(r["broker_name"])] if show_broker else []) +
         [esc(r["ward_name"]), f"{float(r['owner_score'] or 0):.0f}", esc(r["days_in_status"]),
          lead_link(settings, r["espo_lead_id"])] for r in rows),
        numeric={offset + 1, offset + 2})


def section_conversion(rows: list[dict]) -> str:
    return "<h2>Chuyển đổi theo môi giới</h2>" + mailer.table(
        ["Môi giới", "Nhóm", "Lead", "Đã liên hệ", "Đã ký gửi", "Tỉ lệ chuyển đổi"],
        ([esc(r["broker_name"]), esc(r["team_name"]), r["leads"], r["contacted"], r["converted"],
          "" if r["conversion_rate"] is None else f"{float(r['conversion_rate']) * 100:.1f}%"] for r in rows),
        numeric={2, 3, 4, 5})


def footer(settings: Settings) -> str:
    url = settings.report_url or settings.superset_public_url or settings.superset_url
    return f"Dashboard: {mailer.link(url, url)}"


def render_broker(settings: Settings, broker_name: str, data: dict) -> str:
    return mailer.page(f"Khuyến nghị tuần cho {broker_name}", [
        section_call_first(settings, data["call_first"], "Lead nên gọi trước"),
        section_stale(settings, data["stale_leads"], show_broker=False),
        section_hot_wards(data["hot_wards"]),
        section_anomalies(data["anomalies"]),
    ], footer(settings))


def render_leader(settings: Settings, reco) -> str:
    return mailer.page("Tổng hợp khuyến nghị tuần (trưởng nhóm)", [
        section_call_first(settings, reco.call_first.get(None, []), "Lead mới chưa giao, nên giao trước"),
        section_stale(settings, reco.stale_leads, show_broker=True),
        section_conversion(reco.conversion),
        section_hot_wards(reco.hot_wards),
        section_anomalies(reco.anomalies),
    ], footer(settings))


def _send(settings: Settings, to: list[str], subject: str, body: str, failed: list[str]) -> int:
    """Lỗi SMTP với một người nhận không làm mất email của những người còn lại."""
    try:
        return int(mailer.send(settings, to, subject, body))
    except Exception as exc:
        log.error("Gửi email '%s' tới %s lỗi: %s", subject, to, exc)
        failed.extend(to)
        return 0


def send_all(settings: Settings, espo: EspoClient, reco) -> int:
    week = reco.ref_date.strftime("%d/%m/%Y")
    sent = 0
    failed: list[str] = []
    for uid in sorted(reco.broker_ids()):
        try:
            user = espo.get(f"User/{uid}")
        except Exception as exc:          # môi giới đã bị xóa / dữ liệu giả
            log.warning("Không lấy được thông tin môi giới %s: %s", uid, exc)
            continue
        if user.get("emailAddress"):
            name = user.get("name") or user.get("userName") or uid
            sent += _send(settings, [user["emailAddress"]], f"[HTKDTM] Khuyến nghị tuần {week}",
                          render_broker(settings, name, reco.for_broker(uid)), failed)
        else:
            log.warning("Môi giới %s chưa có email trong EspoCRM, bỏ qua", uid)
    if settings.leader_email_to:
        sent += _send(settings, settings.leader_email_to, f"[HTKDTM] Tổng hợp tuần {week}",
                      render_leader(settings, reco), failed)
    else:
        log.warning("Chưa đặt LEADER_EMAIL_TO trong .env: không gửi email tổng hợp cho trưởng nhóm")
    if failed:                            # báo lỗi để job bị đánh dấu thất bại và quản trị nhận cảnh báo
        raise RuntimeError(f"Gửi email lỗi cho {len(failed)} người nhận (đã gửi được {sent})")
    return sent
