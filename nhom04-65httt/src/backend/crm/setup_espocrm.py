"""Phase 5: cấu hình phân quyền EspoCRM qua REST API (mục 12.2 đề cương). Chạy lại được.

Tạo / cập nhật:
  - Team theo team_map.json
  - Role "Môi giới", "Trưởng nhóm môi giới", "Tích hợp hệ thống"
    (Quản trị viên dùng user loại admin có sẵn của EspoCRM)
  - API user "htkdtm-sync" cho các job (in API key để điền ESPOCRM_API_KEY)
  - Dashboard Template "Môi giới" / "Trưởng nhóm": trang chủ nhúng dashboard Superset (SUPERSET_URL)
  - --demo-users: moigioi1..4, truongnhom1, quantri1 (admin) để demo 3 vai trò; gán Dashboard Template
    cho họ và tạo user Superset cùng tên, cùng mật khẩu (role MoiGioi / TruongNhom) để dashlet không bắt
    đăng nhập lần nữa

Cần ESPOCRM_ADMIN_USERNAME / ESPOCRM_ADMIN_PASSWORD (như docker-compose). Phần trường, trạng thái, hook, nút "Liên hệ"
nằm trong thư mục espocrm/ (chép vào EspoCRM rồi Rebuild), xem README.
"""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

import requests

from .espo_client import EspoClient
from .settings import Settings, load_settings

API_USER = "htkdtm-sync"
TEAM_MAP_FILE = Path(__file__).with_name("team_map.json")

# Trường do hệ thống ghi: môi giới chỉ được xem
SYSTEM_FIELDS = ["ownerScore", "ownerReason", "ward", "oldDistrict", "propertyType", "rentPrice", "areaM2",
                 "listingCount", "listingUrls", "expiredListingUrls", "firstPostedAt", "lastPostedAt", "callPriority",
                 "recommendationNote"]
HIDDEN_FIELDS = ["phoneHash", "ownerKey"]
# Module CRM không dùng tới
DENY_SCOPES = ["Account", "Contact", "Opportunity", "Case", "Document", "Campaign", "TargetList",
               "KnowledgeBaseArticle", "Email", "EmailTemplate", "Import"]


def field_data(hide_phone: bool) -> dict:
    fields = {f: {"read": "yes", "edit": "no"} for f in SYSTEM_FIELDS}
    fields.update({f: {"read": "no", "edit": "no"} for f in HIDDEN_FIELDS})
    if hide_phone:                     # SĐT chỉ hiện qua nút "Liên hệ" (có ghi log)
        fields["phoneNumber"] = {"read": "no", "edit": "no"}
    return {"Lead": fields}


def activity(level: str) -> dict:
    return {"create": "yes", "read": level, "edit": level, "delete": "own", "stream": level}


ROLES: dict[str, dict] = {
    "Môi giới": {
        "data": {
            "Lead": {"create": "no", "read": "own", "edit": "own", "delete": "no", "stream": "own"},
            "Call": activity("own"), "Meeting": activity("own"), "Task": activity("own"),
            "LeadStatusLog": {"read": "all"}, "PhoneRevealLog": False,
            "User": {"read": "team"}, "Team": {"read": "all"},
            **{s: False for s in DENY_SCOPES},
        },
        "fieldData": field_data(hide_phone=True),
        "assignmentPermission": "no", "userPermission": "team",
        "exportPermission": "no", "massUpdatePermission": "no",
    },
    "Trưởng nhóm môi giới": {
        "data": {
            "Lead": {"create": "yes", "read": "team", "edit": "team", "delete": "no", "stream": "team"},
            "Call": activity("team"), "Meeting": activity("team"), "Task": activity("team"),
            "LeadStatusLog": {"read": "all"}, "PhoneRevealLog": {"read": "team"},
            "User": {"read": "all"}, "Team": {"read": "all"},
            **{s: False for s in DENY_SCOPES},
        },
        "fieldData": field_data(hide_phone=True),
        "assignmentPermission": "team", "userPermission": "all",
        "exportPermission": "no", "massUpdatePermission": "yes",
    },
    "Tích hợp hệ thống": {
        "data": {
            "Lead": {"create": "yes", "read": "all", "edit": "all", "delete": "all", "stream": "no"},
            "LeadStatusLog": {"read": "all"}, "PhoneRevealLog": {"read": "all"},
            "User": {"read": "all"}, "Team": {"read": "all"},
            **{s: False for s in DENY_SCOPES},
        },
        "fieldData": {},
        "assignmentPermission": "all", "userPermission": "all",
        "exportPermission": "no", "massUpdatePermission": "no",
    },
}


