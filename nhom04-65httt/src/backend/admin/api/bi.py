from fastapi import APIRouter, Depends

from admin.schemas.auth import CurrentUser
from admin.schemas.bi import EmbeddedDashboardListOut, GuestTokenOut, GuestTokenRequest
from admin.security import get_current_user
from admin.services import bi_service

router = APIRouter(prefix="/bi", tags=["Báo cáo BI"])


@router.get("/dashboards", response_model=EmbeddedDashboardListOut)
async def list_dashboards(user: CurrentUser = Depends(get_current_user)) -> EmbeddedDashboardListOut:
    return await bi_service.list_dashboards(user)


@router.post("/guest-token", response_model=GuestTokenOut)
async def guest_token(body: GuestTokenRequest, user: CurrentUser = Depends(get_current_user)) -> GuestTokenOut:
    return await bi_service.guest_token(user, body.embedded_id)
