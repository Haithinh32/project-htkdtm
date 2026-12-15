"""Xuất kho dw (đã xử lý) thành file SQL để đưa lên GitHub cho cả nhóm dùng chung.

    python -m etl.dw_snapshot      # -> src/database/06_dw_snapshot.sql.gz

PostgreSQL trong Docker tự chạy file này ở lần khởi tạo đầu tiên (volume trống), sau
01..05_*.sql, nên thành viên khác chỉ cần `docker compose up -d` là có kho đầy dữ liệu.

Bảo vệ dữ liệu cá nhân (file này CÔNG KHAI):
- Không có SĐT rõ: kho dw chỉ có phone_hash (SHA-256 + salt riêng, salt KHÔNG nằm trong file).
- Bỏ tên người đăng (dim_poster.display_name = NULL).
- Che SĐT trong tiêu đề tin và trong đường dẫn (slug Phongtro123 hay chứa SĐT).
- Kiểm tra lại: còn chuỗi giống SĐT trong trường văn bản thì hủy file, báo lỗi.
- Không xuất raw.* và ops.contact (ops.geocode_cache chỉ có tên đường + phường thì xuất). Ai cần dữ liệu thô thì tự chạy crawler.
"""
import gzip
import json
from datetime import datetime, timezone

import db
from config import ROOT_DIR
from etl.phone import CANDIDATE_RE, mask_phone, mask_phone_url

OUT = ROOT_DIR / "src" / "database" / "06_dw_snapshot.sql.gz"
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
            "-- Tự chạy khi khởi tạo CSDL lần đầu (sau 01..05_*.sql).\n\n"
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


if __name__ == "__main__":
    print(export())
    print(f"{OUT.name}: {OUT.stat().st_size / 1e6:.1f} MB, không còn SĐT/tên trong trường văn bản")