# Dashboard Superset nhúng trên trang chủ EspoCRM theo vai trò (slug khớp superset/bootstrap.py)
MARKET_DASHBOARDS = [("thi-truong", "Thị trường"), ("nguon-cung", "Nguồn cung"), ("gia-thue", "Giá thuê")]
DASHBOARD_TEMPLATES = {
    "Môi giới": MARKET_DASHBOARDS,
    "Trưởng nhóm": MARKET_DASHBOARDS + [("lead-hieu-suat", "Lead và hiệu suất")],
}
# Role Superset tương ứng (bootstrap.py cấp quyền dataset; ở đây chỉ tạo role rỗng nếu chưa có)
SUPERSET_ROLE = {"Môi giới": "MoiGioi", "Trưởng nhóm": "TruongNhom"}


def dashboard_template(superset_url: str, dashboards: list[tuple[str, str]]) -> dict:
    """Mỗi dashboard Superset là 1 tab, cộng tab "Hoạt động" (Stream, Activities mặc định của EspoCRM)."""
    layout, options = [], {}
    for slug, title in dashboards:
        dashlet_id = "ss-" + slug
        layout.append({"name": title, "layout": [
            {"id": dashlet_id, "name": "SupersetDashboard", "x": 0, "y": 0, "width": 4, "height": 6}]})
        options[dashlet_id] = {"title": title,
                               "url": f"{superset_url}/superset/dashboard/{slug}/?standalone=2"}
    layout.append({"name": "Hoạt động", "layout": [
        {"id": "default-stream", "name": "Stream", "x": 0, "y": 0, "width": 2, "height": 4},
        {"id": "default-activities", "name": "Activities", "x": 2, "y": 0, "width": 2, "height": 4}]})
    return {"layout": layout, "dashletsOptions": options}


def ensure_superset_users(settings: Settings, users: list[tuple[str, str, str]], password: str,
                          reset_existing: bool = True) -> None:
    """users: (username, họ tên, vai trò). Cần FAB_ADD_SECURITY_API = True (src/superset/superset_config.py).

    User đã có: reset_existing=True thì đặt lại role và mật khẩu theo mật khẩu demo; False thì giữ nguyên
    (khớp với EspoCRM, nơi user đã có cũng giữ mật khẩu cũ). Superset không chạy thì bỏ qua, không làm hỏng setup.
    """
    url = settings.superset_url
    try:
        s = requests.Session()
        r = s.post(f"{url}/api/v1/security/login", timeout=30, json={
            "username": settings.superset_admin_user, "password": settings.superset_admin_password,
            "provider": "db", "refresh": True})
        r.raise_for_status()
        s.headers["Authorization"] = "Bearer " + r.json()["access_token"]
        s.headers.update({"X-CSRFToken": s.get(f"{url}/api/v1/security/csrf_token/", timeout=30).json()["result"],
                          "Referer": url})

        def call(method: str, path: str, **kw):
            resp = s.request(method, f"{url}/api/v1/security/{path}", timeout=30, **kw)
            if resp.status_code >= 400:
                raise RuntimeError(f"{method} {path} -> {resp.status_code}: {resp.text[:200]}")
            return resp.json() if resp.content else {}

        q = {"q": "(page_size:100)"}
        roles = {r["name"]: r["id"] for r in call("GET", "roles/", params=q)["result"]}
        existing = {u["username"]: u["id"] for u in call("GET", "users/", params=q)["result"]}
    except (requests.RequestException, RuntimeError, KeyError, ValueError) as exc:
        print(f"  ! Bỏ qua tạo user Superset ({url}): {exc}")
        return

    for user_name, full_name, role_label in users:
        role = SUPERSET_ROLE[role_label]
        try:
            if role not in roles:
                roles[role] = call("POST", "roles/", json={"name": role})["id"]
            # Luôn gửi password: PUT thiếu password thì Flask-AppBuilder 4.5 băm lại chuỗi băm cũ
            # (pre_update), user không đăng nhập được nữa
            data = {"roles": [roles[role]], "active": True, "password": password}
            if user_name in existing:
                # PUT bắt buộc kèm password (ghi chú trên), nên không đặt lại mật khẩu thì không PUT
                if reset_existing:
                    call("PUT", f"users/{existing[user_name]}", json=data)
            else:
                call("POST", "users/", json={**data, "username": user_name, "first_name": full_name,
                                             "last_name": "HTKDTM", "email": f"{user_name}@htkdtm.local",
                                             "password": password})
        except (requests.RequestException, RuntimeError) as exc:
            print(f"  ! Không tạo được user Superset {user_name}: {exc}")
            return
    print(f"User Superset: {', '.join(u for u, _, _ in users)} (cùng mật khẩu demo). "
          "Chạy superset/bootstrap.py để cấp quyền dataset cho role.")


def upsert(espo: EspoClient, entity: str, key_attr: str, key: str, data: dict) -> str:
    found = espo.find_by(entity, key_attr, key, select=["id"])
    if found:
        espo.update(entity, found["id"], data)
        return found["id"]
    return espo.create(entity, {key_attr: key, **data})["id"]


