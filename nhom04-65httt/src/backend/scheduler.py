"""Phase 7 (Thịnh): lịch chạy tự động bằng APScheduler (đề cương mục 12.3).

    python scheduler.py                 # chạy lịch (giữ tiến trình)
    python scheduler.py --list          # xem các job và giờ chạy kế tiếp
    python scheduler.py --once pipeline # chạy ngay một job rồi thoát

Các job (giờ Việt Nam, đổi được trong .env):
- pipeline   SCHEDULE_PIPELINE_HOURS (mặc định 6,12,18): crawl -> ETL (chấm Owner Score) -> tạo lead -> cảnh báo
- alert      mỗi SCHEDULE_ALERT_MINUTES phút (mặc định 15): email khi nguồn bị chặn / thiếu trường bất thường
- sync       hằng ngày SCHEDULE_SYNC_TIME (mặc định 23:30): đồng bộ trạng thái lead EspoCRM về kho
- retention  hằng đêm SCHEDULE_RETENTION_TIME (mặc định 02:00): xóa dữ liệu quá hạn / theo yêu cầu
- recommend  hằng tuần SCHEDULE_RECOMMEND (mặc định mon 07:00): khuyến nghị + email cho môi giới

Mỗi bước chạy thành tiến trình con `python -m ...` (Scrapy không chạy lại được trong cùng
tiến trình). Các job chạy lần lượt, không chồng lên nhau. Bước nào lỗi thì dừng job đó và
gửi email cảnh báo cho quản trị viên (ALERT_EMAIL_TO), gồm cả trường hợp ETL lỗi.

Đề cương: hỏi giảng viên trước khi bật chạy định kỳ. Trong Docker Compose, service scheduler
chỉ chạy khi bật profile: docker compose --profile scheduler up -d
"""
from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

import config  # noqa: F401  (nạp .env trước khi đọc biến lịch)

log = logging.getLogger("scheduler")

BACKEND_DIR = Path(__file__).resolve().parent
TZ = "Asia/Ho_Chi_Minh"
STEP_TIMEOUT = int(os.getenv("SCHEDULE_STEP_TIMEOUT", str(6 * 3600)))   # giây
CRAWL_MAX_PAGES = os.getenv("SCHEDULE_CRAWL_MAX_PAGES", "2")

# Mỗi job là danh sách bước; mỗi bước là đối số cho `python -m`
JOBS: dict[str, list[list[str]]] = {
    "pipeline": [
        ["crawler.run_all", "--etl", "--max-pages", CRAWL_MAX_PAGES],
        ["crm", "push-leads"],
        ["jobs.alert"],
    ],
    "alert": [["jobs.alert"]],
    "sync": [["crm", "sync"]],
    "retention": [["jobs.retention", "run"]],
    "recommend": [["recommend"]],
}


def _hm(value: str) -> tuple[str, str]:
    hour, minute = value.strip().split(":")
    return hour, minute


def triggers() -> dict[str, CronTrigger]:
    sync_h, sync_m = _hm(os.getenv("SCHEDULE_SYNC_TIME", "23:30"))
    ret_h, ret_m = _hm(os.getenv("SCHEDULE_RETENTION_TIME", "02:00"))
    reco_day, reco_time = os.getenv("SCHEDULE_RECOMMEND", "mon 07:00").split()
    reco_h, reco_m = _hm(reco_time)
    return {
        "pipeline": CronTrigger(hour=os.getenv("SCHEDULE_PIPELINE_HOURS", "6,12,18"), minute=0, timezone=TZ),
        "alert": CronTrigger(minute=f"*/{int(os.getenv('SCHEDULE_ALERT_MINUTES', '15'))}", timezone=TZ),
        "sync": CronTrigger(hour=sync_h, minute=sync_m, timezone=TZ),
        "retention": CronTrigger(hour=ret_h, minute=ret_m, timezone=TZ),
        "recommend": CronTrigger(day_of_week=reco_day, hour=reco_h, minute=reco_m, timezone=TZ),
    }


def run_step(args: list[str]) -> tuple[int, str]:
    """Chạy `python -m <args>` trong thư mục backend; trả (mã thoát, phần cuối output)."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    try:
        proc = subprocess.run(
            [sys.executable, "-m", *args], cwd=BACKEND_DIR, env=env,
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=STEP_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return 124, f"Quá thời gian {STEP_TIMEOUT} giây"
    output = (proc.stdout or "") + (proc.stderr or "")
    for line in output.strip().splitlines()[-5:]:
        log.info("  | %s", line)
    return proc.returncode, "\n".join(output.strip().splitlines()[-20:])


def notify_failure(job: str, step: list[str], code: int, tail: str) -> None:
    """Email cảnh báo cho quản trị viên khi một bước lỗi (vd ETL lỗi)."""
    try:
        from crm.settings import load_settings
        from notify import mailer
        settings = load_settings()
        html = mailer.page(f"Job {job} lỗi", [
            f"<p>Bước <b>{mailer.esc(' '.join(step))}</b> kết thúc với mã {code} "
            f"lúc {datetime.now():%d/%m/%Y %H:%M}.</p>",
            f"<pre>{mailer.esc(tail)}</pre>",
        ])
        mailer.send(settings, settings.alert_email_to, f"[HTKDTM] Cảnh báo: job {job} lỗi", html)
    except Exception as exc:   # gửi mail lỗi không được làm sập scheduler
        log.error("Không gửi được email cảnh báo: %s", exc)


def run_job(name: str) -> bool:
    log.info("== Bắt đầu job %s", name)
    for step in JOBS[name]:
        log.info("-> python -m %s", " ".join(step))
        code, tail = run_step(step)
        if code != 0:
            log.error("Job %s dừng: bước '%s' lỗi (mã %s)", name, " ".join(step), code)
            notify_failure(name, step, code, tail)
            return False
    log.info("== Xong job %s", name)
    return True


def build_scheduler() -> BlockingScheduler:
    sched = BlockingScheduler(
        timezone=TZ,
        executors={"default": ThreadPoolExecutor(1)},   # chạy lần lượt, không chồng job
        job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 3600},
    )
    for name, trigger in triggers().items():
        sched.add_job(run_job, trigger, args=[name], id=name, name=name)
    return sched


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Lịch chạy tự động HTKDTM")
    ap.add_argument("--once", choices=sorted(JOBS), help="chạy ngay một job rồi thoát")
    ap.add_argument("--list", action="store_true", help="liệt kê job và giờ chạy kế tiếp")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if args.once:
        return 0 if run_job(args.once) else 1
    if args.list:
        now = datetime.now().astimezone()
        for name, trigger in triggers().items():
            nxt = trigger.get_next_fire_time(None, now)
            print(f"{name:<10} {nxt:%a %d/%m %H:%M}  {' ; '.join(' '.join(s) for s in JOBS[name])}")
        return 0

    sched = build_scheduler()
    log.info("Scheduler chạy (%s). Ctrl+C để dừng.", TZ)
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("Dừng scheduler")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
