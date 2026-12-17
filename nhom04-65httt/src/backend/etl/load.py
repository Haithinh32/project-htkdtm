"""Chạy ETL: raw -> dw. Dim trước, Fact sau; upsert theo khóa tự nhiên; nạp tăng dần.

Cả lượt chạy là MỘT giao dịch: lỗi giữa chừng thì không có gì được ghi, mốc
ops.etl_watermark không tiến, lần sau chạy lại từ đầu phần chưa nạp.

Chạy (từ src/backend):
    python -m etl.load            # chỉ xử lý raw_id mới hơn mốc
    python -m etl.load --full     # xử lý lại toàn bộ raw
"""
import argparse
from datetime import date, datetime, timezone

import db
from etl.ai_client import AIClient
from etl.normalize import VN_TZ
from etl.owner_merge import run_post_load
from etl.phone import delete_requested, mask_phone, mask_phone_url, upsert_contact
from etl.quality import compute_quality, write_quality
from etl.transform import MISSING_PRICE, OUT_OF_HANOI, TRANSFORMERS, ListingRecord, transform

BATCH = 500


# dw.fact_listing.geo_source: "nguon" = tọa độ do trang nguồn ghi, "duong" = tra theo tên đường
GEO_SOURCE = "nguon"

class Loader:
    def __init__(self, conn):
        self.conn = conn
        self.source_keys = {
            r["code"]: r["source_key"]
            for r in conn.execute("SELECT code, source_key FROM dw.dim_source").fetchall()
        }
        self._dates: set[int] = set()

    # ------------------------------------------------------------ Dim
    def date_key(self, d: date | None) -> int | None:
        if d is None:
            return None
        key = int(d.strftime("%Y%m%d"))
        if key not in self._dates:
            self.conn.execute(
                """
                INSERT INTO dw.dim_time (date_key, full_date, day_of_week, iso_week, month, quarter, year, is_weekend)
                SELECT %(k)s, d, EXTRACT(ISODOW FROM d), EXTRACT(WEEK FROM d), EXTRACT(MONTH FROM d),
                       EXTRACT(QUARTER FROM d), EXTRACT(YEAR FROM d), EXTRACT(ISODOW FROM d) IN (6, 7)
                FROM (SELECT %(d)s::date AS d) x
                ON CONFLICT DO NOTHING
                """,
                {"k": key, "d": d},
            )
            self._dates.add(key)
        return key

    def location_key(self, rec: ListingRecord) -> int | None:
        loc = rec.location
        if loc is None:
            return None
        if loc.district_old is None:
            # Không biết quận cũ: dùng dòng đã có của phường này thay vì tạo dòng trùng
            row = self.conn.execute(
                "SELECT location_key FROM dw.dim_location WHERE province = %s AND ward_new = %s "
                "ORDER BY district_old NULLS LAST, location_key LIMIT 1",
                (loc.province, loc.ward_new),
            ).fetchone()
            if row:
                return row["location_key"]
        point = (
            "ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography"
            if loc.lat is not None and loc.lon is not None else "NULL"
        )
        return self.conn.execute(
            f"""
            INSERT INTO dw.dim_location (province, ward_new, district_old, centroid)
            VALUES (%(province)s, %(ward)s, %(district)s, {point})
            ON CONFLICT (province, ward_new, (COALESCE(district_old, '')))
            DO UPDATE SET centroid = COALESCE(dw.dim_location.centroid, EXCLUDED.centroid)
            RETURNING location_key
            """,
            {"province": loc.province, "ward": loc.ward_new, "district": loc.district_old,
             "lon": loc.lon, "lat": loc.lat},
        ).fetchone()["location_key"]

    def poster_key(self, rec: ListingRecord, source_key: int, phone_hash: str | None) -> int | None:
        p = rec.poster
        # Chủ nhà đã yêu cầu xóa: không ghi lại tên
        name = None if delete_requested(self.conn, phone_hash) else p.display_name
        params = {"sk": source_key, "pid": p.source_poster_id, "ph": phone_hash,
                  "name": name, "ads": p.source_active_ads, "company": p.is_company_ad}
        if p.source_poster_id:
            return self.conn.execute(
                """
                INSERT INTO dw.dim_poster (source_key, source_poster_id, phone_hash, display_name,
                                           source_active_ads, is_company_ad, first_seen_at, last_seen_at)
                VALUES (%(sk)s, %(pid)s, %(ph)s, %(name)s, %(ads)s, %(company)s, now(), now())
                ON CONFLICT (source_key, source_poster_id) WHERE source_poster_id IS NOT NULL
                DO UPDATE SET
                    phone_hash        = COALESCE(EXCLUDED.phone_hash, dw.dim_poster.phone_hash),
                    display_name      = COALESCE(EXCLUDED.display_name, dw.dim_poster.display_name),
                    source_active_ads = COALESCE(EXCLUDED.source_active_ads, dw.dim_poster.source_active_ads),
                    is_company_ad     = COALESCE(EXCLUDED.is_company_ad, dw.dim_poster.is_company_ad),
                    last_seen_at      = now()
                RETURNING poster_key
                """,
                params,
            ).fetchone()["poster_key"]
        if phone_hash is None:
            return None
        # Không có ID người đăng: dùng lại danh tính cùng nguồn có cùng bản băm SĐT
        row = self.conn.execute(
            "SELECT poster_key FROM dw.dim_poster WHERE source_key = %(sk)s AND phone_hash = %(ph)s "
            "ORDER BY source_poster_id NULLS LAST, poster_key LIMIT 1",
            params,
        ).fetchone()
        if row:
            self.conn.execute(
                "UPDATE dw.dim_poster SET last_seen_at = now() WHERE poster_key = %s", (row["poster_key"],)
            )
            return row["poster_key"]
        return self.conn.execute(
            """
            INSERT INTO dw.dim_poster (source_key, phone_hash, display_name, first_seen_at, last_seen_at)
            VALUES (%(sk)s, %(ph)s, %(name)s, now(), now())
            RETURNING poster_key
            """,
            params,
        ).fetchone()["poster_key"]

    # ------------------------------------------------------------ Fact
    def load_listing(self, rec: ListingRecord) -> int | None:
        """Nạp một tin; trả về poster_key (để chấm Owner Score)."""
        source_key = self.source_keys[rec.source]
        # SĐT rõ chỉ đi tới ops.contact (mã hóa); kho dw chỉ nhận bản băm
        phone_hash = upsert_contact(self.conn, rec.primary_phone) if rec.primary_phone else None
        poster_key = self.poster_key(rec, source_key, phone_hash)
        self.conn.execute(
            """
            INSERT INTO dw.fact_listing (
                source_key, source_listing_id, poster_key, location_key, property_type_key,
                posted_date_key, title, url, price_vnd, area_m2, price_per_m2, bedrooms, n_images,
                lat, lon, geo_source, street, extract_method, expires_at)
            VALUES (%(sk)s, %(sid)s, %(poster)s, %(loc)s, %(ptype)s, %(posted)s, %(title)s, %(url)s,
                    %(price)s, %(area)s, %(ppm2)s, %(bed)s, %(img)s,
                    %(lat)s, %(lon)s, %(geo)s, %(street)s, %(method)s, %(expires)s)
            ON CONFLICT (source_key, source_listing_id) DO UPDATE SET
                poster_key        = COALESCE(EXCLUDED.poster_key, dw.fact_listing.poster_key),
                location_key      = EXCLUDED.location_key,
                property_type_key = EXCLUDED.property_type_key,
                posted_date_key   = COALESCE(EXCLUDED.posted_date_key, dw.fact_listing.posted_date_key),
                title = EXCLUDED.title, url = EXCLUDED.url,
                price_vnd = EXCLUDED.price_vnd, area_m2 = EXCLUDED.area_m2,
                price_per_m2 = EXCLUDED.price_per_m2, bedrooms = EXCLUDED.bedrooms,
                n_images = EXCLUDED.n_images,
                street = EXCLUDED.street,
                -- tầng 3 (etl/extract_gemini.py) đã điền thì giữ 'ai'
                extract_method = CASE WHEN dw.fact_listing.extract_method = 'ai' THEN 'ai'
                                      ELSE EXCLUDED.extract_method END,
                -- tọa độ nguồn thay mới; chưa có thì giữ tọa độ đã tra theo đường (etl/geocode.py)
                lat = COALESCE(EXCLUDED.lat, dw.fact_listing.lat),
                lon = COALESCE(EXCLUDED.lon, dw.fact_listing.lon),
                geo_source = COALESCE(EXCLUDED.geo_source, dw.fact_listing.geo_source),
                expires_at = COALESCE(EXCLUDED.expires_at, dw.fact_listing.expires_at),
                updated_at = now()
            """,
            {
                "sk": source_key, "sid": rec.source_id,
                "poster": poster_key,
                "loc": self.location_key(rec), "ptype": rec.property_type_key,
                "posted": self.date_key(rec.posted_at.date() if rec.posted_at else None),
                # dw không chứa SĐT rõ: che số trong tiêu đề và URL (bản gốc vẫn ở raw)
                "title": mask_phone(rec.title) if rec.title else rec.title, "url": mask_phone_url(rec.url),
                "price": rec.price_vnd, "area": rec.area_m2,
                "ppm2": rec.price_per_m2, "bed": rec.bedrooms, "img": rec.n_images,
                "lat": rec.lat, "lon": rec.lon, "geo": GEO_SOURCE if rec.lat is not None else None,
                "street": rec.street, "method": rec.extract_method, "expires": rec.expires_at,
            },
        )
        return poster_key


