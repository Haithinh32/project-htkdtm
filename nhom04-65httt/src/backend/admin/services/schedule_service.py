"""Lịch chạy tự động chạy bên trong cổng quản trị, bật / tắt trên giao diện (mặc định TẮT).

Trạng thái lưu ở ops.app_setting nên giữ nguyên khi khởi động lại. Đề cương: hỏi giảng viên
trước khi bật.
"""
from __future__ import annotations

import asyncio
import logging

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.schedulers.background import BackgroundScheduler

import scheduler as schedule_rules
from admin import db
from admin.enums import SettingKey
from admin.schemas.auth import CurrentUser
from admin.schemas.schedule import ScheduleItemOut, ScheduleOut
from jobs import runner
from jobs.runner import JOB_SPECS

log = logging.getLogger("admin.schedule")

_scheduler: BackgroundScheduler | None = None


def _is_enabled() -> bool:
    with runner.connect() as conn:
        return runner.get_setting(conn, SettingKey.SCHEDULER_ENABLED.value) == "true"


def start() -> None:
    """Gọi khi cổng quản trị khởi động: tạo scheduler, chạy tiếp nếu lần trước đang bật."""
    global _scheduler
    _scheduler = schedule_rules.add_jobs(BackgroundScheduler(
        timezone=schedule_rules.TZ, executors={"default": ThreadPoolExecutor(1)},
        job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 3600}))
    _scheduler.start(paused=not _is_enabled())
    log.info("Lịch chạy tự động: %s", "BẬT" if _is_enabled() else "TẮT")


def shutdown() -> None:
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)


async def get_schedule() -> ScheduleOut:
    row = await db.fetch_one("SELECT value, updated_at, updated_by FROM ops.app_setting WHERE key = %s",
                             (SettingKey.SCHEDULER_ENABLED.value,))
    rules = schedule_rules.rules()
    items = [ScheduleItemOut(job=name, title=JOB_SPECS[name].title, rule=rules[name], next_run_at=at)
             for name, at in schedule_rules.next_runs().items()]
    return ScheduleOut(enabled=bool(row and row["value"] == "true"), updated_at=row["updated_at"] if row else None,
                       updated_by=row["updated_by"] if row else None, items=items, total=len(items))


def _set_enabled(enabled: bool, user: str) -> None:
    with runner.connect() as conn:
        runner.set_setting(conn, SettingKey.SCHEDULER_ENABLED.value, "true" if enabled else "false", user)
    if _scheduler is not None:
        _scheduler.resume() if enabled else _scheduler.pause()


async def set_enabled(enabled: bool, user: CurrentUser) -> ScheduleOut:
    await asyncio.to_thread(_set_enabled, enabled, user.username)
    log.info("%s %s lịch chạy tự động", user.username, "bật" if enabled else "tắt")
    return await get_schedule()
