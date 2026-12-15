from datetime import datetime

from pydantic import BaseModel, Field

from admin.enums import JobGroup, JobName, JobParam, JobStatus


class StepOut(BaseModel):
    title: str
    command: str


class JobOut(BaseModel):
    name: JobName
    title: str
    description: str
    group: JobGroup
    params: list[JobParam]
    scheduled: bool
    steps: list[StepOut]
    last_run: "JobRunOut | None" = None


class JobListOut(BaseModel):
    items: list[JobOut]
    total: int


class JobRunRequest(BaseModel):
    max_pages: int | None = Field(default=None, ge=1, le=20)
    demo_password: str | None = Field(default=None, min_length=8, max_length=100)


class JobRunOut(BaseModel):
    id: int
    job: JobName
    title: str
    status: JobStatus
    triggered_by: str
    params: dict
    current_step: str | None
    started_at: datetime
    finished_at: datetime | None
    exit_code: int | None


class JobRunDetailOut(JobRunOut):
    output: str


class JobRunListOut(BaseModel):
    items: list[JobRunOut]
    total: int


JobOut.model_rebuild()
