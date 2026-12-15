"""Ứng dụng FastAPI của cổng: /api/* là API, /crm/* là EspoCRM (chuyển tiếp), còn lại là giao diện React."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from admin.api import api_router, crm
from admin.config import admin_settings
from admin.exceptions import NotFoundError, register_handlers
from admin.services import crm_proxy_service, schedule_service
from jobs import runner

log = logging.getLogger("admin")

NO_BUILD_HTML = """<!doctype html><meta charset="utf-8"><title>HTKDTM</title>
<p>Chưa build giao diện. Chạy <code>npm install &amp;&amp; npm run build</code> trong <code>src/frontend</code>,
hoặc dùng <code>docker compose up -d --build admin</code>. API: <a href="/api/docs">/api/docs</a></p>"""


@asynccontextmanager
async def lifespan(_: FastAPI):
    runner.ensure_schema()
    schedule_service.start()
    yield
    schedule_service.shutdown()
    await crm_proxy_service.close()


def create_app() -> FastAPI:
    app = FastAPI(title="Cổng quản trị HTKDTM - Nhóm 4", lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    register_handlers(app)
    app.include_router(api_router)
    app.include_router(crm.router)

    static_dir: Path = admin_settings.static_dir
    if (static_dir / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str):
        if path.startswith("api/"):
            raise NotFoundError("Không có API này")
        file = (static_dir / path).resolve()
        if path and file.is_file() and static_dir.resolve() in file.parents:
            return FileResponse(file)
        index = static_dir / "index.html"
        return FileResponse(index) if index.is_file() else HTMLResponse(NO_BUILD_HTML)

    return app


app = create_app()
