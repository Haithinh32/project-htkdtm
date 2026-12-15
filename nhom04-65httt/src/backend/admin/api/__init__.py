from fastapi import APIRouter

from admin.api import ai, auth, bi, data, jobs, overview, protection, schedule

api_router = APIRouter(prefix="/api")
for module in (auth, overview, bi, ai, jobs, data, protection, schedule):
    api_router.include_router(module.router)


@api_router.get("/health", tags=["Hệ thống"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
