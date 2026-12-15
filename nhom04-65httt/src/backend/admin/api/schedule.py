from fastapi import APIRouter, Depends

from admin.schemas.auth import CurrentUser
from admin.schemas.schedule import ScheduleOut, ScheduleUpdateIn
from admin.security import require_admin
from admin.services import schedule_service

router = APIRouter(prefix="/schedule", tags=["Lịch chạy"])


@router.get("", response_model=ScheduleOut)
async def get_schedule(_: CurrentUser = Depends(require_admin)) -> ScheduleOut:
    return await schedule_service.get_schedule()


@router.put("", response_model=ScheduleOut)
async def update_schedule(body: ScheduleUpdateIn, user: CurrentUser = Depends(require_admin)) -> ScheduleOut:
    return await schedule_service.set_enabled(body.enabled, user)
