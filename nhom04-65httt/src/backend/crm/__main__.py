"""CLI phần CRM (chạy trong thư mục src/backend):

  python -m crm setup [--demo-users]   cấu hình team, role, API user (+ tài khoản demo)
  python -m crm push-leads             tạo / cập nhật lead từ ops.v_lead_candidates
  python -m crm sync                   đồng bộ trạng thái, nhóm thật, log xem SĐT về kho
  python -m crm delete-expired         xóa lead quá LEAD_RETENTION_DAYS
  python -m crm delete-phone <hash>    xóa lead của một SĐT (chủ nhà yêu cầu)
"""
from __future__ import annotations

import argparse
import logging
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="crm")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup").add_argument("--demo-users", action="store_true")
    sub.add_parser("push-leads")
    sub.add_parser("sync")
    sub.add_parser("delete-expired")
    sub.add_parser("delete-phone").add_argument("phone_hash")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if args.cmd == "setup":
        from . import setup_espocrm
        setup_espocrm.run(demo_users=args.demo_users)
    elif args.cmd == "push-leads":
        from . import push_leads
        result = push_leads.run()
        return 1 if result.failed else 0
    elif args.cmd == "sync":
        from . import sync_status
        sync_status.run()
    elif args.cmd == "delete-expired":
        from . import lead_admin
        lead_admin.delete_expired_leads()
    elif args.cmd == "delete-phone":
        from . import lead_admin
        print(f"Đã xóa {lead_admin.delete_leads_by_phone_hash(args.phone_hash)} lead")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
