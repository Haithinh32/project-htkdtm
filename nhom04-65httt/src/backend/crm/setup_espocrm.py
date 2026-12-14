"""Phase 5: cấu hình phân quyền EspoCRM qua REST API (mục 12.2 đề cương). Chạy lại được.

Tạo / cập nhật:
  - Team theo team_map.json
  - Role "Môi giới", "Trưởng nhóm môi giới", "Tích hợp hệ thống"
    (Quản trị viên dùng user loại admin có sẵn của EspoCRM)
  - API user "htkdtm-sync" cho các job (in API key để điền ESPOCRM_API_KEY)
  - --demo-users: moigioi1..4, truongnhom1, quantri1 (admin) để demo 3 vai trò

Cần ESPOCRM_ADMIN_USERNAME / ESPOCRM_ADMIN_PASSWORD (như docker-compose). Phần trường, trạng thái, hook, nút "Liên hệ"
nằm trong thư mục espocrm/ (chép vào EspoCRM rồi Rebuild), xem README.
"""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

from .espo_client import EspoClient
from .settings import Settings, load_settings

API_USER = "htkdtm-sync"
TEAM_MAP_FILE = Path(__file__).with_name("team_map.json")

# Trường do hệ thống ghi: môi giới chỉ được xem
SYSTEM_FIELDS = ["ownerScore", "ownerReason", "ward", "oldDistrict", "propertyType", "rentPrice", "areaM2",
                 "listingCount", "listingUrls", "firstPostedAt", "lastPostedAt", "callPriority",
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


def upsert(espo: EspoClient, entity: str, key_attr: str, key: str, data: dict) -> str:
    found = espo.find_by(entity, key_attr, key, select=["id"])
    if found:
        espo.update(entity, found["id"], data)
        return found["id"]
    return espo.create(entity, {key_attr: key, **data})["id"]


def ensure_user(espo: EspoClient, user_name: str, data: dict, password: str | None = None) -> str:
    found = espo.find_by("User", "userName", user_name, select=["id"])
    if found:
        espo.update("User", found["id"], data)
        return found["id"]
    if password:
        data = {**data, "password": password, "passwordConfirm": password}
    return espo.create("User", {"userName": user_name, **data})["id"]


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

    if demo_users:
        # Mật khẩu demo: lấy từ ESPO_DEMO_PASSWORD hoặc sinh ngẫu nhiên, in ra 1 lần
        password = os.environ.get("ESPO_DEMO_PASSWORD") or secrets.token_urlsafe(9)
        team_ids = list(teams.values())
        for i in range(1, 5):
            team_id = team_ids[(i - 1) % len(team_ids)]
            ensure_user(espo, f"moigioi{i}", {
                "type": "regular", "lastName": f"Môi giới {i}", "emailAddress": f"moigioi{i}@htkdtm.local",
                "rolesIds": [roles["Môi giới"]], "teamsIds": [team_id], "defaultTeamId": team_id,
            }, password)
        ensure_user(espo, "truongnhom1", {
            "type": "regular", "lastName": "Trưởng nhóm 1", "emailAddress": "truongnhom1@htkdtm.local",
            "rolesIds": [roles["Trưởng nhóm môi giới"]], "teamsIds": team_ids, "defaultTeamId": team_ids[0],
        }, password)
        ensure_user(espo, "quantri1", {
            "type": "admin", "lastName": "Quản trị 1", "emailAddress": "quantri1@htkdtm.local",
        }, password)
        print(f"User demo: moigioi1..4 (Môi giới), truongnhom1 (Trưởng nhóm), quantri1 (Quản trị) "
              f"- mật khẩu: {password}")
