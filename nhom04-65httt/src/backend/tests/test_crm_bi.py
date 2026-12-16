"""Kiểm thử tích hợp phần của Lộc (phase 5, 6, 7) trên kho dữ liệu thật + EspoCRM giả lập.

Cần một CSDL RIÊNG (tên có chữ "test") đã nạp src/database/01..07 và 06_dw_snapshot.sql.gz
(cách tạo: xem src/backend/crm/README.md, mục Kiểm thử):
    cd src/backend
    set DW_TEST_DSN=postgresql://htkdtm:***@localhost:5432/htkdtm_test
    python -m unittest tests.test_crm_bi -v

Bản kho chia sẻ chưa có Owner Score (phase 4), SĐT mã hóa (ops.contact không được chia sẻ) và nhật ký
crawl, nên setUpClass thêm "dữ liệu mồi" tối thiểu cho các phần đó, gắn trên người đăng / tin THẬT:
điểm cho 40 người đăng có SĐT, SĐT thử +8491xxxxxxx (E.164 như ETL) mã hóa bằng khóa thử, 1 lượt crawl bị chặn và
1 lần tỉ lệ thiếu tăng vọt. Mỗi lần chạy, các bảng CRM/lead/ops của CSDL thử được làm sạch trước.
Các bước chạy theo thứ tự tên (test_1 ... test_7) vì dùng chung kho và EspoCRM giả lập.
"""
from __future__ import annotations

import itertools
import json
import os
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:        # máy chỉ cài requirements.txt chung (chưa có requests) thì bỏ qua, không làm hỏng pytest cả nhóm
    import requests  # noqa: F401
except ImportError:
    raise unittest.SkipTest("Chưa cài requests (pip install requests) cho phần CRM/BI")

from etl.owner_decision import BROKER_MIN_LISTINGS, BROKER_MIN_LOCATIONS
from crm import db, lead_admin, push_leads, sync_status  # noqa: E402
from crm.espo_client import EspoError  # noqa: E402
from crm.settings import load_settings  # noqa: E402
from jobs import alert  # noqa: E402
from notify import mailer  # noqa: E402
from recommend import weekly  # noqa: E402

DSN = os.environ.get("DW_TEST_DSN")
TEST_PHONE_KEY = "test-phone-key"
SEED_POSTERS = 40
FIXTURE_VERSION = "test-fixture"

RESET_SQL = """
TRUNCATE ops.crm_lead_map, ops.job_state, ops.phone_view_log, ops.contact,
         ops.crawl_run, ops.quality_log, dw.fact_lead_activity, dw.dim_broker CASCADE;
DELETE FROM dw.fact_owner_score
 WHERE model_key IN (SELECT model_key FROM dw.dim_model WHERE version = %(v)s);
DELETE FROM dw.dim_model WHERE version = %(v)s;
UPDATE dw.dim_poster SET poster_group = 'chua_xac_dinh' WHERE poster_group <> 'chua_xac_dinh'
   AND NOT EXISTS (SELECT 1 FROM dw.fact_owner_score s WHERE s.poster_key = dim_poster.poster_key);
"""

# Người đăng THẬT có SĐT, còn tin hiển thị, biết quận cũ; ưu tiên tin mới thấy gần đây
SEED_PICK_SQL = """
SELECT p.poster_key, p.phone_hash, p.n_listings, p.n_locations
FROM dw.dim_poster p
JOIN LATERAL (SELECT max(t.full_date) AS last_active
              FROM dw.fact_listing f
              JOIN dw.dim_location l USING (location_key)
              JOIN dw.dim_time t ON t.date_key = coalesce(f.posted_date_key, f.first_seen_date_key)
              WHERE f.poster_key = p.poster_key AND f.is_active AND l.district_old IS NOT NULL) a ON TRUE
WHERE p.phone_hash IS NOT NULL AND a.last_active IS NOT NULL
ORDER BY a.last_active DESC, p.poster_key
LIMIT %(n)s
"""


