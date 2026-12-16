"""Create editable Label Studio predictions in a separate local review project."""
import argparse
from collections import Counter
from pathlib import Path
import re

from extraction_metrics import EVALUATION_FIELDS, SKIP
from label_extraction_raw import CONFIG, parse_value
from label_studio_setup import LabelStudio, read_env
from owner_dataset import read_json, write_json

VERSION = "M3-local-review-v1"
TITLE = "Bóc tách RAW V4 - Bản rà soát"
HINTS = {
    "price_vnd": r"\d\s*(?:tr\b|tr\d|triệu|k\b|đ\b|vnd)|giá thuê",
    "area_m2": r"\d\s*m[²2]|diện tích",
    "bedrooms": r"\d\s*(?:pn|ngủ)|phòng ngủ",
    "property_type": r"phòng|căn|nhà|chung cư|studio|ccmn",
    "address": r"địa chỉ|đ/c|ngõ|ngách|đường|phố|phường|quận|huyện|xã ",
    "owner_name": r"\b(?:anh|chị|cô|chú|gặp|mr|ms)\b",
}


def suggest(text, values):
    values = dict(values)
    address = re.search(r"(?i)(?:địa chỉ|đ/c)\s*[:\-]?\s*([^\n.;|]{4,100})(?=[\n.;|]|$)", text)
    if address and not re.search(r"(?i)giá|triệu|liên hệ|\[SĐT\]|diện tích", address[1]):
        values["address"] = address[1].strip()
    for field in ("owner_name", "address"):
        if values.get(field):
            original = re.search(re.escape(values[field]), text, re.I)
            values[field] = original[0] if original else None
    result = []
    for field in EVALUATION_FIELDS:
        v = values.get(field)
        if v is None:
            v = SKIP if re.search(HINTS[field], text, re.I) else "-"
        value = str(v)
        parse_value(field, value)
        choice = field == "property_type"
        result.append({"id": field, "from_name": field, "to_name": "listing",
                       "type": "choices" if choice else "textarea",
                       "value": {"choices" if choice else "text": [value]}})
    return result


def generate(tasks):
    from evaluate_extraction import predict_stages

    output = []
    for task in tasks:
        data = task["data"]
        text = data["text"]
        values = predict_stages(text)["M3_verified_local"]
        pred = {"model_version": VERSION, "result": suggest(text, values)}
        output.append({"data": dict(data, review_source=VERSION), "predictions": [pred]})
    return output


def publish(ls, tasks):
    project = ls.find_project(TITLE)
    if not project:
        project = ls.call("POST", "/api/projects", {
            "title": TITLE, "label_config": CONFIG, "maximum_annotations": 1,
            "description": "Gợi ý tự động từ bộ bóc tách cục bộ. Kiểm tra từng trường trước khi lưu.",
            "show_skip_button": False, "show_collab_predictions": True,
            "model_version": VERSION,
        })
    url = f"/api/projects/{project['id']}"
    info = ls.call("GET", url)
    if info["model_version"] != VERSION:
        raise ValueError("Unexpected project model")
    if not info["task_number"]:
        ls.call("POST", url + "/import", tasks)
    # The bulk export may return only prediction IDs. Request full result objects.
    page = ls.call("GET", f"/api/tasks?project={project['id']}&page_size=100&fields=all")
    saved = page["tasks"]
    if page["total"] != len(tasks) or len(saved) != len(tasks):
        raise ValueError("Unexpected review project size")
    expected = {t["data"]["sample_id"]: t for t in tasks}
    counts = Counter()
    for task in saved:
        original = expected.pop(task["data"]["sample_id"])
        if task["data"] != original["data"]:
            raise ValueError("Different review text")
        prediction, = task["predictions"]
        if prediction["model_version"] != VERSION or prediction["result"] != original["predictions"][0]["result"]:
            raise ValueError("Prediction mismatch")
        for item in prediction["result"]:
            value = next(iter(item["value"].values()))[0]
            counts[value if value in ("-", SKIP) else "value"] += 1
    if expected:
        raise ValueError("Missing review tasks")
    print(f"{ls.url}/projects/{project['id']}/data", len(saved), dict(counts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["generate", "publish"])
    parser.add_argument("--dir", type=Path, required=True)
    args = parser.parse_args()
    path = args.dir / "review_predictions.json"
    if any((p / ".git").exists() for p in path.resolve().parents):
        raise SystemExit("Use a private folder outside Git")
    if args.command == "generate":
        write_json(path, generate(read_json(args.dir / "tasks.json")))
    else:
        client = LabelStudio("http://127.0.0.1:8091", read_env().get("LABEL_STUDIO_TOKEN"))
        publish(client, read_json(path))
