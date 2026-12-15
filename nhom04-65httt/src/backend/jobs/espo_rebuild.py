"""Rebuild EspoCRM qua REST API (thay cho `docker compose exec espocrm php command.php rebuild`).

Cần sau khi tạo mới container EspoCRM: nạp phần tùy biến mount từ src/backend/crm/espocrm
(trường lead, quyền, hook, nút "Liên hệ"). Lần đầu EspoCRM mất 1-2 phút cài đặt nên đợi tối đa
WAIT_SECONDS.

Đặt luôn siteUrl = ESPOCRM_SITE_URL (http://localhost:8090/crm khi chạy trong cổng) để link trong
email và thông báo của EspoCRM mở đúng CRM nằm trong cổng. EspoCRM chỉ đọc biến này lúc cài lần đầu.

    python -m jobs.espo_rebuild
"""
from __future__ import annotations

import os
import sys
import time

import requests

from crm.espo_client import EspoClient, EspoError
from crm.settings import load_settings

WAIT_SECONDS = 300


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    st = load_settings()
    espo = EspoClient(st.espo_url, username=st.espo_admin_user, password=st.espo_admin_password, timeout=300)
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        try:
            espo.get("App/user")
            break
        except (requests.ConnectionError, requests.Timeout, EspoError) as exc:
            if isinstance(exc, EspoError) and exc.status in (401, 403):
                print(f"Sai tài khoản quản trị EspoCRM (ESPOCRM_ADMIN_USERNAME / PASSWORD): {exc}")
                return 2
            if time.monotonic() > deadline:
                print(f"EspoCRM chưa sẵn sàng sau {WAIT_SECONDS} giây: {exc}")
                return 1
            print(f"Đợi EspoCRM khởi động ({st.espo_url})...")
            time.sleep(10)
    espo.request("POST", "Admin/rebuild")
    print("Đã rebuild EspoCRM")
    site_url = os.environ.get("ESPOCRM_SITE_URL", "").rstrip("/")
    if site_url:
        espo.request("PUT", "Settings", json={"siteUrl": site_url})
        print(f"Địa chỉ CRM (siteUrl): {site_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
