"""python -m admin  ->  cổng quản trị tại http://ADMIN_HOST:ADMIN_PORT (mặc định 127.0.0.1:8090)."""
import logging
import sys

import uvicorn

from admin.config import admin_settings

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    uvicorn.run("admin.main:app", host=admin_settings.host, port=admin_settings.port, log_level="info")
