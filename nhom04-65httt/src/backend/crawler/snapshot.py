"""Bản lưu dữ liệu thô THẬT (raw.*) để dùng khi không có mạng hoặc nguồn chặn crawler.

    python -m crawler.snapshot export            # raw.* -> src/database/data/
    python -m crawler.snapshot import            # src/database/data/ -> raw.* (mọi nguồn)
    python -m crawler.snapshot import --source chotot

Định dạng: mỗi bảng một file JSON Lines nén gzip + manifest.json (thời điểm xuất, số dòng).
Nhập lại an toàn khi chạy nhiều lần: trùng (nguồn, mã, payload_hash) thì bỏ qua.

CHÚ Ý: dữ liệu có SĐT và tên người đăng thật -> thư mục data/ KHÔNG được commit
(.gitignore đã chặn) và phải xóa khi kết thúc đồ án.
"""
import argparse
import gzip
import json
from datetime import datetime, timezone
from pathlib import Path

from psycopg.types.json import Jsonb

import db
from config import ROOT_DIR

DATA_DIR = ROOT_DIR / "src" / "database" / "data"

TABLES = {
    "listing_raw": "SELECT source, source_id, url, payload, html, payload_hash, crawled_at "
                   "FROM raw.listing_raw ORDER BY raw_id",
    "listing_seen": "SELECT source, source_id, first_seen_at, last_seen_at "
                    "FROM raw.listing_seen ORDER BY source, source_id",
    "poster_raw": "SELECT source, source_poster_id, payload, payload_hash, crawled_at "
                  "FROM raw.poster_raw ORDER BY raw_id",
}

INSERT = {
    "listing_raw": """
        INSERT INTO raw.listing_raw (source, source_id, url, payload, html, payload_hash, crawled_at)
        VALUES (%(source)s, %(source_id)s, %(url)s, %(payload)s, %(html)s, %(payload_hash)s, %(crawled_at)s)
        ON CONFLICT (source, source_id, payload_hash) DO NOTHING
    """,
    "listing_seen": """
        INSERT INTO raw.listing_seen (source, source_id, first_seen_at, last_seen_at)
        VALUES (%(source)s, %(source_id)s, %(first_seen_at)s, %(last_seen_at)s)
        ON CONFLICT (source, source_id) DO UPDATE SET
            first_seen_at = LEAST(raw.listing_seen.first_seen_at, EXCLUDED.first_seen_at),
            last_seen_at  = GREATEST(raw.listing_seen.last_seen_at, EXCLUDED.last_seen_at)
    """,
    "poster_raw": """
        INSERT INTO raw.poster_raw (source, source_poster_id, payload, payload_hash, crawled_at)
        VALUES (%(source)s, %(source_poster_id)s, %(payload)s, %(payload_hash)s, %(crawled_at)s)
        ON CONFLICT (source, source_poster_id, payload_hash) DO NOTHING
    """,
}


def _path(data_dir: Path, table: str) -> Path:
    return data_dir / f"raw_{table}.jsonl.gz"


def export(data_dir: Path = DATA_DIR) -> dict:
    data_dir.mkdir(parents=True, exist_ok=True)
    counts: dict[str, dict[str, int]] = {}
    with db.connect() as conn:
        for table, sql in TABLES.items():
            per_source: dict[str, int] = {}
            with gzip.open(_path(data_dir, table), "wt", encoding="utf-8") as f:
                for row in conn.execute(sql):
                    per_source[row["source"]] = per_source.get(row["source"], 0) + 1
                    f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
            counts[table] = per_source
    manifest = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "note": "Dữ liệu thật thu thập từ Phongtro123 và Chợ Tốt. Có SĐT/tên: không commit, xóa sau đồ án.",
        "counts": counts,
    }
    (data_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def import_(data_dir: Path = DATA_DIR, source: str | None = None) -> dict:
    """Nạp bản lưu vào raw.*; trả về số dòng mới theo bảng."""
    if not (data_dir / "manifest.json").exists():
        raise FileNotFoundError(f"Không có bản lưu trong {data_dir}. Chạy 'export' khi có dữ liệu.")
    added = {}
    with db.connect() as conn:
        for table in TABLES:
            n = 0
            with gzip.open(_path(data_dir, table), "rt", encoding="utf-8") as f:
                for line in f:
                    row = json.loads(line)
                    if source and row["source"] != source:
                        continue
                    if "payload" in row:
                        row["payload"] = Jsonb(row["payload"])
                    n += conn.execute(INSERT[table], row).rowcount
            added[table] = n
    return added


def has_snapshot(data_dir: Path = DATA_DIR) -> bool:
    return (data_dir / "manifest.json").exists()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Xuất/nhập bản lưu dữ liệu thô thật")
    ap.add_argument("action", choices=["export", "import"])
    ap.add_argument("--source", help="chỉ nhập một nguồn (phongtro123/chotot)")
    ap.add_argument("--dir", type=Path, default=DATA_DIR)
    args = ap.parse_args()
    if args.action == "export":
        print(json.dumps(export(args.dir), ensure_ascii=False, indent=2))
    else:
        print(import_(args.dir, args.source))
