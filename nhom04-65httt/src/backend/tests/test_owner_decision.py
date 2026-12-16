"""Quyền quyết định nhóm người đăng: AI quyết định lead, baseline từ khóa không."""
import re

from config import ROOT_DIR
from etl import owner_decision, owner_gemini
from jobs import runner

OPS_SQL = (ROOT_DIR / "src" / "database" / "05_ops.sql").read_text(encoding="utf-8")


def lead_view() -> str:
    return OPS_SQL[OPS_SQL.index("CREATE OR REPLACE VIEW ops.v_lead_candidates"):]


def test_thu_tu_quyen_quyet_dinh():
    assert owner_decision.DECIDERS == ("owner_score", "gemini_owner", "keyword_baseline")
    assert "keyword_baseline" not in owner_decision.LEAD_DECIDERS
    sql = owner_decision.REFRESH_GROUP_SQL
    assert "WHEN 'owner_score' THEN 0 WHEN 'gemini_owner' THEN 1 WHEN 'keyword_baseline' THEN 2" in sql
    # mô hình quyền cao hơn thắng trước, rồi mới tới thời điểm chấm
    assert sql.index("CASE m.name") < sql.index("s.scored_at DESC")


def test_view_lead_chi_dung_ai_khong_dung_baseline():
    where = re.search(r"WHERE m\.name IN \(([^)]*)\)", lead_view()).group(1)
    assert {n.strip(" '") for n in where.split(",")} == set(owner_decision.LEAD_DECIDERS)


def test_view_lead_chan_theo_hanh_vi_khop_nguong_python():
    view = lead_view()
    assert f"p.n_listings < {owner_decision.BROKER_MIN_LISTINGS}" in view
    assert f"p.n_locations < {owner_decision.BROKER_MIN_LOCATIONS}" in view


def test_gemini_hoi_ca_nguoi_baseline_da_xep():
    sql = owner_gemini.CANDIDATE_SQL
    assert "poster_group = %(unknown)s" not in sql
    assert "m.name = ANY(%(deciders)s)" in sql
    # người baseline xếp chính chủ (sắp thành lead) được hỏi trước
    assert "ORDER BY (p.poster_group = 'chinh_chu') DESC" in sql


def test_khoi_dong_ap_lai_view_lead():
    assert runner.OPS_SQL.name == "05_ops.sql" and runner.OPS_SQL.exists()


def test_refresh_bo_qua_danh_sach_rong():
    class NoConn:
        def execute(self, *a, **k):
            raise AssertionError("không được gọi DB")
    assert owner_decision.refresh_poster_group(NoConn(), []) == 0
