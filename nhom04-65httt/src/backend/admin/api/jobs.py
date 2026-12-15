from fastapi import APIRouter, Depends, Query, status

from admin.enums import JobName
from admin.schemas.auth import CurrentUser
from admin.schemas.jobs import JobListOut, JobRunDetailOut, JobRunListOut, JobRunOut, JobRunRequest
from admin.security import require_admin
from admin.services import job_service

router = APIRouter(tags=["Vận hành"])


@router.get("/jobs", response_model=JobListOut)
async def list_jobs(_: CurrentUser = Depends(require_admin)) -> JobListOut:
    return await job_service.list_jobs()


@router.post("/jobs/{name}/runs", response_model=JobRunOut, status_code=status.HTTP_202_ACCEPTED)
async def start_job(name: JobName, body: JobRunRequest,
                    user: CurrentUser = Depends(require_admin)) -> JobRunOut:
    return await job_service.start(name, body, user)


@router.get("/job-runs", response_model=JobRunListOut)
async def list_runs(job: JobName | None = None, limit: int = Query(20, ge=1, le=200), offset: int = Query(0, ge=0),
                    _: CurrentUser = Depends(require_admin)) -> JobRunListOut:
    return await job_service.list_runs(job, limit, offset)


@router.get("/job-runs/{run_id}", response_model=JobRunDetailOut)
async def get_run(run_id: int, _: CurrentUser = Depends(require_admin)) -> JobRunDetailOut:
    return await job_service.get_run(run_id)


@router.post("/job-runs/{run_id}/cancel", response_model=JobRunDetailOut)
async def cancel_run(run_id: int, _: CurrentUser = Depends(require_admin)) -> JobRunDetailOut:
    return await job_service.cancel_run(run_id)
