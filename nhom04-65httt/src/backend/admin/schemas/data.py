from datetime import datetime

from pydantic import BaseModel


class CrawlRunOut(BaseModel):
    run_id: int
    source: str
    started_at: datetime
    finished_at: datetime | None
    status: str
    items_fetched: int
    items_new: int
    http_errors: int
    last_http_code: int | None
    error_message: str | None


class CrawlRunListOut(BaseModel):
    items: list[CrawlRunOut]
    total: int


class QualityOut(BaseModel):
    source: str
    field_name: str
    etl_run_at: datetime
    n_total: int
    n_missing: int
    n_invalid: int
    missing_rate: float
    prev_missing_rate: float | None


class QualityListOut(BaseModel):
    items: list[QualityOut]
    total: int
