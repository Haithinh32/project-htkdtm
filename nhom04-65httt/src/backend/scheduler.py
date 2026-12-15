"""Phase 7 (Thịnh): lịch chạy tự động bằng APScheduler (đề cương mục 12.3).

Cách dùng chính: bật / tắt lịch trên cổng quản trị (http://localhost:8090, trang "Lịch chạy").
Chạy riêng ngoài cổng quản trị (service scheduler trong Docker Compose hoặc dòng lệnh):

    python scheduler.py                 # chạy lịch (giữ tiến trình)
    python scheduler.py --list          # xem các job và giờ chạy kế tiếp
    python scheduler.py --once pipeline # chạy ngay một job rồi thoát

Các job (giờ Việt Nam, đổi được trong .env):
- pipeline   SCHEDULE_PIPELINE_HOURS (mặc định 6,12,18): crawl -> ETL (chấm Owner Score) -> tạo lead -> cảnh báo
- alert      mỗi SCHEDULE_ALERT_MINUTES phút (mặc định 15): email khi nguồn bị chặn / thiếu trường bất thường
- sync       hằng ngày SCHEDULE_SYNC_TIME (mặc định 23:30): đồng bộ trạng thái lead EspoCRM về kho
- retention  hằng đêm SCHEDULE_RETENTION_TIME (mặc định 02:00): xóa dữ liệu quá hạn / theo yêu cầu
- recommend  hằng tuần SCHEDULE_RECOMMEND (mặc định mon 07:00): khuyến nghị + email cho môi giới

Các bước và bộ chạy nằm ở jobs/runner.py (dùng chung với cổng quản trị): mỗi lần chạy ghi vào
ops.job_run; chỉ một job chạy tại một thời điểm (khóa advisory trong PostgreSQL), job đến giờ mà
đang có job khác chạy thì bỏ lượt. Bước nào lỗi thì dừng job đó và email cho quản trị (ALERT_EMAIL_TO).

Đề cương: hỏi giảng viên trước khi bật chạy định kỳ. Service scheduler chỉ chạy khi bật profile:
docker compose --profile scheduler up -d. Không bật cùng lúc với lịch trên cổng quản trị.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.schedulers.base import BaseScheduler
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

import config  # noqa: F401  (nạp .env trước khi đọc biến lịch)
from jobs import runner
from jobs.runner import JOB_SPECS, JobName

log = logging.getLogger("scheduler")

TZ = "Asia/Ho_Chi_Minh"
SCHEDULED: list[JobName] = [spec.name for spec in JOB_SPECS.values() if spec.scheduled]


def _hm(value: str) -> tuple[str, str]:
    hour, minute = value.strip().split(":")
    return hour, minute


def triggers() -> dict[JobName, CronTrigger]:
    sync_h, sync_m = _hm(os.getenv("SCHEDULE_SYNC_TIME", "23:30"))
    ret_h, ret_m = _hm(os.getenv("SCHEDULE_RETENTION_TIME", "02:00"))
    reco_day, reco_time = os.getenv("SCHEDULE_RECOMMEND", "mon 07:00").split()
    reco_h, reco_m = _hm(reco_time)
    return {
        JobName.PIPELINE: CronTrigger(hour=os.getenv("SCHEDULE_PIPELINE_HOURS", "6,12,18"), minute=0, timezone=TZ),
        JobName.ALERT: CronTrigger(minute=f"*/{int(os.getenv('SCHEDULE_ALERT_MINUTES', '15'))}", timezone=TZ),
        JobName.SYNC: CronTrigger(hour=sync_h, minute=sync_m, timezone=TZ),
        JobName.RETENTION: CronTrigger(hour=ret_h, minute=ret_m, timezone=TZ),
        JobName.RECOMMEND: CronTrigger(day_of_week=reco_day, hour=reco_h, minute=reco_m, timezone=TZ),
    }


WEEKDAYS = {"mon": "Thứ Hai", "tue": "Thứ Ba", "wed": "Thứ Tư", "thu": "Thứ Năm", "fri": "Thứ Sáu",
            "sat": "Thứ Bảy", "sun": "Chủ nhật"}


def rules() -> dict[JobName, str]:
    """Mô tả lịch bằng lời (hiện trên cổng quản trị)."""
    reco_day, reco_time = os.getenv("SCHEDULE_RECOMMEND", "mon 07:00").split()
    return {
        JobName.PIPELINE: f"Hằng ngày lúc {os.getenv('SCHEDULE_PIPELINE_HOURS', '6,12,18')} giờ",
        JobName.ALERT: f"Mỗi {int(os.getenv('SCHEDULE_ALERT_MINUTES', '15'))} phút",
        JobName.SYNC: f"Hằng ngày lúc {os.getenv('SCHEDULE_SYNC_TIME', '23:30')}",
        JobName.RETENTION: f"Hằng đêm lúc {os.getenv('SCHEDULE_RETENTION_TIME', '02:00')}",
        JobName.RECOMMEND: f"{WEEKDAYS.get(reco_day.lower(), reco_day)} hằng tuần lúc {reco_time}",
    }


def next_runs() -> dict[JobName, datetime]:
    now = datetime.now().astimezone()
    return {name: trigger.get_next_fire_time(None, now) for name, trigger in triggers().items()}


def run_job(name: JobName) -> bool:
    return runner.run_blocking(JobName(name), "scheduler")


def add_jobs(sched: BaseScheduler) -> BaseScheduler:
    for name, trigger in triggers().items():
        sched.add_job(run_job, trigger, args=[name], id=name.value, name=name.value)
    return sched


def build_scheduler() -> BlockingScheduler:
    return add_jobs(BlockingScheduler(
        timezone=TZ,
        executors={"default": ThreadPoolExecutor(1)},   # chạy lần lượt, không chồng job
        job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 3600},
    ))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Lịch chạy tự động HTKDTM")
    ap.add_argument("--once", choices=sorted(n.value for n in SCHEDULED), help="chạy ngay một job rồi thoát")
    ap.add_argument("--list", action="store_true", help="liệt kê job và giờ chạy kế tiếp")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if args.list:
        for name, nxt in next_runs().items():
            steps = " ; ".join(" ".join(s.args) for s in JOB_SPECS[name].steps)
            print(f"{name.value:<10} {nxt:%a %d/%m %H:%M}  {steps}")
        return 0
    runner.ensure_schema()
    if args.once:
        return 0 if run_job(JobName(args.once)) else 1

    sched = build_scheduler()
    log.info("Scheduler chạy (%s). Ctrl+C để dừng.", TZ)
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("Dừng scheduler")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
