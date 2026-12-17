"""Kho dw ẩn danh dùng làm DỰ PHÒNG khi không thu thập được dữ liệu thô.

    python -m etl.dw_snapshot                                   # xuất -> src/database/fallback/dw_snapshot.sql.gz
    python -m etl.dw_snapshot import --if-empty                 # kho dw còn trống thì nạp toàn bộ bản ẩn danh
    python -m etl.dw_snapshot import --only ops.geocode_cache   # chỉ nạp cache tọa độ tên đường

Dữ liệu chính luôn là dữ liệu thô thu thập trên máy (crawler.run_all). File nằm trong thư mục con
fallback/ nên PostgreSQL KHÔNG tự nạp khi khởi tạo volume. Job "Khởi tạo hệ thống" chỉ nạp nó sau
ETL khi kho vẫn trống (không thu thập được, không có bản lưu dữ liệu thô). Không nạp trộn với dữ liệu
thu thập thật: tin trong bản ẩn danh không có raw.listing_seen nên không bao giờ được đánh dấu
"có thể đã cho thuê", và phone_hash băm bằng salt của máy xuất nên không gộp được với chủ nhà mới.

Bảo vệ dữ liệu cá nhân (file này CÔNG KHAI):
- Không có SĐT rõ: kho dw chỉ có phone_hash (SHA-256 + salt riêng, salt KHÔNG nằm trong file).
- Bỏ tên người đăng (dim_poster.display_name = NULL).
- Che SĐT trong tiêu đề tin và trong đường dẫn (slug Phongtro123 hay chứa SĐT).
- Kiểm tra lại: còn chuỗi giống SĐT trong trường văn bản thì hủy file, báo lỗi.
- Không xuất raw.* và ops.contact (ops.geocode_cache chỉ có tên đường + phường thì xuất). Ai cần dữ liệu thô thì tự chạy crawler.
"""
import argparse
import gzip
import json
from datetime import datetime, timezone

import db
from config import ROOT_DIR
from etl.phone import CANDIDATE_RE, mask_phone, mask_phone_url

OUT = ROOT_DIR / "src" / "database" / "fallback" / "dw_snapshot.sql.gz"
CHUNK = 1000

# Dim trước, Fact sau (theo khóa ngoại)
TABLES = [
    ("dw.dim_time", "date_key"),
    ("dw.dim_property_type", "property_type_key"),
    ("dw.dim_source", "source_key"),
    ("dw.dim_lead_status", "lead_status_key"),
    ("dw.dim_location", "location_key"),
    ("dw.dim_model", "model_key"),
    ("dw.dim_broker", "broker_key"),
    ("dw.dim_poster", "poster_key"),
    ("dw.fact_listing", "listing_key"),
    ("dw.fact_owner_score", "score_id"),
    ("dw.fact_lead_activity", "activity_id"),
    # Cache tọa độ theo tên đường (không có dữ liệu cá nhân): máy khác khỏi tra lại Nominatim
    ("ops.geocode_cache", "query"),
]
SERIALS = [
    ("dw.dim_location", "location_key"), ("dw.dim_model", "model_key"),
    ("dw.dim_broker", "broker_key"), ("dw.dim_poster", "poster_key"),
    ("dw.fact_listing", "listing_key"), ("dw.fact_owner_score", "score_id"),
    ("dw.fact_lead_activity", "activity_id"),
]
# Trường văn bản tự do có thể chứa SĐT/tên
TEXT_FIELDS = {"dw.dim_poster": ("display_name",), "dw.fact_listing": ("title", "url", "street"),
               "ops.geocode_cache": ("query",)}


def scrub(table: str, row: dict) -> dict:
    if table == "dw.dim_poster":
        row["display_name"] = None
    elif table == "dw.fact_listing":
        if row.get("title"):
            row["title"] = mask_phone(row["title"])
        row["url"] = mask_phone_url(row.get("url"))
    return row


def pii_hits(table: str, row: dict) -> int:
    """Số chuỗi giống SĐT còn trong các trường văn bản (phải bằng 0)."""
    return sum(len(CANDIDATE_RE.findall(row.get(f) or "")) for f in TEXT_FIELDS.get(table, ()))


