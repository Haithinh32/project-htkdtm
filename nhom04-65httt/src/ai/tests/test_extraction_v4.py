"""V4 audit and evaluation tests. No paid API calls."""
import json

import pytest

import evaluate_extraction as ev
from audit_extraction_v4 import export_excerpts
from extraction_metrics import EVALUATION_FIELDS, UNREVIEWED


def test_review_file_is_blind_and_cannot_be_overwritten(tmp_path):
    records = [{"source": source, "description": f"Tin {source} 0912345678",
                "features": {"price": 123}, "texts": ["unrelated title"]}
               for source in ("chotot", "phongtro123")]
    path = tmp_path / "review.json"
    export_excerpts({"rows": records}, path, per_source=1)
    raw = path.read_text(encoding="utf8")
    assert "0912345678" not in raw and "unrelated title" not in raw
    rows = json.loads(raw)["rows"]
    assert len(rows) == 2 and all(set(r["labels"].values()) == {UNREVIEWED} for r in rows)
    with pytest.raises(FileExistsError):
        export_excerpts({"rows": records}, path, per_source=1)
    with pytest.raises(ValueError, match="unreviewed"):
        ev.evaluate_labeled_rows(rows, object())


def test_evaluation_batches_and_keeps_local_values(monkeypatch):
    labels = dict.fromkeys(EVALUATION_FIELDS)
    labels.update(price_vnd=3000000, bedrooms=2)
    rows = [dict(sample_id=i, source="chotot", title="Phòng 0912345678", labels=labels)
            for i in range(26)]
    sizes = []

    def batch(items, client):
        sizes.append(len(items))
        assert all("0912345678" not in item["text"] for item in items)
        return ({i["id"]: {"added": {"bedrooms": 2, "price_vnd": 99}} for i in items},
                {"gemini_calls": 1, "sent_to_gemini": len(items)})

    monkeypatch.setattr(ev, "extract_llm_batch", batch)
    monkeypatch.setattr(ev, "predict_stages", lambda text: {
        model: dict(labels, bedrooms=None) for model in ev.MODELS
    })
    report = ev.evaluate_labeled_rows(rows, object())
    assert sizes == [25, 1] and report["gemini_calls"] == 2
    metrics = report["metrics_by_model"]
    assert metrics["M3_verified_local"]["bedrooms"]["fn"] == 26
    assert metrics["M4_verified_gemini"]["bedrooms"]["f1_percent"] == 100
    assert metrics["M4_verified_gemini"]["price_vnd"]["tp"] == 26
