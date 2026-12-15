from fastapi import APIRouter, Depends, Query

from admin.schemas.auth import CurrentUser
from admin.schemas.data import CrawlRunListOut, QualityListOut
from admin.security import require_admin
from admin.services import data_service

router = APIRouter(tags=["Dữ liệu"])


@router.get("/crawl-runs", response_model=CrawlRunListOut)
async def list_crawl_runs(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
                          _: CurrentUser = Depends(require_admin)) -> CrawlRunListOut:
    return await data_service.list_crawl_runs(limit, offset)


@router.get("/quality", response_model=QualityListOut)
async def latest_quality(_: CurrentUser = Depends(require_admin)) -> QualityListOut:
    return await data_service.latest_quality()