def export() -> dict:
    counts = {}
    leaks = 0
    with db.connect() as conn, gzip.open(OUT, "wt", encoding="utf-8") as f:
        f.write(
            "-- Kho dw đã xử lý, dữ liệu thật đã ẩn danh (không SĐT rõ, không tên người đăng).\n"
            f"-- Xuất lúc {datetime.now(timezone.utc).isoformat()} bằng: python -m etl.dw_snapshot\n"
            "-- Dự phòng: chỉ nạp khi không thu thập được (python -m etl.dw_snapshot import --if-empty).\n\n"
            "BEGIN;\n"
        )
        for table, key in TABLES:
            rows = [scrub(table, r["j"]) for r in conn.execute(
                f"SELECT to_jsonb(t) AS j FROM {table} t ORDER BY {key}"
            )]
            counts[table] = len(rows)
            leaks += sum(pii_hits(table, r) for r in rows)
            for i in range(0, len(rows), CHUNK):
                payload = json.dumps(rows[i:i + CHUNK], ensure_ascii=False, default=str)
                payload = payload.replace("$dw$", "")  # không phá dollar-quote
                f.write(
                    f"INSERT INTO {table} SELECT * FROM jsonb_populate_recordset(NULL::{table}, "
                    f"$dw${payload}$dw$::jsonb) ON CONFLICT DO NOTHING;\n"
                )
        for table, col in SERIALS:
            f.write(
                f"SELECT setval(pg_get_serial_sequence('{table}', '{col}'), "
                f"GREATEST((SELECT max({col}) FROM {table}), 1));\n"
            )
        f.write("COMMIT;\n")
    if leaks:
        OUT.unlink()
        raise RuntimeError(f"Còn {leaks} chuỗi giống SĐT sau khi che, đã hủy file xuất")
    return counts


MARKER_SQL = ("CREATE TABLE IF NOT EXISTS ops.fallback_poster "
              "(poster_key INT PRIMARY KEY, loaded_at TIMESTAMPTZ NOT NULL DEFAULT now())")


def purge_source(source: str) -> int:
    """Nguồn vừa thu thập TOÀN BỘ thành công lần đầu: xóa tin dự phòng của nguồn (tin không có dữ liệu thô
    trên máy). Chỉ gọi khi trước lượt thu thập nguồn chưa có dữ liệu thô nào, nên mọi tin không có raw
    đều là tin nạp từ bản ẩn danh. Tin vẫn còn trên nguồn có raw nên được giữ và ETL cập nhật lại."""
    with db.connect() as conn:
        n = conn.execute(
            """
            DELETE FROM dw.fact_listing f USING dw.dim_source s
            WHERE s.source_key = f.source_key AND s.code = %s
              AND NOT EXISTS (SELECT 1 FROM raw.listing_seen r WHERE r.source = s.code AND r.source_id = f.source_listing_id)
            """, (source,)).rowcount
    return n


def cleanup() -> str:
    """Xóa người đăng dự phòng không còn tin nào (sau khi tin của họ được dữ liệu thật thay thế),
    cùng điểm Owner Score và lịch sử lead của họ."""
    with db.connect() as conn:
        conn.execute(MARKER_SQL)
        conn.execute("""
            CREATE TEMP TABLE gone AS
            SELECT m.poster_key FROM ops.fallback_poster m
            WHERE NOT EXISTS (SELECT 1 FROM dw.fact_listing f WHERE f.poster_key = m.poster_key)
        """)
        scores = conn.execute("DELETE FROM dw.fact_owner_score WHERE poster_key IN (SELECT poster_key FROM gone)").rowcount
        acts = conn.execute("DELETE FROM dw.fact_lead_activity WHERE poster_key IN (SELECT poster_key FROM gone)").rowcount
        posters = conn.execute("DELETE FROM dw.dim_poster WHERE poster_key IN (SELECT poster_key FROM gone)").rowcount
        conn.execute("DELETE FROM ops.fallback_poster WHERE poster_key IN (SELECT poster_key FROM gone)")
        left = conn.execute("SELECT count(*) AS n FROM ops.fallback_poster").fetchone()["n"]
    if not (posters or left):
        return "Không có dữ liệu dự phòng cần dọn"
    return (f"Dọn dữ liệu dự phòng: xóa {posters} người đăng, {scores} lần chấm điểm, {acts} dòng lịch sử lead; "
            f"còn {left} người đăng dự phòng (tin của họ chưa được thu thập lại)")


FB_SCHEMA = "fb_snapshot"
# Bảng cần cho dự phòng một nguồn (bảng lead CRM không nạp: lead phải do CRM máy này tạo)
FB_TABLES = ["dw.dim_time", "dw.dim_location", "dw.dim_model", "dw.dim_poster", "dw.fact_listing",
             "dw.fact_owner_score"]


def _columns(conn, table: str) -> list[str]:
    schema, name = table.split(".")
    return [r["column_name"] for r in conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = %s "
        "ORDER BY ordinal_position", (schema, name))]


def _insert_mapped(conn, table: str, skip: str, overrides: dict[str, str], from_sql: str,
                   conflict: str = "ON CONFLICT DO NOTHING") -> int:
    """INSERT INTO dw.<table> (mọi cột trừ skip) SELECT ... với các cột khóa thay bằng khóa mới."""
    cols = [c for c in _columns(conn, table) if c != skip]
    exprs = [overrides.get(c, f"x.{c}") for c in cols]
    return conn.execute(f"INSERT INTO {table} ({', '.join(cols)}) SELECT {', '.join(exprs)} "
                        f"{from_sql} {conflict}").rowcount


