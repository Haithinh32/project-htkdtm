"""Client tối giản cho REST API của EspoCRM (https://docs.espocrm.com/development/api/)."""
from __future__ import annotations

from typing import Any, Iterator

import requests

PAGE_SIZE = 200


class EspoError(RuntimeError):
    def __init__(self, status: int, method: str, path: str, body: str):
        super().__init__(f"EspoCRM {method} {path} -> HTTP {status}: {body[:300]}")
        self.status = status


def where_params(where: list[dict] | None) -> list[tuple[str, Any]]:
    """[{'type': 'equals', 'attribute': 'x', 'value': 1}] -> where[0][type]=equals&..."""
    params: list[tuple[str, Any]] = []
    for i, cond in enumerate(where or []):
        for key, value in cond.items():
            if isinstance(value, (list, tuple)):
                params += [(f"where[{i}][{key}][]", v) for v in value]
            else:
                params.append((f"where[{i}][{key}]", value))
    return params


class EspoClient:
    """Dùng API key (user loại API) cho các job; dùng tài khoản admin cho script cấu hình."""

    def __init__(self, base_url: str, api_key: str | None = None,
                 username: str | None = None, password: str | None = None, timeout: int = 30):
        self.base = base_url.rstrip("/") + "/api/v1/"
        self.session = requests.Session()
        if api_key:
            self.session.headers["X-Api-Key"] = api_key
        elif username and password:
            self.session.auth = (username, password)
        else:
            raise ValueError("Cần ESPOCRM_API_KEY (job) hoặc ESPOCRM_ADMIN_USERNAME/ESPOCRM_ADMIN_PASSWORD (cấu hình)")
        self.timeout = timeout

    def request(self, method: str, path: str, params: Any = None, json: Any = None,
                headers: dict | None = None) -> Any:
        resp = self.session.request(method, self.base + path.lstrip("/"), params=params, json=json,
                                    headers=headers, timeout=self.timeout)
        if resp.status_code >= 400:
            reason = resp.headers.get("X-Status-Reason", "")
            raise EspoError(resp.status_code, method, path, f"{reason} {resp.text}")
        return resp.json() if resp.content else None

    def get(self, path: str, params: Any = None) -> Any:
        return self.request("GET", path, params=params)

    def list(self, entity: str, where: list[dict] | None = None, select: list[str] | None = None,
             order_by: str | None = None, order: str = "asc", offset: int = 0,
             max_size: int = PAGE_SIZE) -> dict:
        params = where_params(where) + [("offset", offset), ("maxSize", max_size)]
        if select:
            params.append(("select", ",".join(select)))
        if order_by:
            params += [("orderBy", order_by), ("order", order)]
        return self.get(entity, params=params)

    def iter_all(self, entity: str, where: list[dict] | None = None, select: list[str] | None = None,
                 order_by: str | None = None, order: str = "asc") -> Iterator[dict]:
        offset = 0
        while True:
            page = self.list(entity, where, select, order_by, order, offset)
            items = page.get("list", [])
            yield from items
            offset += len(items)
            if not items or offset >= page.get("total", 0):
                return

    def find_by(self, entity: str, attribute: str, value: Any, select: list[str] | None = None) -> dict | None:
        items = self.list(entity, [{"type": "equals", "attribute": attribute, "value": value}],
                          select, max_size=1).get("list", [])
        return items[0] if items else None

    def create(self, entity: str, data: dict, skip_duplicate_check: bool = False) -> dict:
        """skip_duplicate_check: bỏ bước EspoCRM tự dò trùng (theo tên/email/SĐT, trả 409).
        Job đẩy lead đã chống trùng theo ownerKey/phoneHash, còn nhiều chủ nhà khác nhau
        có thể trùng tên ("Chính chủ", "Chủ nhà Phường X")."""
        headers = {"X-Skip-Duplicate-Check": "true"} if skip_duplicate_check else None
        return self.request("POST", entity, json=data, headers=headers)

    def update(self, entity: str, record_id: str, data: dict) -> dict:
        return self.request("PUT", f"{entity}/{record_id}", json=data)

    def remove(self, entity: str, record_id: str) -> None:
        self.request("DELETE", f"{entity}/{record_id}")


def job_client(settings) -> EspoClient:
    return EspoClient(settings.espo_url, api_key=settings.espo_api_key)
