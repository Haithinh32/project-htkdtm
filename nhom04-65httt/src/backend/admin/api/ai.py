from fastapi import APIRouter, Depends

from admin.schemas.ai import ExtractIn, ExtractOut, ScoreIn, ScoreOut
from admin.schemas.auth import CurrentUser
from admin.security import get_current_user
from admin.services import ai_service

router = APIRouter(prefix="/ai", tags=["Phân tích AI"])


@router.post("/extract", response_model=ExtractOut)
async def extract(body: ExtractIn, _: CurrentUser = Depends(get_current_user)) -> ExtractOut:
    return await ai_service.extract(body)


@router.post("/score", response_model=ScoreOut)
async def score(body: ScoreIn, _: CurrentUser = Depends(get_current_user)) -> ScoreOut:
    return await ai_service.score(body)
