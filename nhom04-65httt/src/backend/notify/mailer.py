"""Gửi email HTML qua SMTP (dùng chung cho email cảnh báo và email khuyến nghị).

Đặt MAIL_PREVIEW_DIR để ghi email ra file .html thay vì gửi (kiểm thử, demo).
Mọi giá trị đưa vào HTML đều phải qua esc().
"""
from __future__ import annotations

import html
import logging
import re
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Iterable

log = logging.getLogger(__name__)

STYLE = (
    "body{font-family:Segoe UI,Arial,sans-serif;color:#1f2933;font-size:14px}"
    "h1{font-size:20px}h2{font-size:16px;margin:20px 0 6px}"
    "table{border-collapse:collapse;width:100%;margin-bottom:8px}"
    "th,td{border:1px solid #d9dee3;padding:6px 8px;text-align:left;vertical-align:top}"
    "th{background:#f1f4f7}td.num{text-align:right;white-space:nowrap}"
    ".muted{color:#6b7785;font-size:12px}"
)


def esc(value) -> str:
    return html.escape("" if value is None else str(value))


def money(value) -> str:
    """7500000 -> '7,5 tr'"""
    if value is None:
        return ""
    return f"{float(value) / 1e6:.1f} tr".replace(".", ",")


def table(headers: list[str], rows: Iterable[list], numeric: Iterable[int] = ()) -> str:
    """rows: các ô đã escape sẵn (cho phép chứa link)."""
    rows = list(rows)
    if not rows:
        return '<p class="muted">Không có mục nào.</p>'
    numeric = set(numeric)
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f'<td class="num">{c}</td>' if i in numeric else f"<td>{c}</td>"
                         for i, c in enumerate(row)) + "</tr>"
        for row in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def link(url: str | None, label: str) -> str:
    if not url or not re.match(r"^https?://", url):
        return esc(label) if not url else ""
    return f'<a href="{esc(url)}">{esc(label)}</a>'


def page(title: str, sections: list[str], footer: str = "") -> str:
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{STYLE}</style></head><body>"
            f"<h1>{esc(title)}</h1>{''.join(sections)}"
            f"<p class='muted'>Email tự động từ hệ thống HTKDTM nhóm 4. {footer}</p></body></html>")


def send(settings, to: list[str], subject: str, html_body: str) -> bool:
    to = [t for t in to if t]
    if not to:
        log.info("Bỏ qua email '%s': không có người nhận", subject)
        return False

    if settings.mail_preview_dir:
        Path(settings.mail_preview_dir).mkdir(parents=True, exist_ok=True)
        name = re.sub(r"[^A-Za-z0-9_.-]+", "_", f"{subject}__{to[0]}")[:150] + ".html"
        Path(settings.mail_preview_dir, name).write_text(html_body, encoding="utf-8")
        log.info("Đã ghi email xem trước %s", name)
        return True

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.mail_from
    msg["To"] = ", ".join(to)
    msg.set_content("Email này cần trình đọc hỗ trợ HTML.")
    msg.add_alternative(html_body, subtype="html")
    # 465 = SSL ngay từ đầu (SMTPS); 587 = STARTTLS (mặc định, vd smtp.gmail.com)
    smtp_cls = smtplib.SMTP_SSL if settings.smtp_port == 465 else smtplib.SMTP
    with smtp_cls(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
        if settings.smtp_starttls and smtp_cls is smtplib.SMTP:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password or "")
        smtp.send_message(msg)
    log.info("Đã gửi '%s' tới %s", subject, to)
    return True
