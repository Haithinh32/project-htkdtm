"""Local blind extraction review: RAW -> Label Studio -> validated evaluation JSON."""
import argparse
import json
from collections import Counter
from pathlib import Path
import random
import sys

from extraction_metrics import EVALUATION_FIELDS, SKIP, validate_gold
from label_studio_setup import LabelStudio, read_env
from owner_dataset import BACKEND_DIR, SOURCES, mask_text, read_json, write_json

SQL = """
SELECT DISTINCT ON (source, source_id) source, source_id,
       coalesce(payload->'detail'->>'title', payload->'jsonld'->>'name',
                payload->>'name', payload->>'subject') AS headline,
       coalesce(nullif(payload->'detail'->>'description',''), payload->'jsonld'->>'description',
                payload->>'description', payload->>'body') AS description
FROM raw.listing_raw
WHERE source = 'chotot' OR (source = 'phongtro123' AND nullif(payload->'detail'->>'description', '') IS NOT NULL)
ORDER BY source, source_id, raw_id DESC
"""

CONFIG = """
<View>
  <Header value="$sample_id"/>
  <Text name="listing" value="$text"/>
  <Header value="Chỉ dùng nội dung trên. Nhập - nếu không đề cập, SKIP nếu mơ hồ."/>
  <Header value="Giá thuê tháng (đồng, chỉ nhập số)"/>
  <TextArea name="price_vnd" toName="listing" required="true" rows="1" maxSubmissions="1"/>
  <Header value="Diện tích (m²)"/>
  <TextArea name="area_m2" toName="listing" required="true" rows="1" maxSubmissions="1"/>
  <Header value="Loại hình"/>
  <Choices name="property_type" toName="listing" choice="single" required="true">
    <Choice value="nha_nguyen_can"/><Choice value="chung_cu"/>
    <Choice value="can_ho_mini"/><Choice value="phong_tro"/>
    <Choice value="-"/><Choice value="SKIP"/>
  </Choices>
  <Header value="Số phòng ngủ"/>
  <TextArea name="bedrooms" toName="listing" required="true" rows="1" maxSubmissions="1"/>
  <Header value="Địa chỉ nguyên văn"/>
  <TextArea name="address" toName="listing" required="true" rows="2" maxSubmissions="1"/>
  <Header value="Tên người đăng ghi rõ trong tin"/>
  <TextArea name="owner_name" toName="listing" required="true" rows="1" maxSubmissions="1"/>
</View>
"""


def sample(records, n=50):
    rng = random.Random(42)
    tasks = []
    seen = set()
    for source in SOURCES:
        pool = []
        for row in records:
            if row["source"] != source:
                continue
            title, body = mask_text(row["headline"]), mask_text(row["description"])
            if not title or not body or body.casefold() in seen:
                continue
            seen.add(body.casefold())
            pool.append({"source": source, "text": title + "\n" + body})
        if len(pool) < n:
            raise ValueError(f"Insufficient distinct descriptions for {source}: {len(pool)}")
        tasks.extend(rng.sample(pool, n))
    rng.shuffle(tasks)
    return [{"data": dict(item, sample_id=f"RAW-{i:03}")} for i, item in enumerate(tasks, 1)]


def parse_value(field, value):
    text = value.strip()
    if text == "-":
        return None
    if text == SKIP:
        return SKIP
    if field in ("price_vnd", "bedrooms"):
        if not text.isdecimal():
            raise ValueError("Expected digits without separators")
        text = int(text)
    elif field == "area_m2":
        text = float(text.replace(",", "."))
        if not 0 < text < float("inf"):
            raise ValueError("Expected positive finite area")
    validate_gold(field, text)
    return text


def convert(tasks, expected):
    lookup = {t["data"]["sample_id"]: t["data"] for t in expected}
    rows = []
    for task in tasks:
        data = task["data"]
        sid = data["sample_id"]
        original = lookup.pop(sid, None)
        if "review_source" in data or not original or any(data.get(k) != v for k, v in original.items()):
            raise ValueError("Duplicate or modified task")
        annotations = [a for a in task["annotations"] if not a.get("was_cancelled")]
        if len(annotations) != 1 or task.get("predictions") or annotations[0].get("prediction"):
            raise ValueError(f"{sid}: expected one independent manual annotation")
        labels = {}
        for entry in annotations[0]["result"]:
            field = entry["from_name"]
            values = entry["value"].get("choices" if field == "property_type" else "text", [])
            if field in labels or len(values) != 1 or field not in EVALUATION_FIELDS:
                raise ValueError(f"{sid}: invalid field {field}")
            try:
                labels[field] = parse_value(field, values[0])
            except ValueError as exc:
                raise ValueError(f"{sid}: invalid {field}") from exc
        if set(labels) != set(EVALUATION_FIELDS):
            raise ValueError(f"{sid}: incomplete annotation")
        rows.append(dict(sample_id=sid, source=data["source"], title=data["text"], labels=labels))
    if lookup or not rows:
        raise ValueError("Missing tasks")
    return {"schema_version": 1, "dataset_type": "manual_raw_full", "rows": rows}


def audit_tasks(tasks):
    """Compute only coverage and evidence counts, without reading any labels."""
    from audit_extraction_v4 import audit

    return audit([{"title": t["data"]["text"]} for t in tasks])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["setup", "audit", "export"])
    parser.add_argument("--dir", required=True, type=Path)
    parser.add_argument("--title", default="Bóc tách RAW V4 - 100 tin")
    args = parser.parse_args()
    roots = Path(__file__).resolve().parents
    if any((p / '.git').exists() and args.dir.resolve().is_relative_to(p) for p in roots):
        raise SystemExit("Choose a private folder outside Git")
    path = args.dir / "tasks.json"
    if args.action == "audit":
        print(json.dumps(audit_tasks(read_json(path)), indent=2))
        return
    env = read_env()
    ls = LabelStudio("http://127.0.0.1:8091", env.get("LABEL_STUDIO_TOKEN"))
    project = ls.find_project(args.title)
    if args.action == "setup":
        if not path.exists():
            if project:
                raise SystemExit("Existing project requires the original task file")
            sys.path.insert(0, str(BACKEND_DIR))
            import db
            with db.connect() as conn:
                conn.execute("SET TRANSACTION READ ONLY")
                write_json(path, sample(conn.execute(SQL).fetchall()))
        tasks = read_json(path)
        if not project:
            project = ls.call("POST", "/api/projects", {
                "title": args.title, "label_config": CONFIG, "maximum_annotations": 1,
                "show_skip_button": False,
                "description": "Chỉ gán tay theo tin. Không tra cứu bên ngoài. Không gọi điện.",
            })
        pid = project["id"]
        if not ls.call("GET", f"/api/projects/{pid}")["task_number"]:
            ls.call("POST", f"/api/projects/{pid}/import", tasks)
        if ls.call("GET", f"/api/projects/{pid}")["task_number"] != len(tasks):
            raise SystemExit("Task count mismatch")
        print(f"{ls.url}/projects/{pid}/data", Counter(t["data"]["source"] for t in tasks))
    else:
        if not project:
            raise SystemExit("Project not found")
        pid = project["id"]
        info = ls.call("GET", f"/api/projects/{pid}")
        done = info.get("num_tasks_with_annotations")
        if done is not None and done < info["task_number"]:
            raise SystemExit(f"Reviewed {done}/{info['task_number']}. Finish manual labels before export.")
        tasks = ls.call("GET", f"/api/projects/{pid}/export?exportType=JSON&download_all_tasks=true")
        write_json(args.dir / "gold.json", convert(tasks, read_json(path)))


if __name__ == "__main__":
    main()
