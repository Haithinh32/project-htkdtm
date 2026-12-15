"""Cổng quản trị: phiên đăng nhập, che bí mật trong log, danh sách job (không cần CSDL)."""
import os

os.environ.setdefault("ADMIN_SECRET_KEY", "khoa-thu-nghiem")

from admin.enums import UserRole  # noqa: E402
from admin.schemas.auth import CurrentUser  # noqa: E402
from admin.security import create_token, read_token  # noqa: E402
from jobs.runner import JOB_SPECS, JobName, JobParam, Step, _format_args, _Redactor  # noqa: E402

import scheduler  # noqa: E402


def test_token_roundtrip_and_tamper():
    user = CurrentUser(username="quantri1", name="Quản trị 1", role=UserRole.ADMIN)
    token = create_token(user)
    assert read_token(token) == user
    payload, _, sig = token.partition(".")
    forged = create_token(CurrentUser(username="moigioi1", name="x", role=UserRole.USER)).partition(".")[0]
    assert read_token(f"{forged}.{sig}") is None          # đổi nội dung -> sai chữ ký
    assert read_token("rac") is None
    assert read_token("") is None


def test_redactor_hides_api_key_password_and_env_secrets(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "mat-khau-kho")
    redact = _Redactor(["DemoPass123"])
    assert redact("API user htkdtm-sync: ESPOCRM_API_KEY=abc123def") == "API user htkdtm-sync: ESPOCRM_API_KEY=***"
    assert "DemoPass123" not in redact("User demo: moigioi1..4 - mật khẩu: DemoPass123")
    assert redact("dsn password=mat-khau-kho host=x") == "dsn password=*** host=x"
    redact.add("khoa-moi-them")
    assert redact("gia tri khoa-moi-them") == "gia tri ***"


def test_scheduled_jobs_match_scheduler_triggers():
    scheduled = {name for name, spec in JOB_SPECS.items() if spec.scheduled}
    assert scheduled == set(scheduler.triggers()) == set(scheduler.rules())


def test_job_params_are_filled_into_args():
    for spec in JOB_SPECS.values():
        params = {JobParam.MAX_PAGES.value: 2, JobParam.PHONE_HASH.value: "a" * 64, JobParam.CONFIRM.value: "XOA-HET"}
        for step in spec.steps:
            args = _format_args(step, params)
            assert all("{" not in a for a in args), (spec.name, args)
    step = Step("x", ("jobs.retention", "request-delete", "{phone_hash}"))
    assert _format_args(step, {"phone_hash": "b" * 64})[-1] == "b" * 64


def test_sensitive_jobs_hidden_from_generic_runner():
    assert JOB_SPECS[JobName.DELETE_REQUEST].hidden
    assert JOB_SPECS[JobName.PURGE_ALL].hidden


# ---------- website tích hợp: vai trò, dashboard nhúng, CRM dưới /crm


def test_espo_role_mapping():
    from admin.enums import UserRole
    from admin.services.auth_service import _role

    assert _role({"user": {"type": "admin"}}) == UserRole.ADMIN
    assert _role({"user": {"type": "regular"}, "acl": {"table": {"Lead": {"read": "team"}}}}) == UserRole.LEADER
    assert _role({"user": {"type": "regular"}, "acl": {"table": {"Lead": {"read": "own"}}}}) == UserRole.USER
    assert _role({"user": {"type": "regular"}, "acl": {"table": {"Lead": False}}}) == UserRole.USER


def test_dashboards_by_role():
    from admin.enums import UserRole
    from admin.services.bi_service import allowed_dashboards

    slugs = {role: {d.slug for d in allowed_dashboards(role)} for role in UserRole}
    assert "lead-hieu-suat" not in slugs[UserRole.USER]          # môi giới không xem dữ liệu lead
    assert "thi-truong" in slugs[UserRole.USER]
    assert "lead-hieu-suat" in slugs[UserRole.LEADER]
    assert len(slugs[UserRole.ADMIN]) == 4


def test_crm_location_rewrite():
    from admin.config import admin_settings
    from admin.services.crm_proxy_service import _rewrite_location

    assert _rewrite_location("/?entryPoint=x") == "/crm/?entryPoint=x"
    assert _rewrite_location(f"{admin_settings.espo_url}/#Lead") == "/crm/#Lead"
    assert _rewrite_location("/crm/abc") == "/crm/abc"
    assert _rewrite_location("https://example.org/x") == "https://example.org/x"


def test_crm_proxy_drops_portal_cookie():
    from starlette.requests import Request

    from admin.config import SESSION_COOKIE
    from admin.services.crm_proxy_service import _request_headers

    scope = {"type": "http", "method": "GET", "path": "/crm/", "query_string": b"",
             "headers": [(b"cookie", f"{SESSION_COOKIE}=secret; auth-token-secret=abc".encode()),
                         (b"host", b"localhost:8090")]}
    headers = dict(_request_headers(Request(scope)))
    assert headers["cookie"] == "auth-token-secret=abc"
    assert "host" not in headers