def ensure_user(espo: EspoClient, user_name: str, data: dict, password: str | None = None,
                reset_password: bool = False) -> str:
    """Tạo user (đặt mật khẩu nếu có) hoặc cập nhật user đã có.

    User đã có chỉ đổi mật khẩu khi reset_password=True (người chạy chủ động nhập mật khẩu demo),
    để chạy lại Khởi tạo mà không nhập gì thì không làm mất mật khẩu đang dùng.
    """
    with_password = {**data, "password": password, "passwordConfirm": password} if password else data
    found = espo.find_by("User", "userName", user_name, select=["id"])
    if found:
        espo.update("User", found["id"], with_password if reset_password else data)
        return found["id"]
    return espo.create("User", {"userName": user_name, **with_password})["id"]


def run(settings: Settings | None = None, demo_users: bool = False) -> None:
    settings = settings or load_settings()
    espo = EspoClient(settings.espo_url, username=settings.espo_admin_user, password=settings.espo_admin_password)

    team_names = sorted(set(json.loads(TEAM_MAP_FILE.read_text(encoding="utf-8")).values()))
    teams = {name: upsert(espo, "Team", "name", name, {}) for name in team_names}
    roles = {name: upsert(espo, "Role", "name", name, spec) for name, spec in ROLES.items()}
    print("Team:", ", ".join(teams))
    print("Role:", ", ".join(roles))

    api_id = ensure_user(espo, API_USER, {"type": "api", "authMethod": "ApiKey", "lastName": "Đồng bộ HTKDTM",
                                          "rolesIds": [roles["Tích hợp hệ thống"]]})
    print(f"API user {API_USER}: ESPOCRM_API_KEY={espo.get(f'User/{api_id}').get('apiKey')}")

    templates = {name: upsert(espo, "DashboardTemplate", "name", f"HTKDTM - {name}",
                              dashboard_template(settings.superset_public_url or settings.superset_url, dashboards))
                 for name, dashboards in DASHBOARD_TEMPLATES.items()}
    print("Dashboard Template:", ", ".join(f"HTKDTM - {n}" for n in templates),
          f"(dashboard Superset tại {settings.superset_public_url or settings.superset_url})")

    if demo_users:
        # Mật khẩu demo: ESPO_DEMO_PASSWORD (trong .env hoặc ô "Mật khẩu tài khoản demo" khi chạy Khởi tạo)
        # thì đặt cho mọi tài khoản demo, kể cả tài khoản đã có. Để trống thì sinh ngẫu nhiên, chỉ dùng cho
        # tài khoản mới tạo; tài khoản đã có giữ nguyên mật khẩu (cả EspoCRM lẫn Superset, để hai bên khớp).
        explicit = os.environ.get("ESPO_DEMO_PASSWORD") or ""
        password = explicit or secrets.token_urlsafe(9)
        reset = bool(explicit)
        team_ids = list(teams.values())
        demo: list[tuple[str, str, str]] = []          # (username, họ tên, vai trò dashboard)
        user_ids: dict[str, list[str]] = {"Môi giới": [], "Trưởng nhóm": []}
        for i in range(1, 5):
            team_id = team_ids[(i - 1) % len(team_ids)]
            user_ids["Môi giới"].append(ensure_user(espo, f"moigioi{i}", {
                "type": "regular", "lastName": f"Môi giới {i}", "emailAddress": f"moigioi{i}@htkdtm.local",
                "rolesIds": [roles["Môi giới"]], "teamsIds": [team_id], "defaultTeamId": team_id,
            }, password, reset))
            demo.append((f"moigioi{i}", f"Môi giới {i}", "Môi giới"))
        user_ids["Trưởng nhóm"].append(ensure_user(espo, "truongnhom1", {
            "type": "regular", "lastName": "Trưởng nhóm 1", "emailAddress": "truongnhom1@htkdtm.local",
            "rolesIds": [roles["Trưởng nhóm môi giới"]], "teamsIds": team_ids, "defaultTeamId": team_ids[0],
        }, password, reset))
        demo.append(("truongnhom1", "Trưởng nhóm 1", "Trưởng nhóm"))
        # Ghi đè trang chủ của user demo bằng template (dashlet Superset theo vai trò)
        for name, ids in user_ids.items():
            espo.request("POST", "DashboardTemplate/action/deployToUsers",
                         json={"id": templates[name], "userIdList": ids, "append": False})
        ensure_superset_users(settings, demo, password, reset_existing=reset)
        ensure_user(espo, "quantri1", {
            "type": "admin", "lastName": "Quản trị 1", "emailAddress": "quantri1@htkdtm.local",
        }, password, reset)
        print(f"User demo: moigioi1..4 (Môi giới), truongnhom1 (Trưởng nhóm), quantri1 (Quản trị) "
              f"- mật khẩu: {password}")
        if not reset:
            print("  (Không nhập mật khẩu demo: tài khoản đã có giữ mật khẩu cũ. Muốn đặt lại mật khẩu đã biết, "
                  "chạy lại Khởi tạo và nhập ô 'Mật khẩu tài khoản demo', hoặc đặt ESPO_DEMO_PASSWORD trong .env)")
