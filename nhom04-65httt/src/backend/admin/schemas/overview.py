from datetime import datetime

from pydantic import BaseModel

from admin.enums import ServiceName, ServiceStatus


class ServiceOut(BaseModel):
    name: ServiceName
    title: str
    status: ServiceStatus
    detail: str


class StatOut(BaseModel):
    key: str
    title: str
    value: int | None


class CrawlSourceOut(BaseModel):
    source: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    items_fetched: int
    items_new: int


class OverviewOut(BaseModel):
    services: list[ServiceOut]
    stats: list[StatOut]
    last_crawl: list[CrawlSourceOut]
    last_etl_at: datetime | None
