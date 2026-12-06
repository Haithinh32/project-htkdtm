"""Xuất mẫu tin từ raw.listing_raw sang Label Studio để cả nhóm gán nhãn 4 nhóm người đăng.

SĐT trong văn bản được che thành [SĐT] trước khi xuất.
Kết quả: <out>/tasks.json (import vào Label Studio) và <out>/label_config.xml.

Chạy (từ src/backend):  python -m crawler.export_label_studio --n 200
"""
import argparse
import json
import re
from pathlib import Path

import db
from config import ROOT_DIR

PHONE_RE = re.compile(r"(?:\+?84|0)(?:[\s.\-]?\d){8,10}")

LABEL_CONFIG = """<View>
  <Header value="$title"/>
  <Text name="text" value="$text"/>
  <Text name="meta" value="$meta"/>
  <Choices name="poster_group" toName="text" choice="single" showInline="true" required="true">
    <Choice value="chinh_chu" alias="chinh_chu" hint="Chủ nhà trực tiếp cho thuê"/>
    <Choice value="moi_gioi" alias="moi_gioi" hint="Môi giới, nhiều tin nhiều khu vực"/>
    <Choice value="pass_phong" alias="pass_phong" hint="Người thuê nhượng phòng / tìm người ở ghép"/>
    <Choice value="van_hanh_mini" alias="van_hanh_mini" hint="Đơn vị vận hành chung cư mini / căn hộ dịch vụ"/>
  </Choices>
</View>
"""


def mask_phone(text: str | None) -> str:
    return PHONE_RE.sub("[SĐT]", text or "")


def to_task(row: dict) -> dict:
    p = row["payload"]
    if row["source"] == "phongtro123":
        detail = p.get("detail") or {}
        jl = p.get("jsonld", p)
        title = detail.get("title") or jl.get("name")
        text = detail.get("description") or jl.get("description")
        poster = detail.get("poster") or {}
        meta = f"Người đăng: {poster.get('n_listings', '?')} tin · giá {jl.get('priceRange')}"
    else:
        title, text = p.get("subject"), p.get("body")
        meta = f"company_ad={p.get('company_ad')} · {p.get('price_string')} · {p.get('area_name')}"
    return {
        "data": {
            "title": mask_phone(title),
            "text": mask_phone(text),
            "meta": meta,
            "source": row["source"],
            "source_id": row["source_id"],
        }
    }


def export(n: int, out_dir: Path) -> int:
    # Lấy phiên bản mới nhất mỗi tin, chia đều theo nguồn
    sql = """
        WITH latest AS (
            SELECT DISTINCT ON (source, source_id) source, source_id, payload
            FROM raw.listing_raw
            ORDER BY source, source_id, raw_id DESC
        ), ranked AS (
            SELECT *, row_number() OVER (PARTITION BY source ORDER BY random()) AS rn
            FROM latest
        )
        SELECT source, source_id, payload FROM ranked
        ORDER BY rn, source
        LIMIT %s
    """
    with db.connect() as conn:
        rows = conn.execute(sql, (n,)).fetchall()
    tasks = [to_task(r) for r in rows]
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "tasks.json").write_text(json.dumps(tasks, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "label_config.xml").write_text(LABEL_CONFIG, encoding="utf-8")
    return len(tasks)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--out", type=Path, default=ROOT_DIR / "data" / "label_studio")
    args = ap.parse_args()
    print(f"Đã xuất {export(args.n, args.out)} tin vào {args.out}")