def import_source(source: str) -> str:
    """Dự phòng cho MỘT nguồn (mất mạng / nguồn lỗi, nguồn kia vẫn thu thập được).

    Chỉ nạp khi kho chưa có tin nào của nguồn này, để lượt thu thập định kỳ lỡ lỗi không trộn dữ liệu cũ
    vào dữ liệu thật. Khóa trong bản ẩn danh trùng với khóa ETL đã sinh, nên nạp vào schema tạm rồi
    đánh khóa mới (phường theo tên, mô hình theo tên + phiên bản, người đăng lấy khóa mới từ sequence).
    ETL chạy sau sẽ tính lại cụm chủ nhà và đặc trưng hành vi.
    """
    if not OUT.exists():
        return f"[{source}] Không có {OUT.relative_to(ROOT_DIR)}, không có dự phòng"
    with db.connect() as conn:
        sk = conn.execute("SELECT source_key FROM dw.dim_source WHERE code = %s", (source,)).fetchone()["source_key"]
        have = conn.execute("SELECT count(*) AS n FROM dw.fact_listing WHERE source_key = %s", (sk,)).fetchone()["n"]
        if have:
            return f"[{source}] Bỏ qua dự phòng: kho đã có {have} tin của nguồn này"

        fb = FB_SCHEMA
        conn.execute(f"DROP SCHEMA IF EXISTS {fb} CASCADE; CREATE SCHEMA {fb}")
        for t in FB_TABLES:
            conn.execute(f"CREATE TABLE {fb}.{t.split('.')[1]} (LIKE {t})")
        prefixes = {f"INSERT INTO {t} ": f"INSERT INTO {fb}.{t.split('.')[1]} " for t in FB_TABLES}
        with gzip.open(OUT, "rt", encoding="utf-8") as f:
            sql = "".join(line.replace(p, r, 1) for line in f for p, r in prefixes.items() if line.startswith(p))
        conn.execute(sql)

        seq = "nextval(pg_get_serial_sequence('{t}', '{c}'))"
        conn.execute(f"INSERT INTO dw.dim_time SELECT * FROM {fb}.dim_time ON CONFLICT DO NOTHING")
        # Phường: dùng lại dòng cùng tên đã có, chưa có thì cấp khóa mới
        conn.execute(f"""
            CREATE TABLE {fb}.loc_map AS
            SELECT l.location_key AS old_key,
                   (SELECT d.location_key FROM dw.dim_location d
                    WHERE d.province = l.province AND d.ward_new = l.ward_new
                      AND d.district_old IS NOT DISTINCT FROM l.district_old) AS new_key
            FROM {fb}.dim_location l
            WHERE l.location_key IN (SELECT location_key FROM {fb}.fact_listing WHERE source_key = {sk});
            ALTER TABLE {fb}.loc_map ADD COLUMN is_new BOOLEAN;
            UPDATE {fb}.loc_map SET is_new = new_key IS NULL;
            UPDATE {fb}.loc_map SET new_key = {seq.format(t='dw.dim_location', c='location_key')} WHERE is_new;
        """)
        _insert_mapped(conn, "dw.dim_location", "", {"location_key": "m.new_key"},
                       f"FROM {fb}.loc_map m JOIN {fb}.dim_location x ON x.location_key = m.old_key WHERE m.is_new")
        # Mô hình: khớp theo (name, version)
        _insert_mapped(conn, "dw.dim_model", "model_key", {}, f"FROM {fb}.dim_model x",
                       "ON CONFLICT (name, version) DO NOTHING")
        conn.execute(f"""
            CREATE TABLE {fb}.model_map AS
            SELECT x.model_key AS old_key, d.model_key AS new_key
            FROM {fb}.dim_model x JOIN dw.dim_model d USING (name, version)
        """)
        # Người đăng của nguồn này: trùng ID nguồn thì dùng lại, còn lại cấp khóa mới
        conn.execute(f"""
            CREATE TABLE {fb}.poster_map AS
            SELECT p.poster_key AS old_key,
                   (SELECT d.poster_key FROM dw.dim_poster d
                    WHERE p.source_poster_id IS NOT NULL AND d.source_key = p.source_key
                      AND d.source_poster_id = p.source_poster_id) AS new_key
            FROM {fb}.dim_poster p
            WHERE p.poster_key IN (SELECT poster_key FROM {fb}.fact_listing WHERE source_key = {sk});
            ALTER TABLE {fb}.poster_map ADD COLUMN is_new BOOLEAN;
            UPDATE {fb}.poster_map SET is_new = new_key IS NULL;
            UPDATE {fb}.poster_map SET new_key = {seq.format(t='dw.dim_poster', c='poster_key')} WHERE is_new;
        """)
        posters = _insert_mapped(conn, "dw.dim_poster", "", {"poster_key": "m.new_key",
                                                             "owner_cluster_id": "m.new_key"},
                                 f"FROM {fb}.poster_map m JOIN {fb}.dim_poster x ON x.poster_key = m.old_key "
                                 "WHERE m.is_new")
        listings = _insert_mapped(conn, "dw.fact_listing", "listing_key",
                                  {"poster_key": "pm.new_key", "location_key": "lm.new_key"},
                                  f"FROM {fb}.fact_listing x LEFT JOIN {fb}.poster_map pm ON pm.old_key = x.poster_key "
                                  f"LEFT JOIN {fb}.loc_map lm ON lm.old_key = x.location_key "
                                  f"WHERE x.source_key = {sk}",
                                  "ON CONFLICT (source_key, source_listing_id) DO NOTHING")
        scores = _insert_mapped(conn, "dw.fact_owner_score", "score_id",
                                {"poster_key": "pm.new_key", "model_key": "mm.new_key"},
                                f"FROM {fb}.fact_owner_score x JOIN {fb}.poster_map pm ON pm.old_key = x.poster_key "
                                f"JOIN {fb}.model_map mm ON mm.old_key = x.model_key")
        conn.execute(MARKER_SQL)
        conn.execute(f"INSERT INTO ops.fallback_poster (poster_key) SELECT new_key FROM {fb}.poster_map "
                     "WHERE is_new ON CONFLICT DO NOTHING")
        conn.execute(f"DROP SCHEMA {fb} CASCADE")
    return (f"[{source}] DỰ PHÒNG: nạp phần kho ẩn danh của nguồn này: {listings} tin, {posters} người đăng, "
            f"{scores} lần chấm điểm (dữ liệu cũ, không có SĐT nên không tạo lead)")


