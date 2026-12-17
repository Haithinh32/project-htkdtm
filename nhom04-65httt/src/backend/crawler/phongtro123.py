"""Crawler Phongtro123 (Scrapy).

- Trang danh mục Hà Nội sắp theo mới nhất, 20 tin/trang, đọc JSON-LD (Hostel).
- Nạp tăng dần: dừng khi cả một trang toàn tin đã có.
- Mở trang chi tiết cho tin mới (tối đa --detail-limit tin/lượt) để lấy giá, diện tích,
  ngày đăng, mô tả đầy đủ và người đăng (ID, tên, số tin, ngày tham gia).

Chạy (từ src/backend):
    python -m crawler.phongtro123 --max-pages 2                 # nạp tăng dần
    python -m crawler.phongtro123 --all --detail-limit 0        # quét toàn bộ trang danh mục
    python -m crawler.phongtro123 --details-only --detail-limit 500   # bổ sung trang chi tiết còn thiếu
"""
import argparse
import json
import re
from datetime import datetime, timedelta, timezone

import scrapy
from parsel import Selector
from scrapy.crawler import CrawlerProcess
from scrapy.exceptions import CloseSpider

import db
from config import settings
from crawler.storage import BlockedError, CrawlRun, check_blocked, is_known, save_listing, save_poster

SOURCE = "phongtro123"
LIST_URL = "https://phongtro123.com/tinh-thanh/ha-noi?orderby=moi-nhat"
ID_RE = re.compile(r"pr(\d+)\.html")
# Danh mục giữ cả tin hết hạn từ nhiều năm trước (trang ~300 còn tin 2019). Thu thập toàn bộ dừng ở trang
# mà mọi tin đều cập nhật cũ hơn số ngày này: tin Phongtro123 hết hạn sau vài tuần (vd đăng 20/06, hết 10/07).
FULL_CRAWL_MAX_AGE_DAYS = 60
LIST_TIME_KEY = "_list_time"           # crawler thêm vào JSON-LD: <time title> của tin trên trang danh sách
VN_TIME_RE = re.compile(r"(\d{1,2}):(\d{2})\s+(\d{1,2})/(\d{1,2})/(\d{4})")
VN_TZ = timezone(timedelta(hours=7))


def parse_vn_time(text: str | None) -> datetime | None:
    """'Thứ 5, 15:11 17/12/2026' -> datetime (giờ Việt Nam)."""
    m = VN_TIME_RE.search(text or "")
    if not m:
        return None
    hh, mm, d, mo, y = map(int, m.groups())
    return datetime(y, mo, d, hh, mm, tzinfo=VN_TZ)


def _clean(text: str | None) -> str | None:
    if text is None:
        return None
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def _jsonld(sel: Selector) -> list[dict]:
    items = []
    for raw in sel.xpath('//script[@type="application/ld+json"]/text()').getall():
        try:
            items.append(json.loads(raw))
        except json.JSONDecodeError:
            continue
    return items


def parse_list_page(html: str) -> list[dict]:
    """Trả về danh sách tin (JSON-LD Hostel) kèm source_id.

    JSON-LD không có ngày; thời gian đăng / cập nhật nằm ở <time title="Thứ 5, 15:11 17/12/2026"> cùng
    khối <li> với thẻ script, nên ghép vào JSON-LD dưới khóa _list_time (ETL dùng làm ngày đăng).
    """
    out = []
    for script in Selector(text=html).xpath('//script[@type="application/ld+json"]'):
        try:
            item = json.loads(script.xpath("text()").get() or "")
        except json.JSONDecodeError:
            continue
        if not isinstance(item, dict) or item.get("@type") != "Hostel":
            continue
        m = ID_RE.search(item.get("url", ""))
        if not m:
            continue
        list_time = script.xpath("ancestor::li[1]//time/@title").get()
        if list_time:
            item[LIST_TIME_KEY] = _clean(list_time)
        out.append({"source_id": m.group(1), "jsonld": item})
    return out


