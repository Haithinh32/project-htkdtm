"""Chạy toàn bộ thu thập; nguồn nào lỗi/bị chặn/không lấy được tin thì nạp bản lưu thật thay thế.

    python -m crawler.run_all               # crawl cả hai nguồn, dự phòng bằng bản lưu
    python -m crawler.run_all --offline     # không crawl, chỉ nạp bản lưu
    python -m crawler.run_all --etl         # xong thì chạy luôn ETL
"""
import argparse
import logging

import db
from crawler import chotot, phongtro123, snapshot

log = logging.getLogger(__name__)

CRAWLERS = {
    # Chợ Tốt chạy trước: Scrapy (Phongtro123) giữ reactor đến hết tiến trình
    "chotot": lambda pages: chotot.run(max_pages=pages),
    "phongtro123": lambda pages: phongtro123.run(max_pages=pages, detail_limit=40),
}


def last_run_ok(source: str) -> bool:
    """Lượt crawl gần nhất của nguồn có thành công và lấy được tin không."""
    with db.connect() as conn:
        row = conn.execute(
            "SELECT status, items_fetched FROM ops.crawl_run WHERE source = %s "
            "ORDER BY run_id DESC LIMIT 1",
            (source,),
        ).fetchone()
    return bool(row) and row["status"] == "success" and row["items_fetched"] > 0


def fallback(source: str, reason: str) -> None:
    if not snapshot.has_snapshot():
        print(f"[{source}] {reason}; KHÔNG có bản lưu trong {snapshot.DATA_DIR}")
        return
    added = snapshot.import_(source=source)
    print(f"[{source}] {reason} -> nạp bản lưu thật: {added}")


def main(pages: int, offline: bool, run_etl: bool) -> None:
    for source, crawl in CRAWLERS.items():
        if offline:
            fallback(source, "chế độ offline")
            continue
        try:
            crawl(pages)
        except Exception as e:  # mất mạng, DNS, API đổi... (bị chặn đã được ghi 'blocked')
            print(f"[{source}] lỗi khi crawl: {type(e).__name__}: {e}")
        if not last_run_ok(source):
            fallback(source, "crawl không lấy được tin")
    if run_etl:
        from etl import load
        print(load.run())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-pages", type=int, default=2)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--etl", action="store_true")
    args = ap.parse_args()
    main(args.max_pages, args.offline, args.etl)
