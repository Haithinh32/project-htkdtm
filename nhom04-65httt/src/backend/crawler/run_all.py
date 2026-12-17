"""Chạy toàn bộ thu thập; nguồn nào lỗi/bị chặn/không lấy được tin thì nạp bản lưu thật thay thế.

    python -m crawler.run_all                  # crawl cả hai nguồn (tăng dần), dự phòng bằng bản lưu
    python -m crawler.run_all --full-if-new    # nguồn chưa có dữ liệu thô thì lấy TOÀN BỘ các trang
    python -m crawler.run_all --all            # lấy toàn bộ các trang của cả hai nguồn
    python -m crawler.run_all --offline        # không crawl, chỉ nạp bản lưu
    python -m crawler.run_all --etl            # xong thì chạy luôn ETL

Thứ tự dữ liệu: thu thập thật là nguồn chính. Nguồn nào không lấy được tin thì nạp bản lưu dữ liệu thô
(src/database/data, nếu máy có). Kho ẩn danh src/database/fallback/dw_snapshot.sql.gz chỉ là dự phòng
cuối, do bước `etl.dw_snapshot import --if-empty` nạp khi kho vẫn trống sau ETL.
"""
import argparse
import logging

import db
from crawler import chotot, phongtro123, snapshot

log = logging.getLogger(__name__)

CRAWLERS = {
    # Chợ Tốt chạy trước: Scrapy (Phongtro123) giữ reactor đến hết tiến trình.
    # full=True: lấy đến trang cuối, không dừng ở trang toàn tin đã có.
    "chotot": lambda pages, full: chotot.run(max_pages=None if full else pages, all_pages=full),
    "phongtro123": lambda pages, full: phongtro123.run(max_pages=None if full else pages, detail_limit=40,
                                                      all_pages=full),
}


def has_raw(source: str) -> bool:
    """Nguồn đã có dữ liệu thô trên máy này chưa (chưa có thì lần thu thập đầu lấy toàn bộ)."""
    with db.connect() as conn:
        return conn.execute("SELECT 1 FROM raw.listing_raw WHERE source = %s LIMIT 1", (source,)).fetchone() is not None


def last_run_ok(source: str) -> bool:
    """Lượt crawl gần nhất của nguồn có thành công và lấy được tin không."""
    with db.connect() as conn:
        row = conn.execute(
            "SELECT status, items_fetched FROM ops.crawl_run WHERE source = %s "
            "ORDER BY run_id DESC LIMIT 1",
            (source,),
        ).fetchone()
    return bool(row) and row["status"] == "success" and row["items_fetched"] > 0


def fallback(source: str, reason: str) -> bool:
    """Dự phòng 1: bản lưu dữ liệu thô thật (src/database/data). Trả về True nếu đã nạp."""
    if not snapshot.has_snapshot():
        print(f"[{source}] {reason}; KHÔNG có bản lưu dữ liệu thô trong {snapshot.DATA_DIR}")
        return False
    added = snapshot.import_(source=source)
    print(f"[{source}] {reason} -> nạp bản lưu dữ liệu thô: {added}")
    return True


def dw_has_source(source: str) -> bool:
    with db.connect() as conn:
        return conn.execute(
            "SELECT 1 FROM dw.fact_listing f JOIN dw.dim_source s USING (source_key) WHERE s.code = %s LIMIT 1",
            (source,)).fetchone() is not None


def dw_fallback(failed: list[str]) -> None:
    """Dự phòng 2 (cuối cùng): kho ẩn danh, chỉ cho nguồn không thu thập được VÀ kho chưa có tin thật nào
    của nguồn đó (máy mới gặp mất mạng / nguồn lỗi). Lượt định kỳ lỡ lỗi trên máy đã có dữ liệu thì không nạp,
    để không trộn dữ liệu cũ vào dữ liệu thật."""
    from etl import dw_snapshot
    need = [s for s in failed if not dw_has_source(s)]
    if not need:
        return
    if set(need) == set(CRAWLERS):
        with db.connect() as conn:
            empty = conn.execute("SELECT NOT EXISTS (SELECT 1 FROM dw.fact_listing) AS e").fetchone()["e"]
        if empty:
            print("[dự phòng] Không thu thập được nguồn nào -> nạp toàn bộ kho ẩn danh")
            print(dw_snapshot.import_())
            return
    for s in need:
        print(dw_snapshot.import_source(s))


def main(pages: int, offline: bool, run_etl: bool, full: bool = False, full_if_new: bool = False) -> None:
    failed: list[str] = []          # nguồn không thu thập được và không có bản lưu dữ liệu thô
    for source, crawl in CRAWLERS.items():
        if offline:
            if not fallback(source, "chế độ offline"):
                failed.append(source)
            continue
        full_source = full or (full_if_new and not has_raw(source))
        print(f"[{source}] " + ("thu thập TOÀN BỘ các trang (chưa có dữ liệu thô)" if full_source
                                else f"thu thập tăng dần, tối đa {pages} trang"), flush=True)
        try:
            crawl(pages, full_source)
        except Exception as e:  # mất mạng, DNS, API đổi... (bị chặn đã được ghi 'blocked')
            print(f"[{source}] lỗi khi crawl: {type(e).__name__}: {e}")
        if last_run_ok(source):
            if full_source:
                # Lần đầu có dữ liệu thật của nguồn: bỏ tin dự phòng (nạp từ kho ẩn danh) không có dữ liệu thô
                from etl import dw_snapshot
                n = dw_snapshot.purge_source(source)
                if n:
                    print(f"[{source}] đã có dữ liệu thật -> xóa {n} tin dự phòng từ kho ẩn danh")
        elif not fallback(source, "crawl không lấy được tin (mất mạng / nguồn lỗi / bị chặn)"):
            failed.append(source)
    if failed:
        dw_fallback(failed)
    if run_etl:
        from etl import load
        print(load.run())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-pages", type=int, default=2)
    ap.add_argument("--all", action="store_true", help="lấy toàn bộ các trang của cả hai nguồn")
    ap.add_argument("--full-if-new", action="store_true",
                    help="nguồn chưa có dữ liệu thô trên máy thì lấy toàn bộ các trang, còn lại tăng dần")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--etl", action="store_true")
    args = ap.parse_args()
    main(args.max_pages, args.offline, args.etl, full=args.all, full_if_new=args.full_if_new)
