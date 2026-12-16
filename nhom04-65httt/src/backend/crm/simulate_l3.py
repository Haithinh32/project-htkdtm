"""L3 GIẢ LẬP: môi giới xác minh lead, để đo độ chính xác Owner Score khi nhóm không gọi điện được.

    python -m crm.simulate_l3              # ghi dữ liệu giả lập vào kho (chạy lại được, ghi đè lần trước)
    python -m crm.simulate_l3 --dry-run    # chỉ in kế hoạch, không ghi
    python -m crm.simulate_l3 --reset      # xóa toàn bộ dữ liệu giả lập

Đầu vào: docs/l3-gia-lap.csv. Mỗi dòng là một người đăng mà mô hình đoán là chính chủ (sẽ thành lead),
kèm quyết định "nhóm thật" do người đóng vai môi giới đọc tiêu đề tin và hành vi đăng (số tin, số khu vực)
theo quy tắc gán nhãn H1 (docs/owner-labeling.md). Không gọi điện; không chắc thì "khong_du_can_cu".
Nhóm có thể sửa cột quyet_dinh rồi chạy lại.

Ghi vào kho dw, CHỈ phần giả lập, nhận biết được và xóa được:
- dw.dim_broker: 4 môi giới "Môi giới N (giả lập)", espo_user_id 'SIM-moigioiN'.
- dw.fact_lead_activity: lịch sử trạng thái, espo_lead_id 'SIM-<poster_key>'. Thời điểm rải trong 3 tuần
  trước ngày mốc của kho (ref_date) để chart theo tuần có nhiều điểm; khoảng cách giữa các bước sinh ngẫu
  nhiên (seed cố định, chạy lại ra cùng kết quả).
- dw.fact_owner_score.true_group: nhóm thật của người đăng đã "xác minh".

Không đụng EspoCRM và không đụng dữ liệu lead thật. Báo cáo phải ghi rõ đây là số liệu GIẢ LẬP.
"""
from __future__ import annotations

import argparse
import csv
import logging
import random
import sys
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

from . import db
from .settings import load_settings

log = logging.getLogger(__name__)

VN_TZ = timezone(timedelta(hours=7))
CSV_PATH = Path(__file__).resolve().parents[3] / "docs" / "l3-gia-lap.csv"
PREFIX = "SIM-"
BROKERS = [(f"{PREFIX}moigioi{i}", f"Môi giới {i} (giả lập)") for i in range(1, 5)]
TEAM = "Nhóm giả lập"
GROUPS = {"chinh_chu", "moi_gioi", "van_hanh_mini", "pass_phong"}
SKIP = "khong_du_can_cu"
WEEKS = 3
SEED = 42

RESET_SQL = [
    f"DELETE FROM dw.fact_lead_activity WHERE espo_lead_id LIKE '{PREFIX}%%'",
    # chỉ xóa nhóm thật của người đăng không có lead thật nào (lead thật đồng bộ từ EspoCRM giữ nguyên)
    f"""UPDATE dw.fact_owner_score s SET true_group = NULL
        WHERE s.poster_key = ANY(%(posters)s) AND s.true_group IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM dw.fact_lead_activity a
                          WHERE a.poster_key = s.poster_key AND a.espo_lead_id NOT LIKE '{PREFIX}%%')""",
    f"DELETE FROM dw.dim_broker WHERE espo_user_id LIKE '{PREFIX}%%'",
]


@dataclass
class Decision:
    poster_key: int
    group: str          # chinh_chu | moi_gioi | van_hanh_mini | pass_phong | khong_du_can_cu
    reason: str


def read_decisions(path: Path) -> list[Decision]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        group = (r.get("quyet_dinh") or "").strip()
        if group not in GROUPS | {SKIP}:
            raise ValueError(f"poster_key {r.get('poster_key')}: quyet_dinh '{group}' không hợp lệ")
        out.append(Decision(int(r["poster_key"]), group, (r.get("ly_do") or "").strip()))
    return out


