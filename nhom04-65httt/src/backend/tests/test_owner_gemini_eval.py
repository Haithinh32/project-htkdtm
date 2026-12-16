import json

from etl import owner_gemini_eval as ev
from etl.ai_client import AIClient


class FakeGemini:
    enabled = True
    calls = 0

    def __init__(self, answers):
        self.answers = answers
        self.sent = []

    def classify(self, posters):
        self.calls += 1
        self.sent.extend(posters)
        return {"items": [{"id": p["id"], "group": self.answers[len(self.sent) - len(posters) + p["id"]],
                           "owner_score": 50, "reason": "x"} for p in posters]}, "fake"


def row(sid, label, n_listings=1, n_locations=1, desc="Nhà tôi cho thuê, gọi 0912345678"):
    return {"sample_id": sid, "label": label, "source": "chotot", "texts": ["Cho thuê phòng 0912345678"],
            "description": desc, "features": {"n_listings": n_listings, "n_locations": n_locations,
                                              "n_property_types": 1, "source_active_ads": 0, "is_company_ad": None}}


def test_load_rows_chi_lay_mau_test(tmp_path):
    rows = [row(f"s{i}", "chinh_chu") for i in range(3)]
    (tmp_path / "m.json").write_text(json.dumps({"batch_id": "b", "rows": rows}), encoding="utf-8")
    gold = {"batch_id": "b", "rows": [{"sample_id": r["sample_id"], "label": "moi_gioi", "label_source": "manual"}
                                      for r in rows]}
    (tmp_path / "g.json").write_text(json.dumps(gold), encoding="utf-8")
    (tmp_path / "s.json").write_text(json.dumps({"batch_id": "b", "test_sample_ids": ["s2", "s0"]}), encoding="utf-8")
    out = ev.load_rows(tmp_path / "m.json", tmp_path / "g.json", tmp_path / "s.json")
    assert [r["sample_id"] for r in out] == ["s2", "s0"] and {r["label"] for r in out} == {"moi_gioi"}


def test_precision_chinh_chu_va_luat_chan():
    rows = [row("a", "chinh_chu"), row("b", "chinh_chu"), row("c", "moi_gioi", n_listings=30),
            row("d", "moi_gioi"), row("e", "pass_phong")]
    gem = FakeGemini(["chinh_chu", "chua_ro", "chinh_chu", "moi_gioi", "pass_phong"])
    rep = ev.run(rows, gemini=gem, ai=AIClient(base_url=""), batch=2)
    g = rep["methods"]["gemini"]
    assert g["by_group"]["chinh_chu"] == {"support": 2, "predicted": 2, "precision": 0.5, "recall": 0.5, "f1": 0.5}
    assert g["coverage"] == 0.8 and not g["meets_target"]
    guarded = rep["methods"]["gemini+chặn hành vi"]
    # người 30 tin bị chặn -> chỉ còn 1 lần đoán chính chủ và đúng
    assert guarded["owner_precision"] == 1.0 and guarded["meets_target"]
    assert gem.calls == 3


def test_gui_gemini_khong_co_mo_ta_va_sdt():
    gem = FakeGemini(["chinh_chu"])
    ev.run([row("a", "chinh_chu")], gemini=gem, ai=AIClient(base_url=""))
    sent = json.dumps(gem.sent, ensure_ascii=False)
    assert "0912345678" not in sent and "Nhà tôi" not in sent and "sample_id" not in sent
