"""Phase 6: tạo kết nối kho, dataset, chart và 4 dashboard Superset qua REST API (mục 10 đề cương).

Chạy lại được: tìm theo tên / slug rồi cập nhật, không tạo trùng.

  python superset/bootstrap.py              tạo / cập nhật trên Superset
  python superset/bootstrap.py --export     tải bản export ZIP của 4 dashboard vào superset/export/
  python superset/bootstrap.py --dry-run    chỉ kiểm tra cấu hình, không gọi API

Biến môi trường (hoặc .env của nhóm, cùng tên với docker-compose.yml):
  SUPERSET_ADMIN_USERNAME, SUPERSET_ADMIN_PASSWORD, SUPERSET_PORT (hoặc SUPERSET_URL)
  SUPERSET_DW_URI   chuỗi SQLAlchemy để Superset đọc kho. Để trống thì dùng POSTGRES_USER qua
                    host "postgres" của Docker Compose. Nên dùng role chỉ đọc bi_reader
                    (07_bi_views.sql), xem crm/README.md mục Superset.
  SUPERSET_ROLE_MOIGIOI / SUPERSET_ROLE_TRUONGNHOM  tên role Superset (mặc định MoiGioi / TruongNhom)

Role được tự tạo (quyền như Gamma + quyền đọc đúng các dataset của dashboard role đó xem);
cần FAB_ADD_SECURITY_API = True trong src/superset/superset_config.py. Tài khoản người dùng
thì admin tạo trong Superset (Settings → List Users) và gán role.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crm.settings import load_settings  # noqa: E402  (nạp .env của nhóm)

DB_NAME = "HTKDTM DW"
SCHEMA = "dw"
EXPORT_DIR = Path(__file__).with_name("export")
# dataset -> cột thời gian để bộ lọc "Thời gian" áp được
DATASETS = {
    "v_listing_enriched": "posted_date",
    "v_price_anomaly": "posted_date",
    "v_lead_current": "created_date",
    "v_lead_funnel": "created_date",
    "v_owner_score_eval": "verified_at",
    "v_owner_ai_vs_keyword": "scored_date",
    "v_status_duration": None,
    "v_reco_stale_leads": "created_date",
}
HANOI_VIEWPORT = {"longitude": 105.83, "latitude": 21.02, "zoom": 11.3, "bearing": 0, "pitch": 0}
# Nền OpenStreetMap (khớp DECKGL_BASE_MAP trong src/superset/superset_config.py)
OSM_TILE = "tile://https://tile.openstreetmap.org/{z}/{x}/{y}.png"


# ------------------------------ metrics --------------------------------
def M(sql: str, label: str) -> dict:
    return {"expressionType": "SQL", "sqlExpression": sql, "label": label, "hasCustomLabel": True,
            "optionName": "metric_" + re.sub(r"\W+", "_", label.lower())}


COUNT = M("COUNT(*)", "Số tin")
POSTERS = M("COUNT(*)", "Số người đăng")
OWNER_COUNT = M("SUM(is_owner)", "Tin chính chủ")
OWNER_RATIO = M("AVG(is_owner)", "Tỉ lệ chính chủ")
MEDIAN_PRICE = M("percentile_cont(0.5) WITHIN GROUP (ORDER BY price_vnd)", "Giá thuê trung vị")
MEDIAN_PPM = M("percentile_cont(0.5) WITHIN GROUP (ORDER BY price_per_m2)", "Giá/m² trung vị")
# Bảng tỉ lệ bóc tách (dashboard 1): extract_method, is_complete trong dw.v_listing_enriched
BY_GIVEN = M("SUM((extract_method = 'Trang nguồn cho sẵn')::INT)", "Trang nguồn cho sẵn")
BY_KEYWORD = M("SUM((extract_method = 'Từ khóa, regex')::INT)", "Từ khóa, regex")
BY_AI = M("SUM((extract_method = 'AI (/extract, Gemini)')::INT)", "AI (/extract, Gemini)")
COMPLETE = M("SUM(is_complete)", "Lấy đủ dữ liệu")
INCOMPLETE = M("COUNT(*) - SUM(is_complete)", "Không lấy đủ dữ liệu")
COMPLETE_RATE = M("AVG(is_complete)", "Tỉ lệ bóc tách thành công")
MEDIAN_DAYS = M("percentile_cont(0.5) WITHIN GROUP (ORDER BY days_visible)", "Số ngày hiển thị trung vị")
LEADS = M("COUNT(DISTINCT espo_lead_id)", "Số lead")
CONV_RATE = M("SUM(is_converted)::float / NULLIF(SUM(is_contacted), 0)", "Tỉ lệ chuyển đổi")
ACCURACY = M("AVG(is_correct)", "Độ chính xác")
# Owner Score so với tìm kiếm từ khóa (dw.v_owner_ai_vs_keyword). AI = Logistic Regression nếu đã
# triển khai, chưa có thì Gemini (etl/owner_decision.py).
OWNER_SCORE_RATE = M("AVG(is_ai_owner)", "Owner Score (tỉ lệ AI dự đoán chính chủ)")
AI_VS_KEYWORD = M("SUM(is_ai_owner * is_keyword_owner)::float / NULLIF(SUM(is_keyword_owner), 0)",
                  "Độ chính xác Owner Score (AI / từ khóa)")
# Chart đã đổi tên hoặc bỏ: xóa khỏi Superset khi chạy lại (upsert theo tên nên tên cũ sẽ còn sót)
RETIRED_CHARTS = (
    "Số tin mới", "Số tin mới theo ngày",                    # đổi tên cho đúng nghĩa (đếm tin đã thu thập / theo ngày đăng)
    "Số tin mới thu thập theo ngày (ngày hệ thống lấy về)",  # bản thử, tin mới tính theo ngày đăng trên trang nguồn
    # đo theo lead đã xác minh -> đổi sang so AI với từ khóa
    "Độ chính xác Owner Score", "Độ chính xác baseline từ khóa",
    "Độ chính xác Owner Score theo tuần (so với baseline từ khóa)",
    "Số tin đã thu thập",                                    # thị trường chỉ tính tin còn hạn -> đổi tên KPI
    "Số tin thu thập theo nguồn và cách lấy dữ liệu",        # ghi rõ là mọi tin đã thu thập
)
AVG_HOURS = M("SUM(avg_hours * transitions) / NULLIF(SUM(transitions), 0)", "Số giờ trung bình")

# Tin đã biến mất sau khi được thấy ít nhất 2 ngày (bỏ tin hết hạn ngay từ lần đầu thấy, như dw.v_days_on_market)
GONE_ONLY = {"expressionType": "SQL", "clause": "WHERE", "sqlExpression": "NOT is_active AND days_visible > 1"}
HAS_LATLON = {"expressionType": "SQL", "clause": "WHERE", "sqlExpression": "lat IS NOT NULL"}
# Biểu đồ theo thời gian: chỉ 90 ngày tính đến ngày có dữ liệu mới nhất (vài tin có ngày đăng
# từ nhiều năm trước sẽ kéo giãn trục thời gian). Đổi khoảng khác bằng bộ lọc "Thời gian".
# Cột is_recent tính sẵn trong dw.v_listing_enriched: Superset không cho subquery trong bộ lọc SQL.
RECENT = {"expressionType": "SQL", "clause": "WHERE", "sqlExpression": "is_recent"}
# Số liệu thị trường chỉ tính tin còn hạn: danh mục Phongtro123 vẫn liệt kê tin hết hạn từ nhiều năm trước
# (is_active do etl/owner_merge.py tính theo "Ngày hết hạn" và ngày đăng). Tự thêm cho mọi chart trên
# dataset tin đăng, trừ chart về quá trình thu thập (COLLECTED_CHARTS) và chart đã lọc theo is_active.
ACTIVE_ONLY = {"expressionType": "SQL", "clause": "WHERE", "sqlExpression": "is_active"}
LISTING_DATASETS = ("v_listing_enriched", "v_price_anomaly")
COLLECTED_CHARTS = {"by_source", "extract_rate"}


# ------------------------------- specs ---------------------------------
@dataclass
class Chart:
    key: str
    name: str
    viz: str
    dataset: str
    params: dict
    width: int = 6


@dataclass
class Dashboard:
    slug: str
    title: str
    rows: list[list[Chart]]
    filters: list[tuple[str, str]]          # (tên, cột); "__time__" = bộ lọc thời gian
    roles: list[str] = field(default_factory=list)

    def charts(self) -> list[Chart]:
        return [c for row in self.rows for c in row]


def big(key, name, ds, metric, fmt, width=3):
    return Chart(key, name, "big_number_total", ds, {"metric": metric, "y_axis_format": fmt,
                                                     "header_font_size": 0.4, "subheader_font_size": 0.15}, width)


def line(key, name, ds, x, grain, metrics, groupby=(), width=6, viz="echarts_timeseries_line", **extra):
    return Chart(key, name, viz, ds, {"x_axis": x, "time_grain_sqla": grain, "metrics": metrics,
                                      "groupby": list(groupby), "show_legend": True, "rich_tooltip": True,
                                      **extra}, width)


def bar(key, name, ds, x, metrics, groupby=(), width=6, fmt="SMART_NUMBER", **extra):
    return Chart(key, name, "echarts_timeseries_bar", ds, {"x_axis": x, "metrics": metrics,
                                                           "groupby": list(groupby), "orientation": "vertical",
                                                           "y_axis_format": fmt, "show_legend": True,
                                                           "x_axis_sort_asc": True, **extra}, width)


def raw_table(key, name, ds, columns, order_col, asc, width=12):
    return Chart(key, name, "table", ds, {"query_mode": "raw", "all_columns": columns,
                                          "order_by_cols": [json.dumps([order_col, asc])],
                                          "server_page_length": 20, "row_limit": 1000}, width)


MARKET_FILTERS = [("Thời gian", "__time__"), ("Phường", "ward_name"), ("Loại hình", "property_type"),
                  ("Nguồn", "source_name"), ("Nhóm người đăng", "poster_group")]
L = "v_listing_enriched"


def dashboards() -> list[Dashboard]:
    mg = os.environ.get("SUPERSET_ROLE_MOIGIOI", "MoiGioi")
    tn = os.environ.get("SUPERSET_ROLE_TRUONGNHOM", "TruongNhom")
    return [
        Dashboard("thi-truong", "1. Tổng quan thị trường cho thuê", [
            [big("kpi_new", "Số tin đang cho thuê (còn hạn)", L, COUNT, ",d"),
             big("kpi_owner", "Tỉ lệ chính chủ", L, OWNER_RATIO, ".1%"),
             big("kpi_price", "Giá thuê trung vị (VNĐ)", L, MEDIAN_PRICE, ",.0f"),
             big("kpi_ppm", "Giá/m² trung vị (VNĐ)", L, MEDIAN_PPM, ",.0f")],
            [line("new_by_day", "Số tin theo ngày đăng (90 ngày gần nhất)", L, "posted_date", "P1D", [COUNT], ["source_name"], width=8,
                  adhoc_filters=[RECENT]),
             Chart("poster_mix", "Cơ cấu người đăng", "pie", L,
                   {"groupby": ["poster_group"], "metric": COUNT, "show_labels": True,
                    "label_type": "key_percent", "donut": True}, 4)],
            [bar("owner_by_source", "Tỉ lệ chính chủ theo nguồn", L, "source_name", [OWNER_RATIO], fmt=".0%"),
             line("owner_by_week", "Tin chính chủ theo tuần và loại hình", L, "posted_date", "P1W",
                  [OWNER_COUNT], ["property_type"], viz="echarts_timeseries_bar", stack="Stack",
                  adhoc_filters=[RECENT])],
            [bar("by_source", "Số tin thu thập theo nguồn và cách lấy dữ liệu (mọi tin đã thu thập)", L, "source_name", [COUNT],
                 ["extract_method"], width=5, stack="Stack"),
             Chart("extract_rate", "Tỉ lệ bóc tách theo nguồn (đủ giá, diện tích, loại hình, số phòng ngủ)",
                   "table", L,
                   {"query_mode": "aggregate",
                    "groupby": [{"expressionType": "SQL", "sqlExpression": "source_name", "label": "Nguồn"}],
                    "metrics": [COUNT, BY_GIVEN, BY_KEYWORD, BY_AI, COMPLETE, INCOMPLETE, COMPLETE_RATE],
                    "show_totals": True, "order_desc": True, "timeseries_limit_metric": COUNT,
                    "column_config": {**{m["label"]: {"d3NumberFormat": ",d"} for m in
                                         (COUNT, BY_GIVEN, BY_KEYWORD, BY_AI, COMPLETE, INCOMPLETE)},
                                      "Tỉ lệ bóc tách thành công": {"d3NumberFormat": ".1%"}},
                    "row_limit": 100}, 7)],
        ], MARKET_FILTERS, [mg, tn]),

        Dashboard("nguon-cung", "2. Nguồn cung theo khu vực", [
            [Chart("supply_map", "Bản đồ nhiệt tin chính chủ theo phường", "deck_heatmap", L,
                   {"spatial": {"type": "latlong", "latCol": "lat", "lonCol": "lon"}, "size": OWNER_COUNT,
                    "intensity": 1, "radius_pixels": 40, "aggregation": "SUM",
                    "linear_color_scheme": "blue_white_yellow", "viewport": HANOI_VIEWPORT,
                    "mapbox_style": OSM_TILE, "row_limit": 50000,
                    "adhoc_filters": [HAS_LATLON]}, 7),
             Chart("supply_tree", "Tin chính chủ: quận cũ → phường mới", "treemap_v2", L,
                   {"groupby": ["old_district", "ward_name"], "metric": OWNER_COUNT,
                    "show_labels": True, "show_upper_labels": True}, 5)],
            [bar("supply_district", "Tin chính chủ theo quận cũ (chuột phải → Drill by: phường)", L,
                 "old_district", [OWNER_COUNT, COUNT], width=6),
             bar("days_visible", "Số ngày hiển thị trung vị (tin đã biến mất)", L, "property_type",
                 [MEDIAN_DAYS], adhoc_filters=[GONE_ONLY], width=6)],
            [Chart("supply_table", "Nguồn cung theo phường", "table", L,
                   {"query_mode": "aggregate", "groupby": ["old_district", "ward_name"],
                    "metrics": [COUNT, OWNER_COUNT, OWNER_RATIO, MEDIAN_PRICE], "order_desc": True,
                    "timeseries_limit_metric": OWNER_COUNT, "server_page_length": 25, "row_limit": 500}, 12)],
        ], MARKET_FILTERS, [mg, tn]),

        Dashboard("gia-thue", "3. Giá thuê", [
            [Chart("price_pivot", "Giá thuê trung vị: phường × loại hình", "pivot_table_v2", L,
                   {"groupbyRows": ["ward_name"], "groupbyColumns": ["property_type"], "metrics": [MEDIAN_PRICE],
                    "metricsLayout": "COLUMNS", "aggregateFunction": "Sum", "valueFormat": ",.0f",
                    "rowOrder": "key_a_to_z", "colOrder": "key_a_to_z"}, 7),
             bar("price_hist", "Phân bố giá thuê", L, "price_band", [COUNT], ["property_type"], width=5,
                 stack="Stack")],
            [line("price_trend", "Giá thuê trung vị theo tuần", L, "posted_date", "P1W", [MEDIAN_PRICE],
                  ["property_type"], width=12, y_axis_format=",.0f", adhoc_filters=[RECENT])],
            [raw_table("anomalies", "Tin giá thấp bất thường (< 40% trung vị cùng phường × loại hình)",
                       "v_price_anomaly", ["posted_date", "ward_name", "property_type", "source_name",
                                           "poster_group", "price_vnd", "median_price", "pct_of_median", "url"],
                       "pct_of_median", True)],
        ], MARKET_FILTERS, [mg, tn]),

        Dashboard("lead-hieu-suat", "4. Lead và hiệu suất môi giới", [
            [big("kpi_leads", "Số lead", "v_lead_current", LEADS, ",d", width=2),
             big("kpi_conv", "Tỉ lệ chuyển đổi", "v_lead_current", CONV_RATE, ".1%", width=2),
             big("kpi_owner_rate", "Owner Score (tỉ lệ AI dự đoán chính chủ)", "v_owner_ai_vs_keyword",
                 OWNER_SCORE_RATE, ".1%"),
             big("kpi_acc", "Độ chính xác Owner Score (AI / từ khóa)", "v_owner_ai_vs_keyword",
                 AI_VS_KEYWORD, ".1%"),
             big("kpi_stale", "Lead Mới quá 3 ngày", "v_reco_stale_leads", LEADS, ",d", width=2)],
            [Chart("funnel", "Phễu trạng thái lead", "funnel", "v_lead_funnel",
                   {"groupby": ["stage_name"], "metric": LEADS, "sort_by_metric": True, "show_labels": True,
                    "label_type": "key_value_percent"}, 6),
             bar("conv_by_broker", "Tỉ lệ chuyển đổi theo môi giới", "v_lead_current", "broker_name",
                 [CONV_RATE], fmt=".0%")],
            [bar("ai_vs_keyword", "Từ khóa xếp → AI xếp (số người đăng)", "v_owner_ai_vs_keyword",
                 "keyword_group", [POSTERS], ["ai_group"], stack="Stack"),
             bar("bottleneck", "Số giờ ở mỗi trạng thái trước khi chuyển (tìm chỗ nghẽn)", "v_status_duration",
                 "from_status", [AVG_HOURS], ["broker_name"])],
            [raw_table("stale", "Lead ở trạng thái Mới quá 3 ngày", "v_reco_stale_leads",
                       ["broker_name", "team_name", "ward_name", "owner_score", "created_at", "days_in_status"],
                       "days_in_status", False)],
        ], [("Thời gian", "__time__"), ("Môi giới", "broker_name"), ("Nhóm", "team_name"),
            ("Phường", "ward_name")], [tn]),
    ]


# ------------------------------ builders --------------------------------
def chart_params(chart: Chart, ds_id: int) -> dict:
    params = {"datasource": f"{ds_id}__table", "viz_type": chart.viz, "time_range": "No filter",
              "adhoc_filters": [], "row_limit": 10000, **chart.params}
    filters = params["adhoc_filters"]
    if (chart.dataset in LISTING_DATASETS and chart.key not in COLLECTED_CHARTS
            and not any("is_active" in f.get("sqlExpression", "") for f in filters)):
        params["adhoc_filters"] = [*filters, ACTIVE_ONLY]
    if DATASETS.get(chart.dataset):
        params.setdefault("granularity_sqla", DATASETS[chart.dataset])
    return params


def position_json(dash: Dashboard, ids: dict[str, int]) -> dict:
    pos = {"DASHBOARD_VERSION_KEY": "v2",
           "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
           "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]},
           "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": dash.title}}}
    for r, row in enumerate(dash.rows, 1):
        row_id = f"ROW-{r}"
        pos["GRID_ID"]["children"].append(row_id)
        pos[row_id] = {"type": "ROW", "id": row_id, "children": [], "parents": ["ROOT_ID", "GRID_ID"],
                       "meta": {"background": "BACKGROUND_TRANSPARENT"}}
        for c in row:
            cid = f"CHART-{c.key}"
            pos[row_id]["children"].append(cid)
            pos[cid] = {"type": "CHART", "id": cid, "children": [], "parents": ["ROOT_ID", "GRID_ID", row_id],
                        "meta": {"width": c.width, "height": 30 if c.viz == "big_number_total" else 60,
                                 "chartId": ids[c.key], "sliceName": c.name}}
    return pos


def native_filters(dash: Dashboard, ids: dict[str, int], ds_ids: dict[str, int],
                   ds_cols: dict[str, set[str]]) -> list[dict]:
    out = []
    for label, col in dash.filters:
        if col == "__time__":
            in_scope = [ids[c.key] for c in dash.charts() if DATASETS.get(c.dataset)]
            ftype, targets, control = "filter_time", [{}], {}
        else:
            owners = [c for c in dash.charts() if col in ds_cols.get(c.dataset, set())]
            if not owners:
                continue
            in_scope = [ids[c.key] for c in owners]
            ftype = "filter_select"
            targets = [{"datasetId": ds_ids[owners[0].dataset], "column": {"name": col}}]
            control = {"enableEmptyFilter": False, "defaultToFirstItem": False, "multiSelect": True,
                       "searchAllOptions": False, "inverseSelection": False}
        out.append({
            "id": "NATIVE_FILTER-" + re.sub(r"\W+", "_", col).strip("_"), "name": label, "type": "NATIVE_FILTER",
            "filterType": ftype, "targets": targets, "controlValues": control, "cascadeParentIds": [],
            "defaultDataMask": {"extraFormData": {}, "filterState": {}, "ownState": {}},
            "scope": {"rootPath": ["ROOT_ID"], "excluded": [ids[c.key] for c in dash.charts()
                                                            if ids[c.key] not in in_scope]},
            "chartsInScope": in_scope, "tabsInScope": [], "description": ""})
    return out


# ------------------------------ API client ------------------------------
def rison_str(value: str) -> str:
    return "'" + value.replace("!", "!!").replace("'", "!'") + "'"


class Superset:
    def __init__(self, url: str, user: str, password: str):
        self.url = url.rstrip("/")
        self.s = requests.Session()
        r = self.s.post(f"{self.url}/api/v1/security/login", timeout=30,
                        json={"username": user, "password": password, "provider": "db", "refresh": True})
        r.raise_for_status()
        self.s.headers["Authorization"] = "Bearer " + r.json()["access_token"]
        r = self.s.get(f"{self.url}/api/v1/security/csrf_token/", timeout=30)
        r.raise_for_status()
        self.s.headers.update({"X-CSRFToken": r.json()["result"], "Referer": self.url})

    def call(self, method: str, path: str, raw: bool = False, **kw):
        r = self.s.request(method, f"{self.url}/api/v1/{path}", timeout=120, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"Superset {method} {path} -> {r.status_code}: {r.text[:500]}")
        if raw:
            return r.content
        return r.json() if r.content else None

    def find(self, resource: str, col: str, value: str) -> dict | None:
        q = f"(filters:!((col:{col},opr:eq,value:{rison_str(value)})))"
        res = self.call("GET", f"{resource}/", params={"q": q}).get("result", [])
        return res[0] if res else None

    def upsert(self, resource: str, col: str, value: str, payload: dict) -> int:
        found = self.find(resource, col, value)
        if found:
            self.call("PUT", f"{resource}/{found['id']}", json=payload)
            return found["id"]
        return self.call("POST", f"{resource}/", json=payload)["id"]

    def _all(self, path: str) -> list[dict]:
        out, page = [], 0
        while True:
            res = self.call("GET", path, params={"q": f"(page:{page},page_size:100)"}).get("result", [])
            out += res
            if len(res) < 100:
                return out
            page += 1

    def ensure_roles(self, role_datasets: dict[str, set[str]], ds_ids: dict[str, int]) -> None:
        """Tạo / cập nhật role: quyền như Gamma + datasource_access đúng các dataset role đó cần.

        Cần FAB_ADD_SECURITY_API = True trong superset_config.py (API /api/v1/security/roles/).
        Gán lại toàn bộ quyền mỗi lần chạy, nên sửa tay quyền của 2 role này sẽ bị ghi đè.
        """
        try:
            roles = {r["name"]: r["id"] for r in self._all("security/roles/")}
        except RuntimeError as exc:
            if "-> 404" not in str(exc):
                raise
            print("  ! Superset chưa bật FAB_ADD_SECURITY_API: không tự tạo được role MoiGioi/TruongNhom")
            return
        if "Gamma" not in roles:
            print("  ! Không thấy role Gamma để làm quyền nền, bỏ qua bước tạo role")
            return
        base = [p["id"] for p in self.call("GET", f"security/roles/{roles['Gamma']}/permissions/")["result"]]
        pvm = {(p["permission"]["name"], p["view_menu"]["name"]): p["id"]
               for p in self._all("security/permissions-resources/")}
        for name, datasets in role_datasets.items():
            ds_perms = []
            for ds in sorted(datasets):
                key = ("datasource_access", f"[{DB_NAME}].[{ds}](id:{ds_ids[ds]})")
                if key in pvm:
                    ds_perms.append(pvm[key])
                else:
                    print(f"  ! Không thấy quyền {key[1]} cho role {name}")
            role_id = roles.get(name) or self.call("POST", "security/roles/", json={"name": name})["id"]
            self.call("POST", f"security/roles/{role_id}/permissions",
                      json={"permission_view_menu_ids": sorted(set(base + ds_perms))})
            print(f"Role {name}: quyền Gamma + {len(ds_perms)} dataset {sorted(datasets)}")

    def role_ids(self, names: list[str]) -> list[int]:
        res = self.call("GET", "dashboard/related/roles", params={"q": "(page_size:100)"}).get("result", [])
        by_name = {r["text"]: r["value"] for r in res}
        missing = [n for n in names if n not in by_name]
        if missing:
            print(f"  ! Chưa có role Superset {missing}: tạo role rồi chạy lại để phân quyền dashboard")
        return [by_name[n] for n in names if n in by_name]


# -------------------------------- main ----------------------------------
def dry_run() -> None:
    fake_ds = {name: i for i, name in enumerate(DATASETS, 1)}
    cols = {name: {"ward_name", "property_type", "source_name", "poster_group", "broker_name", "team_name"}
            for name in DATASETS}
    for dash in dashboards():
        ids = {c.key: n for n, c in enumerate(dash.charts(), 100)}
        assert len(ids) == len(dash.charts()), f"{dash.slug}: trùng key chart"
        for row in dash.rows:
            assert sum(c.width for c in row) <= 12, f"{dash.slug}: hàng rộng quá 12 cột"
        for c in dash.charts():
            assert c.dataset in fake_ds, c.dataset
            json.dumps(chart_params(c, fake_ds[c.dataset]))
        json.dumps(position_json(dash, ids))
        json.dumps(native_filters(dash, ids, fake_ds, cols))
        print(f"[dry-run] {dash.slug}: {len(ids)} chart, {len(dash.filters)} bộ lọc, role {dash.roles}")


def run(export: bool = False) -> None:
    st = load_settings()
    if not st.superset_admin_password:
        raise SystemExit("Thiếu SUPERSET_ADMIN_PASSWORD trong .env")
    ss = Superset(st.superset_url, st.superset_admin_user, st.superset_admin_password)

    if export:
        ids = [d["id"] for d in (ss.find("dashboard", "slug", x.slug) for x in dashboards()) if d]
        EXPORT_DIR.mkdir(exist_ok=True)
        data = ss.call("GET", "dashboard/export/", raw=True, params={"q": "!(" + ",".join(map(str, ids)) + ")"})
        out = EXPORT_DIR / "htkdtm_dashboards.zip"
        out.write_bytes(data)
        print(f"Đã export {len(ids)} dashboard -> {out}")
        return

    db_id = ss.upsert("database", "database_name", DB_NAME, {
        "database_name": DB_NAME, "sqlalchemy_uri": st.superset_dw_uri,
        "expose_in_sqllab": True, "allow_run_async": False})
    ds_ids, ds_cols = {}, {}
    for name in DATASETS:
        found = ss.find("dataset", "table_name", name)
        ds_id = found["id"] if found else ss.call("POST", "dataset/", json={
            "database": db_id, "schema": SCHEMA, "table_name": name})["id"]
        if found:
            ss.call("PUT", f"dataset/{ds_id}/refresh")
        ds_ids[name] = ds_id
        ds_cols[name] = {c["column_name"] for c in ss.call("GET", f"dataset/{ds_id}")["result"]["columns"]}
    print(f"Database '{DB_NAME}' id={db_id}, {len(ds_ids)} dataset")

    # Role chỉ được đọc dataset của các dashboard nó được xem (Môi giới không thấy dữ liệu lead)
    role_datasets: dict[str, set[str]] = {}
    for dash in dashboards():
        for role in dash.roles:
            role_datasets.setdefault(role, set()).update(c.dataset for c in dash.charts())
    ss.ensure_roles(role_datasets, ds_ids)

    for name in RETIRED_CHARTS:
        if old := ss.find("chart", "slice_name", name):
            ss.call("DELETE", f"chart/{old['id']}")
            print(f"Xóa chart cũ: {name}")

    for dash in dashboards():
        dash_id = ss.upsert("dashboard", "slug", dash.slug,
                            {"dashboard_title": dash.title, "slug": dash.slug, "published": True})
        ids = {}
        for c in dash.charts():
            ds_id = ds_ids[c.dataset]
            ids[c.key] = ss.upsert("chart", "slice_name", c.name, {
                "slice_name": c.name, "viz_type": c.viz, "datasource_id": ds_id, "datasource_type": "table",
                "params": json.dumps(chart_params(c, ds_id)), "dashboards": [dash_id]})
        meta = {"native_filter_configuration": native_filters(dash, ids, ds_ids, ds_cols),
                "color_scheme": "supersetColors", "refresh_frequency": 0, "cross_filters_enabled": True,
                "expanded_slices": {}, "label_colors": {}, "timed_refresh_immune_slices": []}
        ss.call("PUT", f"dashboard/{dash_id}", json={
            "position_json": json.dumps(position_json(dash, ids)), "json_metadata": json.dumps(meta),
            "roles": ss.role_ids(dash.roles)})
        print(f"Dashboard {dash.slug}: {st.superset_url}/superset/dashboard/{dash.slug}/?standalone=2")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--export", action="store_true")
    a = p.parse_args()
    dry_run() if a.dry_run else run(export=a.export)
