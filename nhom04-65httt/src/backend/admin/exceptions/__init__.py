"""Lỗi nghiệp vụ của cổng quản trị; một handler chung trả về {detail, code}."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from admin.enums import ErrorCode

log = logging.getLogger("admin")


class AppError(Exception):
    status_code = 400
    code = ErrorCode.VALIDATION_ERROR

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class ValidationError(AppError):
    status_code = 422
    code = ErrorCode.VALIDATION_ERROR


class UnauthorizedError(AppError):
    status_code = 401
    code = ErrorCode.UNAUTHORIZED


class ForbiddenError(AppError):
    status_code = 403
    code = ErrorCode.FORBIDDEN


class NotFoundError(AppError):
    status_code = 404
    code = ErrorCode.NOT_FOUND


class JobBusyError(AppError):
    status_code = 409
    code = ErrorCode.JOB_BUSY


class ServiceUnavailableError(AppError):
    status_code = 503
    code = ErrorCode.SERVICE_UNAVAILABLE


def register_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse({"detail": exc.detail, "code": exc.code.value}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def request_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(p) for p in first.get("loc", [])[1:])
        return JSONResponse({"detail": f"Dữ liệu không hợp lệ: {field} {first.get('msg', '')}".strip(),
                             "code": ErrorCode.VALIDATION_ERROR.value}, status_code=422)

    @app.exception_handler(Exception)
    async def unexpected(_: Request, exc: Exception) -> JSONResponse:
        log.exception("Lỗi không mong đợi: %s", exc)
        return JSONResponse({"detail": "Lỗi máy chủ, xem log của cổng quản trị",
                             "code": ErrorCode.INTERNAL_ERROR.value}, status_code=500)
