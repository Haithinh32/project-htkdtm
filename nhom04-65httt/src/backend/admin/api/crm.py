"""EspoCRM chạy dưới /crm/ của cổng (không thuộc /api vì là cả ứng dụng EspoCRM)."""
from fastapi import APIRouter, Request
from fastapi.responses import Response

from admin.services import crm_proxy_service

PROXY_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]

router = APIRouter(prefix=crm_proxy_service.CRM_PREFIX, include_in_schema=False)


@router.api_route("", methods=PROXY_METHODS)
@router.api_route("/{path:path}", methods=PROXY_METHODS)
async def crm(request: Request, path: str = "") -> Response:
    return await crm_proxy_service.forward(request, path)
