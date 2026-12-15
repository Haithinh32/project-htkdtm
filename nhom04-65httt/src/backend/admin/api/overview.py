from fastapi import APIRouter, Depends

from admin.schemas.auth import CurrentUser
from admin.schemas.overview import OverviewOut
from admin.security import get_current_user
from admin.services import overview_service

router = APIRouter(prefix="/overview", tags=["Tổng quan"])


@router.get("", response_model=OverviewOut)
async def get_overview(user: CurrentUser = Depends(get_current_user)) -> OverviewOut:
    return await overview_service.overview(user)