def seed_test_fixtures(conn) -> list[dict]:
    """Thêm phần kho chia sẻ chưa có. Chỉ chạy trên CSDL thử (tên có chữ 'test')."""
    name = db.fetch_one(conn, "SELECT current_database() AS d")["d"]
    if "test" not in name.lower() and os.environ.get("DW_TEST_ALLOW_DB") != name:
        raise RuntimeError(f"DW_TEST_DSN phải trỏ tới CSDL thử (tên có chữ 'test'), không phải '{name}'")
    if not db.fetch_one(conn, "SELECT count(*) AS n FROM dw.fact_listing")["n"]:
        raise RuntimeError("CSDL thử chưa nạp 06_dw_snapshot.sql.gz (dw.fact_listing trống)")
    for stmt in RESET_SQL.split(";"):
        if stmt.strip():
            db.execute(conn, stmt, {"v": FIXTURE_VERSION} if "%(v)s" in stmt else None)

    ref = db.fetch_one(conn, "SELECT ref_date FROM dw.v_kpi_config")["ref_date"]
    ref_key = db.ensure_date_key(conn, ref)
    models = {}
    for model in ("owner_score", "keyword_baseline"):
        models[model] = db.fetch_one(conn, """
            INSERT INTO dw.dim_model (name, version) VALUES (%s, %s) RETURNING model_key
        """, (model, FIXTURE_VERSION))["model_key"]

    posters = db.fetch_all(conn, SEED_PICK_SQL, {"n": SEED_POSTERS})
    for i, p in enumerate(posters):
        score = 60 + (i * 37) % 40                                   # 60..99, đủ khác nhau
        db.execute(conn, """
            INSERT INTO dw.fact_owner_score (poster_key, model_key, scored_date_key, owner_score,
                                             predicted_group, reasons)
            VALUES (%s, %s, %s, %s, 'chinh_chu', %s), (%s, %s, %s, %s, %s, NULL)
        """, (p["poster_key"], models["owner_score"], ref_key, score,
              json.dumps(["1 tin, 1 khu vực", "có cụm từ 'miễn trung gian'"], ensure_ascii=False),
              p["poster_key"], models["keyword_baseline"], ref_key, 50,
              "chinh_chu" if i % 2 else "moi_gioi"))
        db.execute(conn, "UPDATE dw.dim_poster SET poster_group = 'chinh_chu' WHERE poster_key = %s",
                   (p["poster_key"],))
        db.execute(conn, """
            INSERT INTO ops.contact (phone_hash, phone_enc) VALUES (%s, pgp_sym_encrypt(%s, %s))
        """, (p["phone_hash"], f"+8491{1000000 + i:07d}", TEST_PHONE_KEY))   # E.164 như etl/phone.py

    # 1 lượt Chợ Tốt bị chặn 429; trường area_m2 của Phongtro123 thiếu tăng từ 28% lên 60%
    db.execute(conn, """
        INSERT INTO ops.crawl_run (source, started_at, finished_at, status, items_fetched, http_errors,
                                   last_http_code, error_message)
        VALUES ('phongtro123', now() - interval '2 hours', now() - interval '1 hour', 'success', 500, 0, NULL, NULL),
               ('chotot', now() - interval '1 hour', now() - interval '50 minutes', 'blocked', 120, 3, 429,
                'HTTP 429 Too Many Requests')
    """)
    db.execute(conn, """
        INSERT INTO ops.quality_log (etl_run_at, source, field_name, n_total, n_missing)
        VALUES (now() - interval '1 day', 'phongtro123', 'area_m2', 1000, 280),
               (now(),                    'phongtro123', 'area_m2', 1000, 600)
    """)
    return posters