def parse_detail(html: str) -> dict:
    """Trích trường từ trang chi tiết. Thiếu trường nào thì để None."""
    sel = Selector(text=html)
    header = sel.css("header")
    detail = {
        "title": _clean(header.css("h1::text").get()),
        "price_text": _clean(header.css("span.text-green::text").get()),
        "area_text": _clean(
            " ".join(header.xpath(".//span[sup]//text()").getall())
        ),
        "posted_at_text": _clean(
            sel.xpath('//tr[td[contains(., "Ngày đăng")]]//time/@title').get()
            or " ".join(sel.xpath('//tr[td[contains(., "Ngày đăng")]]/td[2]//text()').getall())
        ),
        # Tin hết hạn vẫn mở được (trang báo "tin đăng này đã hết hạn"), nên phải đọc ngày hết hạn
        "expires_at_text": _clean(
            sel.xpath('//tr[td[contains(., "Ngày hết hạn")]]//time/@title').get()
            or " ".join(sel.xpath('//tr[td[contains(., "Ngày hết hạn")]]/td[2]//text()').getall())
        ),
        "expired_notice": "đã hết hạn" in (sel.xpath("string(//body)").get() or "")[:20000],
        "vip_label": _clean(header.css("div.badge::text").getall()[-1]) if header.css("div.badge") else None,
        "description": _clean(
            "\n".join(
                sel.xpath('//h2[contains(., "Thông tin mô tả")]/following-sibling::p//text()').getall()
            )
        ),
        "features": [
            _clean(t)
            for t in sel.xpath(
                '//h2[contains(., "Nổi bật")]/following-sibling::div'
                '//i[contains(@class, "green")]/following-sibling::text()[1]'
            ).getall()
            if _clean(t)
        ],
        "breadcrumb": [],
    }
    for item in _jsonld(sel):
        if item.get("@type") == "WebPage":
            crumbs = item.get("breadcrumb", {}).get("itemListElement", [])
            detail["breadcrumb"] = [c.get("name") for c in crumbs]
            detail["date_published"] = item.get("datePublished")

    contact = sel.xpath('//h2[contains(., "Thông tin liên hệ")]/following-sibling::div[1]')
    author_id = contact.xpath(".//@author_id").get()
    poster = None
    if author_id:
        meta = _clean(" ".join(contact.css("div.fs-8.mt-1 ::text").getall())) or ""
        n_match = re.search(r"(\d+)\s*tin đăng", meta)
        joined = re.search(r"Tham gia từ:\s*([\d/]+)", meta)
        poster = {
            "author_id": author_id,
            "name": _clean(contact.css("div.fs-5::text").get()),
            "n_listings": int(n_match.group(1)) if n_match else None,
            "joined_since": joined.group(1) if joined else None,
        }
    detail["poster"] = poster
    return detail


