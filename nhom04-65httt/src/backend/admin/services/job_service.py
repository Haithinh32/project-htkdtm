"""Chạy job từ giao diện: giữ khóa chung, chạy nền trong thread, theo dõi qua ops.job_run."""
from __future__ import annotations

import asyncio
import threading

from admin import db
from admin.enums import JobName, JobParam, JobStatus
from admin.exceptions import JobBusyError, NotFoundError, ValidationError
from admin.schemas.auth import CurrentUser
from admin.schemas.jobs import (JobListOut, JobOut, JobRunDetailOut, JobRunListOut, JobRunOut, JobRunRequest,
                                StepOut)
from jobs import runner
from jobs.runner import JOB_SPECS, JobSpec

RUN_COLUMNS = "id, job, status, triggered_by, params, current_step, started_at, finished_at, exit_code"


def _run_out(row: dict, detail: bool = False) -> JobRunOut:
    spec = JOB_SPECS.get(JobName(row["job"]))
    data = {**row, "title": spec.title if spec else row["job"]}
    return JobRunDetailOut(**data) if detail else JobRunOut(**{k: v for k, v in data.items() if k != "output"})


async def list_jobs() -> JobListOut:
    rows = await db.fetch_all(f"SELECT DISTINCT ON (job) {RUN_COLUMNS} FROM ops.job_run ORDER BY job, started_at DESC")
    last = {row["job"]: _run_out(row) for row in rows}
    items = [JobOut(name=s.name, title=s.title, description=s.description, group=s.group, params=list(s.params),
                    scheduled=s.scheduled, last_run=last.get(s.name.value),
                    steps=[StepOut(title=st.title, command="python -m " + " ".join(st.args)) for st in s.steps])
             for s in JOB_SPECS.values() if not s.hidden]
    return JobListOut(items=items, total=len(items))


def _run_in_background(spec: JobSpec, params: dict, triggered_by: str, conn, run_id: int) -> None:
    status, step, tail = runner.execute(conn, run_id, spec, params, triggered_by)
    if status == JobStatus.FAILED:
        runner.notify_failure(spec.name.value, step, tail)


async def launch(name: JobName, params: dict, user: CurrentUser) -> JobRunOut:
    """Bắt đầu một job (kể cả job ẩn như yêu cầu xóa). Đang có job khác chạy thì 409."""
    spec = JOB_SPECS[name]
    params = {**runner.default_params(spec), **{k: v for k, v in params.items() if v is not None}}
    public = {k: v for k, v in params.items() if k != JobParam.DEMO_PASSWORD.value}
    if JobParam.PHONE_HASH.value in public:
        public[JobParam.PHONE_HASH.value] = public[JobParam.PHONE_HASH.value][:12] + "..."
    try:
        conn, run_id = await asyncio.to_thread(runner.acquire, spec, user.username, public)
    except runner.JobBusyError as exc:
        raise JobBusyError(str(exc)) from exc
    threading.Thread(target=_run_in_background, args=(spec, params, user.username, conn, run_id),
                     name=f"job-{run_id}", daemon=True).start()
    return await get_run(run_id)


async def start(name: JobName, request: JobRunRequest, user: CurrentUser) -> JobRunOut:
    spec = JOB_SPECS[name]
    if spec.hidden:
        raise NotFoundError("Job này chỉ chạy từ trang Bảo vệ dữ liệu")
    params = request.model_dump(exclude_none=True)
    unknown = set(params) - {p.value for p in spec.params}
    if unknown:
        raise ValidationError(f"Job {spec.title} không nhận tham số: {', '.join(sorted(unknown))}")
    return await launch(name, params, user)


async def list_runs(job: JobName | None, limit: int, offset: int) -> JobRunListOut:
    where, params = ("WHERE job = %(job)s", {"job": job.value}) if job else ("", {})
    rows = await db.fetch_all(f"SELECT {RUN_COLUMNS} FROM ops.job_run {where} ORDER BY id DESC "
                              f"LIMIT %(limit)s OFFSET %(offset)s", {**params, "limit": limit, "offset": offset})
    total = await db.fetch_one(f"SELECT count(*) AS n FROM ops.job_run {where}", params)
    return JobRunListOut(items=[_run_out(r) for r in rows], total=total["n"])


async def get_run(run_id: int) -> JobRunDetailOut:
    row = await db.fetch_one(f"SELECT {RUN_COLUMNS}, output FROM ops.job_run WHERE id = %s", (run_id,))
    if row is None:
        raise NotFoundError(f"Không có lần chạy {run_id}")
    return _run_out(row, detail=True)


async def cancel_run(run_id: int) -> JobRunDetailOut:
    run = await get_run(run_id)
    if run.status != JobStatus.RUNNING:
        raise ValidationError("Lần chạy này đã kết thúc")
    if not runner.cancel(run_id):
        raise ValidationError("Job này do scheduler riêng chạy, không hủy được từ đây")
    return run