def _source_ids_to_process(conn, source: str, full: bool) -> tuple[list[str], int | None]:
    conn.execute(
        "INSERT INTO ops.etl_watermark (source) VALUES (%s) ON CONFLICT DO NOTHING", (source,)
    )
    wm = 0 if full else conn.execute(
        "SELECT last_raw_id FROM ops.etl_watermark WHERE source = %s", (source,)
    ).fetchone()["last_raw_id"]
    max_id = conn.execute(
        "SELECT max(raw_id) AS m FROM raw.listing_raw WHERE source = %s AND raw_id > %s", (source, wm)
    ).fetchone()["m"]
    if max_id is None:
        return [], None
    ids = [r["source_id"] for r in conn.execute(
        "SELECT DISTINCT source_id FROM raw.listing_raw WHERE source = %s AND raw_id > %s AND raw_id <= %s",
        (source, wm, max_id),
    ).fetchall()]
    return ids, max_id


def run(full: bool = False, ai: AIClient | None = None) -> dict:
    etl_run_at = datetime.now(timezone.utc)
    stats = {"loaded": 0, "rejected": 0, "ai_extracted": 0}
    records: list[ListingRecord] = []
    touched_posters: set[int] = set()
    ai = ai or AIClient()
    with db.connect() as conn:
        loader = Loader(conn)
        for source in TRANSFORMERS:
            ids, max_id = _source_ids_to_process(conn, source, full)
            for i in range(0, len(ids), BATCH):
                chunk = ids[i:i + BATCH]
                versions: dict[str, list[dict]] = {}
                # Lấy mọi phiên bản của tin (kể cả cũ hơn mốc) để ghép JSON-LD + trang chi tiết
                for r in conn.execute(
                    "SELECT source_id, payload FROM raw.listing_raw "
                    "WHERE source = %s AND source_id = ANY(%s) AND raw_id <= %s ORDER BY raw_id",
                    (source, chunk, max_id),
                ).fetchall():
                    versions.setdefault(r["source_id"], []).append(r["payload"])
                for sid, payloads in versions.items():
                    rec = transform(source, sid, payloads)
                    # Tin còn thiếu trường: nhờ /extract (chỉ điền trường trống)
                    if rec.reject_reason != OUT_OF_HANOI and ai.fill_missing(rec):
                        stats["ai_extracted"] += 1
                        if rec.reject_reason == MISSING_PRICE and rec.price_vnd:
                            rec.reject_reason = None
                    records.append(rec)
                    if rec.reject_reason:
                        stats["rejected"] += 1
                        continue
                    poster_key = loader.load_listing(rec)
                    if poster_key:
                        touched_posters.add(poster_key)
                    stats["loaded"] += 1
            if max_id is not None:
                conn.execute(
                    "UPDATE ops.etl_watermark SET last_raw_id = %s, updated_at = now() WHERE source = %s",
                    (max_id, source),
                )
        # Luôn ghi nhật ký, kể cả lượt không có dữ liệu mới (n_total = 0)
        write_quality(conn, compute_quality(records, sources=list(TRANSFORMERS)), etl_run_at)
        stats.update(run_post_load(conn))
        # Chấm sau khi đã có đặc trưng hành vi mới nhất
        loader.date_key(datetime.now(VN_TZ).date())
        stats["scored"] = ai.score_posters(conn, sorted(touched_posters))
        stats["ai_failures"] = ai.failures
    return stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="ETL raw -> dw")
    ap.add_argument("--full", action="store_true", help="xử lý lại toàn bộ raw (bỏ qua mốc)")
    args = ap.parse_args()
    print(run(full=args.full))
