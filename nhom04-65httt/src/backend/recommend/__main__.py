"""python -m recommend [--no-email] [--no-crm] [--ref-date YYYY-MM-DD]   (trong thư mục src/backend)

Sinh khuyến nghị tuần, ghi lên lead trong EspoCRM, gửi email; in tóm tắt ra màn hình.
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date

from . import weekly


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="recommend")
    parser.add_argument("--no-email", action="store_true", help="không gửi email")
    parser.add_argument("--no-crm", action="store_true", help="không ghi lên EspoCRM")
    parser.add_argument("--ref-date", type=date.fromisoformat, help="mốc tính 7 ngày (mặc định: ngày có dữ liệu mới nhất)")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    reco = weekly.run(ref=args.ref_date, update_crm=not args.no_crm, send_email=not args.no_email)
    print(f"Lead nên gọi trước: {len(reco.all_call_first())} | khu vực nóng: {len(reco.hot_wards)} | "
          f"tin giá bất thường: {len(reco.anomalies)} | lead bị bỏ quên: {len(reco.stale_leads)}")
    for w in reco.hot_wards:
        print(f"  + {w['ward_name']}: {w['owner_prev']} -> {w['owner_now']} tin chính chủ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