def import_(only: list[str] | None = None, if_empty: bool = False) -> str:
    """Nạp bản ẩn danh. only: chỉ các bảng này (mỗi lệnh INSERT nằm trên một dòng riêng).
    if_empty: chỉ nạp khi dw.fact_listing trống, tức không thu thập được dữ liệu thô nào."""
    if not OUT.exists():
        return f"Không có {OUT.relative_to(ROOT_DIR)}, bỏ qua"
    with db.connect() as conn:
        if if_empty:
            n = conn.execute("SELECT count(*) AS n FROM dw.fact_listing").fetchone()["n"]
            if n:
                return f"Bỏ qua dự phòng: kho đã có {n} tin từ dữ liệu thu thập thật"
        with gzip.open(OUT, "rt", encoding="utf-8") as f:
            if only:
                prefixes = tuple(f"INSERT INTO {t} " for t in only)
                sql = "".join(line for line in f if line.startswith(prefixes))
            else:
                sql = f.read()
        if sql.strip():
            conn.execute(sql)
        if not only:
            # Mọi người đăng lúc này đều đến từ bản ẩn danh (chỉ nạp khi kho trống)
            conn.execute(MARKER_SQL)
            conn.execute("INSERT INTO ops.fallback_poster (poster_key) SELECT poster_key FROM dw.dim_poster "
                         "ON CONFLICT DO NOTHING")
        counts = {t: conn.execute(f"SELECT count(*) AS n FROM {t}").fetchone()["n"]
                  for t in (only or ["dw.fact_listing", "dw.dim_poster", "dw.fact_owner_score"])}
    what = ", ".join(only) if only else "toàn bộ kho ẩn danh (DỰ PHÒNG: không thu thập được dữ liệu thô)"
    return f"Đã nạp {what}: {counts}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Xuất / nạp kho dw ẩn danh (dự phòng)")
    sub = ap.add_subparsers(dest="cmd")
    imp = sub.add_parser("import", help="nạp bản ẩn danh")
    imp.add_argument("--if-empty", action="store_true", help="chỉ nạp khi kho dw chưa có tin nào")
    imp.add_argument("--only", nargs="+", help="chỉ nạp các bảng này, vd ops.geocode_cache")
    imp.add_argument("--source", help="chỉ nạp phần của một nguồn (chotot / phongtro123), đánh khóa mới")
    sub.add_parser("cleanup", help="dọn người đăng dự phòng không còn tin (chạy sau ETL)")
    args = ap.parse_args()
    if args.cmd == "cleanup":
        print(cleanup())
    elif args.cmd == "import" and args.source:
        print(import_source(args.source))
    elif args.cmd == "import":
        print(import_(only=args.only, if_empty=args.if_empty))
    else:
        print(export())
        print(f"{OUT.name}: {OUT.stat().st_size / 1e6:.1f} MB, không còn SĐT/tên trong trường văn bản")