class FakeEspo:
    """Giả lập các hàm EspoClient được dùng; tự ghi LeadStatusLog như hook PHP."""

    def __init__(self):
        self.records: dict[str, dict[str, dict]] = {e: {} for e in ("Lead", "LeadStatusLog", "PhoneRevealLog",
                                                                   "Team", "User")}
        self.seq = itertools.count(1)
        self.clock_start = datetime.now(timezone.utc) - timedelta(days=2)
        self.ticks = 0
        self.records["Team"] = {"t1": {"id": "t1", "name": "Nhóm Cầu Giấy"},
                                "t2": {"id": "t2", "name": "Nhóm Thanh Xuân"}}
        self.records["User"] = {"u1": {"id": "u1", "name": "Môi giới Test", "emailAddress": "mg@test.local",
                                       "defaultTeamName": "Nhóm Cầu Giấy"}}

    def now(self) -> str:
        """Đồng hồ giả: bắt đầu 2 ngày trước, mỗi lần ghi tiến 10 phút (để đo được số giờ ở mỗi trạng thái)."""
        self.ticks += 1
        return (self.clock_start + timedelta(minutes=10 * self.ticks)).strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def match(rec: dict, where) -> bool:
        for w in where or []:
            v = rec.get(w["attribute"])
            if w["type"] == "equals" and v != w["value"]:
                return False
            if w["type"] == "isNotNull" and v is None:
                return False
            if w["type"] == "greaterThanOrEquals" and (v is None or v < w["value"]):
                return False
        return True

    def iter_all(self, entity, where=None, select=None, order_by=None, order="asc"):
        items = [dict(r) for r in self.records[entity].values() if self.match(r, where)]
        if order_by:
            items.sort(key=lambda r: r.get(order_by) or "")
        return iter(items)

    def find_by(self, entity, attribute, value, select=None):
        return next(self.iter_all(entity, [{"type": "equals", "attribute": attribute, "value": value}]), None)

    def get(self, path, params=None):
        entity, _, rid = path.partition("/")
        if rid not in self.records.get(entity, {}):
            raise EspoError(404, "GET", path, "not found")
        return dict(self.records[entity][rid])

    def create(self, entity, data, skip_duplicate_check=False):
        rid = f"{entity.lower()}{next(self.seq)}"
        rec = {"id": rid, "createdAt": self.now(), "modifiedAt": self.now(), "assignedUserId": None, **data}
        self.records[entity][rid] = rec
        if entity == "Lead":
            self.log_status(rid, None, rec["status"])
        return dict(rec)

    def update(self, entity, rid, data):
        if rid not in self.records[entity]:
            raise EspoError(404, "PUT", f"{entity}/{rid}", "not found")
        rec = self.records[entity][rid]
        old = rec.get("status")
        rec.update(data, modifiedAt=self.now())
        if entity == "Lead" and "status" in data and data["status"] != old:
            self.log_status(rid, old, data["status"])
        return dict(rec)

    def remove(self, entity, rid):
        if self.records[entity].pop(rid, None) is None:
            raise EspoError(404, "DELETE", f"{entity}/{rid}", "not found")

    def log_status(self, lead_id, old, new):
        lid = f"log{next(self.seq)}"
        self.records["LeadStatusLog"][lid] = {
            "id": lid, "leadId": lead_id, "fromStatus": old, "toStatus": new, "createdAt": self.now(),
            "assignedUserId": self.records["Lead"][lead_id].get("assignedUserId")}

    def reveal_phone(self, lead_id, user_id):        # như RevealPhone.php
        lid = f"view{next(self.seq)}"
        self.records["PhoneRevealLog"][lid] = {
            "id": lid, "leadId": lead_id, "phoneHash": self.records["Lead"][lead_id]["phoneHash"],
            "createdById": user_id, "createdAt": self.now()}
        return self.records["Lead"][lead_id]["phoneNumber"]


