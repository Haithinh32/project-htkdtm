from fastapi import APIRouter, Depends, Query, status

from admin.schemas.auth import CurrentUser
from admin.schemas.jobs import JobRunOut
from admin.schemas.protection import DeleteRequestIn, DeleteRequestListOut, PurgeIn
from admin.security import require_admin
from admin.services import protection_service

router = APIRouter(prefix="/data-protection", tags=["Bảo vệ dữ liệu"])


@router.get("/delete-requests", response_model=DeleteRequestListOut)
async def list_delete_requests(limit: int = Query(50, ge=1, le=500),
                               _: CurrentUser = Depends(require_admin)) -> DeleteRequestListOut:
    return await protection_service.list_delete_requests(limit)


@router.post("/delete-requests", response_model=JobRunOut, status_code=status.HTTP_202_ACCEPTED)
async def request_delete(body: DeleteRequestIn, user: CurrentUser = Depends(require_admin)) -> JobRunOut:
    return await protection_service.request_delete(body.phone, user)


@router.post("/purge", response_model=JobRunOut, status_code=status.HTTP_202_ACCEPTED)
async def purge_all(body: PurgeIn, user: CurrentUser = Depends(require_admin)) -> JobRunOut:
    return await protection_service.purge_all(body.confirm, user)
