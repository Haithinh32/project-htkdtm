from datetime import datetime

from pydantic import BaseModel

from admin.enums import JobName


class ScheduleItemOut(BaseModel):
    job: JobName
    title: str
    rule: str
    next_run_at: datetime


class ScheduleOut(BaseModel):
    enabled: bool
    updated_at: datetime | None
    updated_by: str | None
    items: list[ScheduleItemOut]
    total: int


class ScheduleUpdateIn(BaseModel):
    enabled: bool
