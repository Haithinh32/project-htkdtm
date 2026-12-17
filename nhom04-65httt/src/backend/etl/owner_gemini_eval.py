"""Đo bộ phân loại người đăng trên tập nhãn tay (Gold V4) theo mục tiêu đề tài:
"tỷ lệ nhận diện tin chính chủ chính xác trên 80%" = precision của nhóm chính chủ.

So sánh trên CÙNG các mẫu:
- api      : API AI hiện tại (/score: baseline từ khóa, hoặc Logistic Regression nếu đã triển khai)
- gemini   : Gemini với đúng prompt và dữ liệu như khi chạy thật (etl/owner_gemini.py: tiêu đề đã
             che SĐT + đặc trưng hành vi, không gửi mô tả, tên, SĐT)
- gemini+chặn : Gemini + luật chặn hành vi của view lead (etl/owner_decision.py)

    python -m etl.owner_gemini_eval --manifest <v4>/manifest.json --gold <v4>/owner_gold.json \
        --split <owner_model_v4>/split.json --out <ngoài repo>/gemini_eval.json

--split: chỉ chấm các mẫu test của Hiếu (cùng tập với bảng LR/baseline trong ai-final-report).
Không có --split thì chấm toàn bộ Gold (Gemini không học từ tập này nên không bị rò rỉ).
File kết quả có nhãn và dự đoán theo sample_id, KHÔNG có tiêu đề: vẫn để ngoài repo.
"""
import argparse
import json
import logging
from collections import Counter
from pathlib import Path

from etl.ai_client import AIClient
from etl.owner_decision import BROKER_MIN_LISTINGS, BROKER_MIN_LOCATIONS
from etl.owner_gemini import DEFAULT_BATCH, GROUPS, GeminiClient, QuotaExhausted, parse_items, poster_payload

log = logging.getLogger(__name__)

NONE = "khong_xep"          # mô hình không xếp nhóm (Gemini "chua_ro", baseline không có từ khóa)
OWNER = "chinh_chu"
TARGET_OWNER_PRECISION = 0.80


def load_rows(manifest_path: Path, gold_path: Path, split_path: Path | None) -> list[dict]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    gold = json.loads(gold_path.read_text(encoding="utf-8"))
    if gold.get("batch_id") != manifest.get("batch_id"):
        raise ValueError("Gold và manifest khác batch")
    by_id = {r["sample_id"]: r for r in manifest["rows"]}
    labels = {r["sample_id"]: r["label"] for r in gold["rows"]
              if r.get("label_source") == "manual" and r.get("label") in GROUPS}
    ids = list(labels)
    if split_path:
        split = json.loads(split_path.read_text(encoding="utf-8"))
        if split.get("batch_id") != manifest["batch_id"]:
            raise ValueError("split.json khác batch")
        ids = [sid for sid in split["test_sample_ids"] if sid in labels]
    return [{**by_id[sid], "label": labels[sid]} for sid in ids]


def to_poster(row: dict) -> dict:
    """Mẫu Gold -> dạng dòng người đăng mà bước Gemini chạy thật dùng."""
    f = row.get("features") or {}
    return {"source": row["source"], "n_listings": f.get("n_listings"), "n_locations": f.get("n_locations"),
            "n_property_types": f.get("n_property_types"), "source_active_ads": f.get("source_active_ads"),
            "is_company_ad": f.get("is_company_ad"), "titles": row.get("texts") or []}


def behavior_blocked(row: dict) -> bool:
    f = row.get("features") or {}
    return (f.get("n_listings") or 0) >= BROKER_MIN_LISTINGS or (f.get("n_locations") or 0) >= BROKER_MIN_LOCATIONS


def metrics(labels: list[str], preds: list[str]) -> dict:
    out: dict = {"n": len(labels), "coverage": round(sum(p != NONE for p in preds) / len(labels), 4),
                 "accuracy": round(sum(p == y for p, y in zip(preds, labels)) / len(labels), 4), "by_group": {}}
    f1s = []
    for g in GROUPS:
        tp = sum(p == g and y == g for p, y in zip(preds, labels))
        n_pred, n_true = sum(p == g for p in preds), sum(y == g for y in labels)
        p = tp / n_pred if n_pred else None
        r = tp / n_true if n_true else None
        f1 = 2 * p * r / (p + r) if p and r else 0.0
        f1s.append(f1)
        out["by_group"][g] = {"support": n_true, "predicted": n_pred, "precision": p and round(p, 4),
                              "recall": r and round(r, 4), "f1": round(f1, 4)}
    out["macro_f1"] = round(sum(f1s) / len(f1s), 4)
    owner = out["by_group"][OWNER]
    out["owner_precision"] = owner["precision"]
    out["meets_target"] = owner["precision"] is not None and owner["precision"] > TARGET_OWNER_PRECISION
    out["confusion"] = {y: dict(Counter(p for p, t in zip(preds, labels) if t == y)) for y in GROUPS}
    return out


