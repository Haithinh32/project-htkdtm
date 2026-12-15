"""Bảo vệ dữ liệu cá nhân (Nghị định 13/2023, đề cương mục 13): yêu cầu xóa, xóa toàn bộ."""
from __future__ import annotations

from admin import db
from admin.enums import JobName, JobParam
from admin.exceptions import ValidationError
from admin.schemas.auth import CurrentUser
from admin.schemas.jobs import JobRunOut
from admin.schemas.protection import DeleteRequestListOut, DeleteRequestOut
from admin.services import job_service
from config import settings as etl_settings
from crm.settings import load_settings
from jobs import retention
from jobs.runner import PURGE_CONFIRM


async def list_delete_requests(limit: int) -> DeleteRequestListOut:
    rows = await db.fetch_all(
        "SELECT left(phone_hash, 12) AS phone_hash_prefix, delete_requested_at, "
        "octet_length(phone_enc) = 0 AS phone_deleted FROM ops.contact "
        "WHERE delete_requested_at IS NOT NULL ORDER BY delete_requested_at DESC LIMIT %s", (limit,))
    total = await db.fetch_one("SELECT count(*) AS n FROM ops.contact WHERE delete_requested_at IS NOT NULL")
    return DeleteRequestListOut(items=[DeleteRequestOut(**r) for r in rows], total=total["n"],
                                retention_days=load_settings().lead_retention_days)


async def request_delete(phone: str, user: CurrentUser) -> JobRunOut:
    """Băm SĐT ngay tại đây: tiến trình con và nhật ký chỉ thấy phone_hash, không thấy số thật."""
    if not etl_settings.phone_hash_salt:
        raise ValidationError("Chưa đặt PHONE_HASH_SALT trong .env")
    try:
        phone_hash = retention.to_hash(phone)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    return await job_service.launch(JobName.DELETE_REQUEST, {JobParam.PHONE_HASH.value: phone_hash}, user)


async def purge_all(confirm: str, user: CurrentUser) -> JobRunOut:
    if confirm != PURGE_CONFIRM:
        raise ValidationError(f"Gõ đúng {PURGE_CONFIRM} để xác nhận xóa toàn bộ dữ liệu thật")
    return await job_service.launch(JobName.PURGE_ALL, {JobParam.CONFIRM.value: confirm}, user)
