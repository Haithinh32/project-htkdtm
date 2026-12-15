"""Chuyển tiếp /crm/* tới EspoCRM để CRM chạy cùng địa chỉ với cổng (nhúng được, đăng nhập một lần).

EspoCRM chỉ cho nhúng từ cùng nguồn (CSP frame-ancestors 'self'), nên cổng phục vụ EspoCRM ở /crm/
thay vì mở cổng 8080 riêng. Dữ liệu đi qua nguyên vẹn (kể cả nén gzip), chỉ bỏ header hop-by-hop,
cookie phiên của cổng và sửa header Location trỏ về /crm.
"""
from __future__ import annotations

import httpx
from fastapi import Request
from fastapi.responses import RedirectResponse, Response, StreamingResponse
from starlette.background import BackgroundTask

from admin.config import SESSION_COOKIE, admin_settings

CRM_PREFIX = "/crm"
TIMEOUT_SECONDS = 120
HOP_BY_HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer",
              "trailers", "transfer-encoding", "upgrade", "host"}
RESPONSE_DROP = HOP_BY_HOP | {"date", "server"}      # uvicorn tự thêm
REQUEST_DROP = HOP_BY_HOP | {"content-length", "accept-encoding"}

_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=TIMEOUT_SECONDS, follow_redirects=False)
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def _request_headers(request: Request) -> list[tuple[str, str]]:
    out = []
    for key, value in request.headers.items():
        lower = key.lower()
        if lower in REQUEST_DROP:
            continue
        if lower == "cookie":
            # Không gửi cookie phiên của cổng sang EspoCRM
            value = "; ".join(p for p in value.split("; ") if not p.startswith(f"{SESSION_COOKIE}="))
            if not value:
                continue
        out.append((key, value))
    # Nhận nguyên dạng nén để trả thẳng cho trình duyệt
    out.append(("Accept-Encoding", "gzip, deflate"))
    out.append(("X-Forwarded-Prefix", CRM_PREFIX))
    return out


def _rewrite_location(value: str) -> str:
    for base in (admin_settings.espo_url, admin_settings.espo_public_url):
        if base and value.startswith(base):
            value = value[len(base):] or "/"
            break
    if value.startswith("/") and not value.startswith(f"{CRM_PREFIX}/"):
        return CRM_PREFIX + value
    return value


async def forward(request: Request, path: str) -> Response:
    if not path and not request.url.path.endswith("/"):
        return RedirectResponse(f"{CRM_PREFIX}/", status_code=307)
    url = httpx.URL(f"{admin_settings.espo_url}/{path}").copy_with(query=request.url.query.encode() or None)
    client = _get_client()
    upstream_req = client.build_request(request.method, url, headers=_request_headers(request),
                                        content=request.stream())
    try:
        upstream = await client.send(upstream_req, stream=True)
    except httpx.HTTPError as exc:
        return Response(f"Không kết nối được EspoCRM ({type(exc).__name__}). Kiểm tra dịch vụ ở trang Tổng quan.",
                        status_code=502, media_type="text/plain; charset=utf-8")

    response = StreamingResponse(upstream.aiter_raw(), status_code=upstream.status_code,
                                 background=BackgroundTask(upstream.aclose))
    headers: list[tuple[bytes, bytes]] = []
    for raw_key, raw_value in upstream.headers.raw:
        lower = raw_key.decode("latin-1").lower()
        if lower in RESPONSE_DROP:
            continue
        if lower == "location":
            raw_value = _rewrite_location(raw_value.decode("latin-1")).encode("latin-1")
        headers.append((lower.encode("latin-1"), raw_value))
    response.raw_headers = headers
    return response