def gemini_predict(rows: list[dict], client: GeminiClient, batch: int) -> list[str]:
    preds = [NONE] * len(rows)
    for i in range(0, len(rows), batch):
        chunk = rows[i:i + batch]
        data, _ = client.classify([poster_payload(j, to_poster(r)) for j, r in enumerate(chunk)])
        for j, res in parse_items(data, len(chunk)).items():
            preds[i + j] = res["group"] if res["group"] in GROUPS else NONE
    return preds


def api_predict(rows: list[dict], ai: AIClient) -> tuple[list[str], str]:
    preds, model = [], "?"
    for r in rows:
        # poster_key bắt buộc trong ScoreRequest (schema strict): thiếu là 422
        out = ai._post("/score", {"poster_key": int(r.get("poster_key") or 1),
                                  "source": r["source"], "features": r.get("features") or {},
                                  "texts": (r.get("texts") or [])[:5],
                                  "description": (r.get("description") or "")[:700] or None}) or {}
        model = f"{out.get('model_name', model)}@{out.get('model_version', '')}"
        preds.append(out.get("predicted_group") if out.get("predicted_group") in GROUPS else NONE)
    return preds, model


def run(rows: list[dict], gemini: GeminiClient | None = None, ai: AIClient | None = None,
        batch: int = DEFAULT_BATCH) -> dict:
    labels = [r["label"] for r in rows]
    report: dict = {"samples": len(rows), "labels": dict(Counter(labels)),
                    "target": f"precision chính chủ > {TARGET_OWNER_PRECISION:.0%}",
                    "guard": {"min_listings": BROKER_MIN_LISTINGS, "min_locations": BROKER_MIN_LOCATIONS},
                    "methods": {}, "predictions": {}}
    ai = ai or AIClient()
    if ai.enabled:
        preds, model = api_predict(rows, ai)
        report["methods"][f"api ({model})"] = metrics(labels, preds)
        report["predictions"]["api"] = preds
    gemini = gemini or GeminiClient()
    if gemini.enabled:
        try:
            preds = gemini_predict(rows, gemini, batch)
        except QuotaExhausted as e:
            report["gemini_stopped"] = str(e)
        else:
            guarded = [NONE if p == OWNER and behavior_blocked(r) else p for p, r in zip(preds, rows)]
            report["methods"]["gemini"] = metrics(labels, preds)
            report["methods"]["gemini+chặn hành vi"] = metrics(labels, guarded)
            report["predictions"]["gemini"] = preds
            report["gemini_calls"] = gemini.calls
    report["sample_ids"] = [r["sample_id"] for r in rows]
    report["gold"] = labels
    return report


def summary(report: dict) -> str:
    lines = [f"{report['samples']} mẫu {report['labels']}; mục tiêu: {report['target']}"]
    for name, m in report["methods"].items():
        p = m["owner_precision"]
        lines.append(f"- {name}: precision chính chủ {'-' if p is None else f'{p:.1%}'}"
                     f" ({m['by_group'][OWNER]['predicted']} lần đoán), recall {m['by_group'][OWNER]['recall'] or 0:.1%},"
                     f" macro F1 {m['macro_f1']:.1%}, độ phủ {m['coverage']:.0%}"
                     f" -> {'ĐẠT' if m['meets_target'] else 'CHƯA ĐẠT'}")
    return "\n".join(lines)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    ap = argparse.ArgumentParser(description="Đo phân loại người đăng trên Gold V4")
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--gold", type=Path, required=True)
    ap.add_argument("--split", type=Path, help="split.json của mô hình: chỉ chấm mẫu test")
    ap.add_argument("--out", type=Path, required=True, help="file JSON kết quả (để ngoài repo)")
    ap.add_argument("--batch", type=int, default=DEFAULT_BATCH)
    a = ap.parse_args()
    rep = run(load_rows(a.manifest, a.gold, a.split), batch=a.batch)
    a.out.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(summary(rep))
