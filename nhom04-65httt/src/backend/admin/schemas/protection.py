from datetime import datetime

from pydantic import BaseModel, Field


class DeleteRequestIn(BaseModel):
    phone: str = Field(min_length=6, max_length=80, description="SĐT của chủ nhà hoặc phone_hash")


class DeleteRequestOut(BaseModel):
    phone_hash_prefix: str
    delete_requested_at: datetime
    phone_deleted: bool


class DeleteRequestListOut(BaseModel):
    items: list[DeleteRequestOut]
    total: int
    retention_days: int


class PurgeIn(BaseModel):
    confirm: str