def plan_steps(decisions: list[Decision], ref_end: datetime, seed: int = SEED) -> list[dict]:
    """Sinh lịch sử trạng thái cho từng lead. Mọi thời điểm <= ref_end."""
    rnd = random.Random(seed)
    span_h = WEEKS * 7 * 24
    steps = []
    for i, d in enumerate(decisions):
        broker = BROKERS[i % len(BROKERS)][0]
        t = ref_end - timedelta(hours=rnd.uniform(72, span_h))      # lead tạo từ 3 ngày đến 3 tuần trước mốc
        path = [("moi", t)]

        def nxt(lo: float, hi: float) -> datetime:
            return path[-1][1] + timedelta(hours=rnd.uniform(lo, hi))

        if d.group == SKIP:
            if rnd.random() < 0.6:                                   # đã liên hệ nhưng không đủ căn cứ
                path.append(("dang_lien_he", nxt(2, 48)))
        else:
            path.append(("dang_lien_he", nxt(2, 48)))
            path.append(("xac_minh_chinh_chu" if d.group == "chinh_chu" else "loai_moi_gioi", nxt(1, 36)))
            if d.group == "chinh_chu" and rnd.random() < 0.4:        # một phần chủ nhà đồng ý ký gửi
                path.append(("da_ky_gui", nxt(24, 120)))
                if rnd.random() < 0.5:
                    path.append(("da_cho_thue", nxt(48, 240)))
        prev = None
        for code, at in path:
            if at > ref_end:
                break
            steps.append({"lead": f"{PREFIX}{d.poster_key}", "poster_key": d.poster_key, "broker": broker,
                          "from": prev[0] if prev else None, "to": code, "at": at,
                          "hours": round((at - prev[1]).total_seconds() / 3600, 2) if prev else None})
            prev = (code, at)
    return steps


def run(dry_run: bool = False, reset_only: bool = False, csv_path: Path = CSV_PATH) -> dict:
    settings = load_settings()
    decisions = read_decisions(csv_path)
    with db.connect(settings.dsn) as conn:
        posters = [d.poster_key for d in decisions]
        found = {r["poster_key"] for r in db.fetch_all(
            conn, "SELECT poster_key FROM dw.dim_poster WHERE poster_key = ANY(%s)", (posters,))}
        missing = [p for p in posters if p not in found]
        if missing:
            log.warning("Bỏ qua %s người đăng không có trong kho này: %s", len(missing), missing[:10])
        decisions = [d for d in decisions if d.poster_key in found]

        ref = db.fetch_one(conn, "SELECT ref_date FROM dw.v_kpi_config")["ref_date"]
        ref_end = datetime.combine(ref, time(18, 0), tzinfo=VN_TZ)
        steps = plan_steps(decisions, ref_end)
        verified = [d for d in decisions if d.group in GROUPS]
        summary = {"ref_date": ref, "leads": len(decisions), "verified": len(verified),
                   "skipped": len(decisions) - len(verified), "activities": len(steps)}
        if dry_run:
            conn.rollback()
            return summary

        for sql in RESET_SQL:
            db.execute(conn, sql, {"posters": posters})
        if reset_only:
            return {"reset": True}

        status = {r["code"]: r["lead_status_key"]
                  for r in db.fetch_all(conn, "SELECT code, lead_status_key FROM dw.dim_lead_status")}
        brokers = {}
        for uid, name in BROKERS:
            brokers[uid] = db.fetch_one(conn, """
                INSERT INTO dw.dim_broker (espo_user_id, name, team) VALUES (%s, %s, %s) RETURNING broker_key
            """, (uid, name, TEAM))["broker_key"]
        for s in steps:
            db.execute(conn, """
                INSERT INTO dw.fact_lead_activity (espo_lead_id, poster_key, broker_key, from_status_key,
                    to_status_key, changed_date_key, changed_at, hours_in_prev_status, is_conversion)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (s["lead"], s["poster_key"], brokers[s["broker"]], status.get(s["from"]) if s["from"] else None,
                  status[s["to"]], db.ensure_date_key(conn, s["at"].date()), s["at"], s["hours"],
                  s["to"] == "da_ky_gui"))
        for d in verified:
            db.execute(conn, "UPDATE dw.fact_owner_score SET true_group = %s WHERE poster_key = %s",
                       (d.group, d.poster_key))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="crm.simulate_l3", description="L3 giả lập: xác minh lead")
    parser.add_argument("--dry-run", action="store_true", help="chỉ in kế hoạch, không ghi")
    parser.add_argument("--reset", action="store_true", help="xóa toàn bộ dữ liệu giả lập rồi dừng")
    parser.add_argument("--csv", type=Path, default=CSV_PATH, help="file quyết định (mặc định docs/l3-gia-lap.csv)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("L3 GIẢ LẬP - dữ liệu ghi vào kho có mã SIM-, phải ghi rõ 'giả lập' khi đưa vào báo cáo.")
    print(run(dry_run=args.dry_run, reset_only=args.reset, csv_path=args.csv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
