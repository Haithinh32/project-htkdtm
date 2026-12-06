"""Crawler Phongtro123 (Scrapy).

- Trang danh mục Hà Nội sắp theo mới nhất, 20 tin/trang, đọc JSON-LD (Hostel).
- Nạp tăng dần: dừng khi cả một trang toàn tin đã có.
- Mở trang chi tiết cho tin mới (tối đa --detail-limit tin/lượt) để lấy giá, diện tích,
  ngày đăng, mô tả đầy đủ và người đăng (ID, tên, số tin, ngày tham gia).

Chạy (từ src/backend):  python -m crawler.phongtro123 --max-pages 2
"""
import argparse
import json
import re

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
    """Trả về danh sách tin (JSON-LD Hostel) kèm source_id."""
    out = []
    for item in _jsonld(Selector(text=html)):
        if item.get("@type") != "Hostel":
            continue
        m = ID_RE.search(item.get("url", ""))
        if m:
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

    def __init__(self, run: CrawlRun, conn, max_pages: int, detail_limit: int, **kw):
        super().__init__(**kw)
        self.run = run
        self.conn = conn
        self.max_pages = max_pages
        self.detail_limit = detail_limit
        self.details_requested = 0
        self.blocked: BlockedError | None = None

    def start_requests(self):
        yield scrapy.Request(LIST_URL, cb_kwargs={"page": 1})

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
        if n_new_on_page == 0 and page > 1:
            self.logger.info("Trang %s toàn tin đã có, dừng (nạp tăng dần)", page)
            return
        if page < self.max_pages:
            yield scrapy.Request(
                f"{LIST_URL}&page={page + 1}", cb_kwargs={"page": page + 1}
            )

    def parse_detail(self, response, source_id: str, jsonld: dict):
        self._guard(response)
        detail = parse_detail(response.text)
        payload = {"jsonld": jsonld, "detail": detail}
        if save_listing(self.conn, self.run.run_id, SOURCE, source_id, payload, url=response.url):
            self.run.new += 1
        if detail["poster"]:
            save_poster(self.conn, self.run.run_id, SOURCE, detail["poster"]["author_id"], detail["poster"])
        self.conn.commit()


def run(max_pages: int = 2, detail_limit: int = 40) -> None:
    with db.connect() as conn, CrawlRun(conn, SOURCE) as crawl:
        process = CrawlerProcess()
        process.crawl(
            Phongtro123Spider, run=crawl, conn=conn, max_pages=max_pages, detail_limit=detail_limit
        )
        process.start()
        spider = next(iter(process.crawlers)).spider
        if spider.blocked:
            raise spider.blocked


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Crawler Phongtro123 – Hà Nội")
    ap.add_argument("--max-pages", type=int, default=2)
    ap.add_argument("--detail-limit", type=int, default=40, help="số trang chi tiết tối đa mỗi lượt")
    args = ap.parse_args()
    run(args.max_pages, args.detail_limit)