@unittest.skipUnless(DSN, "Cần DW_TEST_DSN trỏ tới CSDL thử đã nạp kho dữ liệu thật")
class CrmBiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with db.connect(DSN) as conn:
            cls.seeded = seed_test_fixtures(conn)
        cls.preview = tempfile.mkdtemp(prefix="mail_preview_")
        cls.settings = replace(load_settings(), dsn=DSN, phone_enc_key=TEST_PHONE_KEY,
                               mail_preview_dir=cls.preview, alert_email_to=["admin@test.local"],
                               leader_email_to=["leader@test.local"])
        cls.espo = FakeEspo()

    def new_lead_ids(self) -> list[str]:
        return [lid for lid in self.espo.records["Lead"]]

    # ---------------- phase 5 ----------------
    def test_1_push_leads(self):
        r1 = push_leads.run(self.settings, self.espo)
        self.assertEqual(r1.failed, 0, r1.errors)
        self.assertGreater(r1.created, 0)
        lead = next(iter(self.espo.records["Lead"].values()))
        self.assertTrue(lead["phoneNumber"].startswith("+849"))       # giải mã đúng khóa, dạng E.164
        self.assertEqual(len(lead["phoneHash"]), 64)
        self.assertEqual(lead["status"], "moi")
        self.assertIn(lead["teamsIds"][0], {"t1", "t2"})
        self.assertGreaterEqual(lead["listingCount"], 1)
        self.assertIn("miễn trung gian", lead["ownerReason"])
        # Check identities, including the behavior veto even for high Owner Scores.
        expected = {p["phone_hash"].strip() for p in self.seeded
                    if p["n_listings"] < BROKER_MIN_LISTINGS and p["n_locations"] < BROKER_MIN_LOCATIONS}
        self.assertEqual({l["phoneHash"] for l in self.espo.records["Lead"].values()}, expected)
        self.assertEqual(r1.created, len(expected))
        self.assertTrue(all(l["lastPostedAt"] for l in self.espo.records["Lead"].values()))
        # mỗi chủ nhà (cụm) chỉ có 1 lead
        keys = [l["ownerKey"] for l in self.espo.records["Lead"].values()]
        self.assertEqual(len(keys), len(set(keys)))
        # quận cũ trong kho có tiền tố "Quận"/"Huyện" vẫn khớp team_map.json
        self.assertEqual(push_leads.TeamResolver.district_key("Quận Cầu Giấy"), "Cầu Giấy")
        self.assertEqual(push_leads.TeamResolver.district_key("Huyện Gia Lâm"), "Gia Lâm")
        cg = [l for l in self.espo.records["Lead"].values()
              if push_leads.TeamResolver.district_key(l.get("oldDistrict")) in ("Cầu Giấy", "Ba Đình", "Tây Hồ",
                                                                               "Nam Từ Liêm", "Bắc Từ Liêm")]
        self.assertTrue(all(l["teamsIds"] == ["t1"] for l in cg))
        # chạy lại: không tạo trùng, không cập nhật thừa
        r2 = push_leads.run(self.settings, self.espo)
        self.assertEqual((r2.created, r2.updated, r2.failed), (0, 0, 0))
        # mất ánh xạ -> tìm lại theo phoneHash, vẫn không tạo trùng
        with db.connect(DSN) as conn:
            db.execute(conn, "DELETE FROM ops.crm_lead_map WHERE espo_lead_id = %s", (lead["id"],))
        r3 = push_leads.run(self.settings, self.espo)
        self.assertEqual((r3.created, r3.relinked), (0, 1))

    def test_2_sync_status(self):
        lead_id = self.new_lead_ids()[0]
        self.espo.records["Lead"][lead_id]["assignedUserId"] = "u1"
        self.espo.update("Lead", lead_id, {"status": "dang_lien_he"})
        self.espo.update("Lead", lead_id, {"status": "xac_minh_chinh_chu"})
        self.espo.reveal_phone(lead_id, "u1")

        r = sync_status.run(self.settings, self.espo)
        self.assertGreaterEqual(r.activities, 3)
        self.assertEqual(r.phone_views, 1)
        with db.connect(DSN) as conn:
            acts = db.fetch_all(conn, """
                SELECT s.code, b.name AS broker FROM dw.fact_lead_activity a
                JOIN dw.dim_lead_status s ON s.lead_status_key = a.to_status_key
                LEFT JOIN dw.dim_broker b ON b.broker_key = a.broker_key
                WHERE a.espo_lead_id = %s ORDER BY a.changed_at, a.activity_id""", (lead_id,))
            truth = db.fetch_one(conn, """
                SELECT count(*) AS n FROM dw.fact_owner_score s
                JOIN ops.crm_lead_map m ON m.poster_key = s.poster_key
                WHERE m.espo_lead_id = %s AND s.true_group = 'chinh_chu'""", (lead_id,))
            current = db.fetch_one(conn, "SELECT status_code, broker_name FROM dw.v_lead_current "
                                         "WHERE espo_lead_id = %s", (lead_id,))
            views = db.fetch_one(conn, "SELECT count(*) AS n FROM ops.phone_view_log WHERE viewed_by = 'u1'")
        self.assertEqual([a["code"] for a in acts], ["moi", "dang_lien_he", "xac_minh_chinh_chu"])
        self.assertEqual(acts[-1]["broker"], "Môi giới Test")
        self.assertGreater(truth["n"], 0)
        self.assertEqual(current["status_code"], "xac_minh_chinh_chu")
        self.assertEqual(views["n"], 1)
        again = sync_status.run(self.settings, self.espo)          # chạy lại không nhân đôi
        self.assertEqual((again.activities, again.phone_views), (0, 0))

    # ---------------- phase 6 ----------------
    def test_3_recommendations(self):
        # 1 lead "Mới" đã nằm yên 5 ngày (lùi thời điểm trong kho) -> phải bị cảnh báo bỏ quên
        stale_id = self.new_lead_ids()[1]
        with db.connect(DSN) as conn:
            db.execute(conn, "UPDATE dw.fact_lead_activity SET changed_at = changed_at - interval '5 days' "
                             "WHERE espo_lead_id = %s", (stale_id,))
        reco = weekly.run(self.settings, self.espo)          # mốc = ngày có dữ liệu mới nhất
        with db.connect(DSN) as conn:
            self.assertEqual(reco.ref_date, weekly.data_ref_date(conn))
            # số tin bất thường 7 ngày tùy bản kho (có bản không có tin nào): so với chính kho
            expected = db.fetch_one(conn, "SELECT count(*) AS n FROM dw.v_price_anomaly WHERE is_active "
                                          "AND posted_date > %(r)s::DATE - 7 AND posted_date <= %(r)s::DATE",
                                    {"r": reco.ref_date})["n"]
        self.assertTrue(reco.all_call_first())
        self.assertEqual(len(reco.anomalies), min(expected, 10))
        self.assertIn(stale_id, [s["espo_lead_id"] for s in reco.stale_leads])
        self.assertTrue(all(float(a["pct_of_median"]) < 40 for a in reco.anomalies))
        ranked = [l for l in self.espo.records["Lead"].values() if l.get("callPriority")]
        self.assertTrue(ranked, "lead thật trong CRM phải được ghi thứ tự nên gọi")
        files = os.listdir(self.preview)
        self.assertTrue(any("leader" in f for f in files), files)

    def test_4_dashboard_queries(self):
        """Mọi chart của 4 dashboard chạy được trên kho (metric, nhóm, bộ lọc)."""
        from superset import bootstrap
        # Kho mới có 1 lượt crawl thì chưa tin nào biến mất -> biểu đồ "số ngày hiển thị" được phép rỗng
        needs_gone = {"days_visible"}
        with db.connect(DSN) as conn:
            has_gone = db.fetch_one(conn, "SELECT bool_or(NOT is_active) AS g FROM dw.fact_listing")["g"]
            for dash in bootstrap.dashboards():
                for c in dash.charts():
                    p = c.params
                    metrics = p.get("metrics") or [p[k] for k in ("metric", "size") if k in p]
                    dims = ([p["x_axis"]] if p.get("x_axis") else []) + list(p.get("groupby") or []) \
                        + list(p.get("groupbyRows") or []) + list(p.get("groupbyColumns") or [])
                    if p.get("spatial"):
                        dims += [p["spatial"]["latCol"], p["spatial"]["lonCol"]]
                    dims = [d["sqlExpression"] if isinstance(d, dict) else d for d in dims]
                    where = " AND ".join(f["sqlExpression"] for f in p.get("adhoc_filters", [])) or "TRUE"
                    if p.get("query_mode") == "raw":
                        sql = f"SELECT {', '.join(p['all_columns'])} FROM dw.{c.dataset} LIMIT 5"
                    else:
                        sel = ", ".join(dims + [m["sqlExpression"] for m in metrics])
                        sql = f"SELECT {sel} FROM dw.{c.dataset} WHERE {where}" + \
                              (f" GROUP BY {', '.join(dims)}" if dims else "")
                    with self.subTest(chart=c.name):
                        rows = db.fetch_all(conn, sql)
                        if c.key not in needs_gone or has_gone:
                            self.assertTrue(rows, f"chart rỗng: {c.name}")
                    if bootstrap.DATASETS.get(c.dataset):
                        db.fetch_all(conn, f"SELECT {bootstrap.DATASETS[c.dataset]} FROM dw.{c.dataset} LIMIT 1")
        bootstrap.dry_run()

    # ---------------- phase 7 ----------------
    def test_5_alert(self):
        n = alert.run(self.settings)
        self.assertEqual(n, 2)            # chotot bị chặn 429 + area_m2 thiếu tăng 28% -> 60% (dữ liệu mồi)
        self.assertEqual(alert.run(self.settings), 0)          # không gửi lặp
        files = [f for f in os.listdir(self.preview) if "admin_test" in f]
        body = Path(self.preview, files[0]).read_text(encoding="utf-8")
        self.assertIn("chotot", body)
        self.assertIn("area_m2", body)

    def test_6_delete_leads(self):
        lead = next(iter(self.espo.records["Lead"].values()))
        n = lead_admin.delete_leads_by_phone_hash(lead["phoneHash"], self.settings, self.espo)
        self.assertEqual(n, 1)
        self.assertNotIn(lead["id"], self.espo.records["Lead"])
        before = len(self.espo.records["Lead"])
        deleted = lead_admin.delete_expired_leads(replace(self.settings, lead_retention_days=0), self.espo)
        # lead đang "Xác minh"/"Mới" chưa ký gửi -> bị xóa khi hạn = 0 ngày
        self.assertEqual(deleted, before)

    def test_7_mailer_escapes(self):
        body = alert.render([{"source": "<script>", "started_at": datetime.now(), "status": "blocked",
                              "last_http_code": 429, "http_errors": 1, "error_message": "a&b"}], [])
        self.assertNotIn("<script>", body)
        self.assertIn("&lt;script&gt;", body)
        self.assertEqual(mailer.link("javascript:alert(1)", "x"), "")


if __name__ == "__main__":
    unittest.main()
