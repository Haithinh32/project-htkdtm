"""Crawler Chợ Tốt qua API JSON công khai gateway.chotot.com (httpx, ~1 request/giây).

API không chính thức, có thể đổi bất kỳ lúc nào: luôn lưu bản thô trước khi xử lý.
SĐT trên Chợ Tốt bị che; KHÔNG tìm cách lấy số đầy đủ.

Chạy (từ src/backend):
    python -m crawler.chotot --max-pages 2    # nạp tăng dần
    python -m crawler.chotot --all            # lấy đến trang cuối
"""
import argparse
import time

import httpx

import db
from config import settings
from crawler.storage import BlockedError, CrawlRun, check_blocked, is_known, save_listing, save_poster

SOURCE = "chotot"
API_URL = "https://gateway.chotot.com/v1/public/ad-listing"
PAGE_SIZE = 20
REQUEST_DELAY = 1.0
HANOI_REGION = 12000
# 1010 căn hộ/chung cư, 1020 nhà ở, 1050 phòng trọ (bỏ 1030 văn phòng/mặt bằng, 1040 đất)
RENTAL_CATEGORIES = {1010, 1020, 1050}

# Chỉ lưu trường cần cho phân tích và liên hệ.
# Không lưu "date": chữ thời gian tương đối ("5 phút trước") đổi sau mỗi lần gọi API, làm payload_hash đổi
# nên mỗi lượt thu thập lưu thêm một phiên bản của mọi tin dù tin không đổi. Ngày đăng lấy từ list_time.
LISTING_FIELDS = (
    "ad_id", "list_id", "list_time", "subject", "body", "category", "category_name",
    "type", "price", "price_string", "size", "living_size", "rooms", "toilets", "floors",
    "deposit", "house_type", "furnishing_sell", "region_name", "area_name", "area_v2",
    "ward_name", "ward_name_v3", "street_name", "latitude", "longitude", "number_of_images",
    "company_ad", "account_id", "account_oid", "full_name", "is_sticky",
)


def listing_payload(ad: dict) -> dict:
    payload = {k: ad.get(k) for k in LISTING_FIELDS if k in ad}
    payload["url"] = f"https://www.chotot.com/{ad['list_id']}.htm"
    return payload


def poster_payload(ad: dict) -> dict:
    seller = ad.get("seller_info") or {}
    return {
        "account_id": ad.get("account_id"),
        "account_oid": ad.get("account_oid"),
        "full_name": (seller.get("full_name") or ad.get("full_name") or "").strip() or None,
        "live_ads": seller.get("live_ads"),
        "sold_ads": seller.get("sold_ads"),
        "company_ad": bool(ad.get("company_ad")),
        "has_shop": ad.get("shop") is not None,
    }


def fetch_page(client: httpx.Client, offset: int) -> list[dict]:
    resp = client.get(
        API_URL,
        params={
            "region_v2": HANOI_REGION,
            "cg": 1000,
            "st": "u",                 # u = cho thuê
            "limit": PAGE_SIZE,
            "o": offset,
            "key_param_included": "true",
        },
    )
    check_blocked(resp.status_code, resp.text if resp.status_code != 200 else "")
    resp.raise_for_status()
    return resp.json().get("ads", [])


def run(max_pages: int | None = 2, all_pages: bool = False) -> None:
    headers = {"User-Agent": settings.user_agent, "Accept": "application/json"}
    with db.connect() as conn, CrawlRun(conn, SOURCE) as crawl, httpx.Client(
        headers=headers, timeout=20
    ) as client:
        page = -1
        seen_in_run: set = set()
        while max_pages is None or page + 1 < max_pages:
            page += 1
            if page:
                time.sleep(REQUEST_DELAY)
            try:
                ads = fetch_page(client, page * PAGE_SIZE)
            except httpx.HTTPStatusError:
                crawl.http_errors += 1
                raise
            if not ads:
                break
            # API có thể trả lại cùng một trang khi vượt giới hạn offset -> dừng
            page_ids = {ad.get("list_id") for ad in ads}
            if page_ids <= seen_in_run:
                print(f"[{SOURCE}] trang {page + 1} lặp lại, dừng")
                break
            seen_in_run |= page_ids

            n_new_on_page = 0
            for ad in ads:
                if ad.get("category") not in RENTAL_CATEGORIES or not ad.get("list_id"):
                    continue
                sid = str(ad["list_id"])
                if not is_known(conn, SOURCE, sid) and not ad.get("is_sticky"):
                    n_new_on_page += 1
                crawl.fetched += 1
                payload = listing_payload(ad)
                if save_listing(conn, crawl.run_id, SOURCE, sid, payload, url=payload["url"]):
                    crawl.new += 1
                if ad.get("account_id"):
                    save_poster(conn, crawl.run_id, SOURCE, ad["account_id"], poster_payload(ad))
            conn.commit()

            # Nạp tăng dần: tin sắp theo mới nhất (trừ tin ghim), cả trang đã có thì dừng
            if n_new_on_page == 0 and page > 0 and not all_pages:
                print(f"[{SOURCE}] trang {page + 1} toàn tin đã có, dừng")
                break


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Crawler Chợ Tốt – cho thuê Hà Nội")
    ap.add_argument("--max-pages", type=int, default=2)
    ap.add_argument("--all", action="store_true", help="lấy đến trang cuối, không dừng ở tin đã có")
    args = ap.parse_args()
    try:
        run(None if args.all else args.max_pages, all_pages=args.all)
    except BlockedError as e:  # CrawlRun đã ghi status = 'blocked'
        print(e)
