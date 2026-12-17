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
    # hỏi trước người có thể thành lead (có SĐT + tin còn hiển thị đăng gần đây), rồi người còn tin hiển thị,
    # rồi người baseline xếp chính chủ
    order = sql[sql.index("ORDER BY"):]
    assert order.index("ops.contact") < order.index("f.is_active) DESC") < order.index("(p.poster_group = 'chinh_chu') DESC")


def test_khoi_dong_ap_lai_view_lead():
    assert runner.OPS_SQL.name == "05_ops.sql" and runner.OPS_SQL.exists()


def test_refresh_bo_qua_danh_sach_rong():
    class NoConn:
        def execute(self, *a, **k):
            raise AssertionError("không được gọi DB")
    assert owner_decision.refresh_poster_group(NoConn(), []) == 0


def test_dashboard_owner_score_so_voi_tu_khoa():
    from superset import bootstrap as b
    bi = (ROOT_DIR / "src" / "database" / "07_bi_views.sql").read_text(encoding="utf-8")
    assert "CREATE OR REPLACE VIEW dw.v_owner_ai_vs_keyword" in bi
    assert b.OWNER_SCORE_RATE["sqlExpression"] == "AVG(is_ai_owner)"
    # độ chính xác = trong số người từ khóa gán chính chủ, tỉ lệ AI cũng cho là chính chủ
    assert b.AI_VS_KEYWORD["sqlExpression"].startswith("SUM(is_ai_owner * is_keyword_owner)")
    lead = next(d for d in b.dashboards() if d.slug == "lead-hieu-suat")
    names = {c.name for c in lead.charts()}
    assert {"Owner Score (tỉ lệ AI dự đoán chính chủ)", "Độ chính xác Owner Score (AI / từ khóa)"} <= names
    assert not names & set(b.RETIRED_CHARTS)
    assert b.DATASETS["v_owner_ai_vs_keyword"] == "scored_date"
    assert runner.BI_SQL.exists()