class Phongtro123Spider(scrapy.Spider):
    name = SOURCE
    custom_settings = {
        "ROBOTSTXT_OBEY": True,
        "USER_AGENT": settings.user_agent,
        "DOWNLOAD_DELAY": settings.crawl_delay,
        "RANDOMIZE_DOWNLOAD_DELAY": True,       # 0.5–1.5 × delay
        "CONCURRENT_REQUESTS": 1,
        "HTTPERROR_ALLOWED_CODES": [403, 429],  # để tự nhận biết bị chặn
        "RETRY_ENABLED": False,
        "LOG_LEVEL": "INFO",
    }

    def __init__(self, run: CrawlRun, conn, max_pages: int, detail_limit: int,
                 all_pages: bool = False, details_only: bool = False, **kw):
        super().__init__(**kw)
        self.run = run
        self.conn = conn
        self.max_pages = max_pages
        self.detail_limit = detail_limit
        self.all_pages = all_pages          # không dừng khi gặp trang toàn tin đã có
        self.details_only = details_only
        self.details_requested = 0
        self.blocked: BlockedError | None = None

    async def start(self):
        # Scrapy >= 2.13: start() thay cho start_requests() (đã lỗi thời, sẽ không được gọi ở bản sau)
        if self.details_only:
            for req in self._missing_detail_requests():
                yield req
            return
        yield scrapy.Request(LIST_URL, cb_kwargs={"page": 1})

    def _missing_detail_requests(self):
        """Tin đã có JSON-LD nhưng chưa có phiên bản kèm trang chi tiết, mới nhất trước."""
        rows = self.conn.execute(
            """
            SELECT DISTINCT ON (r.source_id) r.source_id, r.payload, r.crawled_at
            FROM raw.listing_raw r
            WHERE r.source = %s
              AND NOT EXISTS (SELECT 1 FROM raw.listing_raw d
                              WHERE d.source = r.source AND d.source_id = r.source_id
                                AND d.payload ? 'detail')
            ORDER BY r.source_id, r.raw_id DESC
            """,
            (SOURCE,),
        ).fetchall()
        rows.sort(key=lambda r: r["crawled_at"], reverse=True)
        self.logger.info("%s tin chưa có trang chi tiết, lấy tối đa %s", len(rows), self.detail_limit)
        for r in rows[: self.detail_limit]:
            jsonld = r["payload"]
            yield scrapy.Request(jsonld["url"], callback=self.parse_detail,
                                 cb_kwargs={"source_id": r["source_id"], "jsonld": jsonld})

    def _guard(self, response):
        try:
            check_blocked(response.status, response.text)
        except BlockedError as e:
            self.blocked = e
            raise CloseSpider("blocked")

    def parse(self, response, page: int):
        self._guard(response)
        items = parse_list_page(response.text)
        n_new_on_page = 0
        for it in items:
            sid = it["source_id"]
            known = is_known(self.conn, SOURCE, sid)
            self.run.fetched += 1
            if save_listing(self.conn, self.run.run_id, SOURCE, sid, it["jsonld"], url=it["jsonld"]["url"]):
                self.run.new += 1
            if not known:
                n_new_on_page += 1
                if self.details_requested < self.detail_limit:
                    self.details_requested += 1
                    yield scrapy.Request(
                        it["jsonld"]["url"],
                        callback=self.parse_detail,
                        cb_kwargs={"source_id": sid, "jsonld": it["jsonld"]},
                    )
        self.conn.commit()

        if not items:
            return
        if n_new_on_page == 0 and page > 1 and not self.all_pages:
            self.logger.info("Trang %s toàn tin đã có, dừng (nạp tăng dần)", page)
            return
        times = [t for t in (parse_vn_time(it["jsonld"].get(LIST_TIME_KEY)) for it in items) if t]
        cutoff = datetime.now(VN_TZ) - timedelta(days=FULL_CRAWL_MAX_AGE_DAYS)
        if self.all_pages and times and max(times) < cutoff:
            self.logger.info("Trang %s toàn tin cập nhật trước %s (cũ hơn %s ngày, đã hết hạn), dừng",
                             page, cutoff.date(), FULL_CRAWL_MAX_AGE_DAYS)
            return
        if self.max_pages is None or page < self.max_pages:
            yield scrapy.Request(
                f"{LIST_URL}&page={page + 1}", cb_kwargs={"page": page + 1}
            )

    def parse_detail(self, response, source_id: str, jsonld: dict):
        self._guard(response)
        detail = parse_detail(response.text)
        if self.details_only:
            self.run.fetched += 1
        payload = {"jsonld": jsonld, "detail": detail}
        saved = save_listing(self.conn, self.run.run_id, SOURCE, source_id, payload, url=response.url)
        # Ở chế độ thường tin đã được đếm ở trang danh sách; bản chi tiết chỉ là phiên bản đầy đủ hơn
        # của cùng tin, đếm lại thì items_new > items_fetched (vd "20 tin, 40 mới")
        if saved and self.details_only:
            self.run.new += 1
        if detail["poster"]:
            save_poster(self.conn, self.run.run_id, SOURCE, detail["poster"]["author_id"], detail["poster"])
        self.conn.commit()


def run(max_pages: int | None = 2, detail_limit: int = 40,
        all_pages: bool = False, details_only: bool = False) -> None:
    with db.connect() as conn, CrawlRun(conn, SOURCE) as crawl:
        process = CrawlerProcess()
        crawler = process.create_crawler(Phongtro123Spider)
        process.crawl(crawler, run=crawl, conn=conn, max_pages=max_pages, detail_limit=detail_limit,
                      all_pages=all_pages, details_only=details_only)
        process.start()
        if crawler.spider.blocked:
            raise crawler.spider.blocked
        errors = crawler.stats.get_value("downloader/exception_count", 0)
        if crawl.fetched == 0 and errors:
            # Mất mạng/DNS: Scrapy chỉ ghi log, ở đây báo lỗi để crawl_run = 'failed'
            raise ConnectionError(f"{errors} request lỗi kết nối, không lấy được tin")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Crawler Phongtro123 – Hà Nội")
    ap.add_argument("--max-pages", type=int, default=2)
    ap.add_argument("--detail-limit", type=int, default=40, help="số trang chi tiết tối đa mỗi lượt")
    ap.add_argument("--all", action="store_true", help="quét đến trang cuối, không dừng ở tin đã có")
    ap.add_argument("--details-only", action="store_true", help="chỉ lấy trang chi tiết còn thiếu")
    args = ap.parse_args()
    run(None if args.all else args.max_pages, args.detail_limit, args.all, args.details_only)
