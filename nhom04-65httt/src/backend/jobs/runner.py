"""Danh sách job và bộ chạy job dùng chung cho scheduler.py và cổng quản trị (admin/).

Mỗi job là chuỗi bước `python -m <module> ...` chạy thành tiến trình con trong src/backend
(Scrapy không chạy lại được trong cùng tiến trình). Mỗi lần chạy ghi vào ops.job_run
(08_admin.sql) gồm phần cuối output đã che khóa / mật khẩu.

Chỉ một job chạy tại một thời điểm trên cả hệ thống: giữ khóa pg_advisory_lock trong suốt lần
chạy, nên giao diện quản trị và scheduler (kể cả service scheduler riêng) không chạy chồng nhau.
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from config import ROOT_DIR, settings

log = logging.getLogger("jobs.runner")

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_MANIFEST = ROOT_DIR / "src" / "database" / "data" / "manifest.json"
ADMIN_SQL = ROOT_DIR / "src" / "database" / "08_admin.sql"
# View lead (ops.v_lead_candidates) và bảng ops.*: file chạy lại được, áp lại khi khởi động để kho
# đã tạo từ trước cũng nhận thay đổi (initdb chỉ chạy file SQL một lần khi tạo volume)
OPS_SQL = ROOT_DIR / "src" / "database" / "05_ops.sql"
# View BI cho Superset (chỉ CREATE OR REPLACE): áp lại để dashboard có view mới trên kho cũ
FACTS_SQL = ROOT_DIR / "src" / "database" / "04_dw_facts.sql"
BI_SQL = ROOT_DIR / "src" / "database" / "07_bi_views.sql"
STEP_TIMEOUT = int(os.getenv("SCHEDULE_STEP_TIMEOUT", str(6 * 3600)))   # giây
LOCK_KEY = 4_065_004             # khóa advisory chung cho mọi job
OUTPUT_LINES = 400               # số dòng output cuối giữ trong ops.job_run
FLUSH_SECONDS = 2.0
API_KEY_SETTING = "espocrm_api_key"
API_KEY_RE = re.compile(r"ESPOCRM_API_KEY=(\S+)")
PASSWORD_RE = re.compile(r"(mật khẩu:\s*)\S+", re.IGNORECASE)
SECRET_ENV = ("POSTGRES_PASSWORD", "PHONE_ENC_KEY", "PHONE_HASH_SALT", "ESPOCRM_ADMIN_PASSWORD",
              "ESPOCRM_API_KEY", "ESPO_API_KEY", "SUPERSET_ADMIN_PASSWORD", "SUPERSET_SECRET_KEY",
              "SMTP_PASSWORD", "GEMINI_API_KEY", "ESPO_DEMO_PASSWORD", "ESPOCRM_DB_PASSWORD")
PURGE_CONFIRM = "XOA-HET"
NEEDS_API_KEY = {"crm", "recommend", "jobs.retention"}   # bước gọi EspoCRM bằng API key


class JobName(str, Enum):
    SETUP = "setup"
    PIPELINE = "pipeline"
    CRAWL = "crawl"
    IMPORT_SNAPSHOT = "import_snapshot"
    ETL = "etl"
    PUSH_LEADS = "push_leads"
    SYNC = "sync"
    RECOMMEND = "recommend"
    ALERT = "alert"
    RETENTION = "retention"
    SUPERSET = "superset"
    EXPORT_DW = "export_dw"
    DELETE_REQUEST = "delete_request"
    PURGE_ALL = "purge_all"


class JobStatus(str, Enum):
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobGroup(str, Enum):
    SETUP = "setup"          # khởi tạo
    DATA = "data"            # thu thập, ETL
    CRM = "crm"              # lead, đồng bộ, khuyến nghị, cảnh báo
    PROTECTION = "protection"  # bảo vệ dữ liệu


class JobParam(str, Enum):
    MAX_PAGES = "max_pages"
    DEMO_PASSWORD = "demo_password"
    PHONE_HASH = "phone_hash"
    CONFIRM = "confirm"


class JobBusyError(RuntimeError):
    """Đang có job khác chạy."""


@dataclass(frozen=True)
class Step:
    title: str
    args: tuple[str, ...]                 # đối số cho `python -m`, có thể chứa {max_pages}...
    requires: Path | None = None          # bỏ qua bước nếu file này không có


@dataclass(frozen=True)
class JobSpec:
    name: JobName
    title: str
    description: str
    group: JobGroup
    steps: tuple[Step, ...]
    params: tuple[JobParam, ...] = ()
    scheduled: bool = False               # có trong lịch chạy tự động
    hidden: bool = False                  # chỉ gọi từ trang riêng (vd yêu cầu xóa)


CRAWL_STEP = Step("Thu thập Chợ Tốt + Phongtro123 (nguồn chưa có dữ liệu thô thì lấy toàn bộ; mất mạng / "
                  "nguồn lỗi thì nạp bản lưu dữ liệu thô, không có thì mới dùng kho ẩn danh)",
                  ("crawler.run_all", "--full-if-new", "--max-pages", "{max_pages}"))
# Khởi tạo: lần đầu lấy TOÀN BỘ tin còn hiệu lực của cả hai nguồn (Chợ Tốt ~240 trang ~7 phút; Phongtro123
# dừng ở trang toàn tin cũ hơn 60 ngày, ~10 trang); chạy lại Khởi tạo thì chỉ lấy tăng dần
SETUP_CRAWL_STEP = Step("Thu thập dữ liệu thô: lần đầu lấy TOÀN BỘ tin còn hiệu lực Chợ Tốt + Phongtro123 (~10 phút); "
                        "mất mạng / nguồn lỗi thì nạp bản lưu dữ liệu thô, không có thì mới dùng kho ẩn danh",
                        ("crawler.run_all", "--full-if-new", "--max-pages", "2"))
DW_SNAPSHOT_FILE = ROOT_DIR / "src" / "database" / "fallback" / "dw_snapshot.sql.gz"
GEOCACHE_STEP = Step("Nạp cache tọa độ tên đường (không có dữ liệu cá nhân, đỡ gọi lại OpenStreetMap)",
                     ("etl.dw_snapshot", "import", "--only", "ops.geocode_cache"), DW_SNAPSHOT_FILE)
FALLBACK_CLEANUP_STEP = Step("Dọn dữ liệu dự phòng đã được dữ liệu thật thay thế",
                             ("etl.dw_snapshot", "cleanup"))
ETL_STEP = Step("ETL: làm sạch, chuẩn hóa, gộp chủ nhà, AI chấm Owner Score, nạp kho", ("etl.load",))
# Hai bước gọi dịch vụ ngoài có giới hạn mỗi lượt để job không kéo dài; phần còn lại lượt sau làm tiếp
GEO_STEP = Step("Tra tọa độ theo tên đường cho bản đồ nhiệt (OpenStreetMap, tối đa 300 đường/lượt)",
                ("etl.geocode", "--limit", "300"))
GEMINI_STEP = Step("Gemini phân loại người đăng chưa có kết quả AI (tối đa 600/lượt; "
                   "trống GEMINI_API_KEY thì bỏ qua)",
                   ("etl.owner_gemini", "--limit", "600"))
EXTRACT_LLM_STEP = Step("Gemini bóc tách trường còn thiếu sau regex + underthesea (tầng 3, tối đa 400 tin/lượt; "
                        "API AI chưa có GEMINI_API_KEY thì bỏ qua)",
                        ("etl.extract_gemini", "--limit", "400"))
PUSH_STEP = Step("Tạo / cập nhật lead trong EspoCRM", ("crm", "push-leads"))
ALERT_STEP = Step("Email cảnh báo (nguồn bị chặn, thiếu trường)", ("jobs.alert",))
SYNC_STEP = Step("Đồng bộ trạng thái lead EspoCRM → kho", ("crm", "sync"))

JOB_SPECS: dict[JobName, JobSpec] = {spec.name: spec for spec in (
    JobSpec(JobName.SETUP, "Khởi tạo hệ thống",
            "Chạy một lần sau khi cài: rebuild EspoCRM, tạo team/role/tài khoản demo, tạo 4 dashboard "
            "Superset, thu thập TOÀN BỘ dữ liệu thô lần đầu (~10 phút; mất mạng / nguồn lỗi thì dùng bản lưu, "
            "cuối cùng mới là kho ẩn danh), chạy ETL + AI, tạo lead và đồng bộ lead về kho. "
            "Chạy lại được (lần sau chỉ thu thập tăng dần).",
            JobGroup.SETUP, (
                Step("Rebuild EspoCRM (nạp trường, quyền, nút Liên hệ)", ("jobs.espo_rebuild",)),
                Step("Cấu hình EspoCRM: team, role, API user, tài khoản demo", ("crm", "setup", "--demo-users")),
                Step("Tạo kết nối kho, dataset, 4 dashboard Superset", ("superset.bootstrap",)),
                Step("Nạp bản lưu dữ liệu thô src/database/data (máy có bản lưu)", ("crawler.snapshot", "import"),
                     DATA_MANIFEST),
                SETUP_CRAWL_STEP, GEOCACHE_STEP,
                ETL_STEP, FALLBACK_CLEANUP_STEP, GEO_STEP, GEMINI_STEP, EXTRACT_LLM_STEP, PUSH_STEP, SYNC_STEP,
            ), (JobParam.DEMO_PASSWORD,)),
    JobSpec(JobName.PIPELINE, "Thu thập → ETL → lead → cảnh báo",
            "Job chính của lịch tự động: thu thập tin mới, ETL + AI, tạo lead, gửi cảnh báo.",
            JobGroup.DATA, (CRAWL_STEP, ETL_STEP, FALLBACK_CLEANUP_STEP, GEO_STEP, GEMINI_STEP, EXTRACT_LLM_STEP,
                            PUSH_STEP, ALERT_STEP), (JobParam.MAX_PAGES,), scheduled=True),
    JobSpec(JobName.CRAWL, "Thu thập tin mới", "Chỉ thu thập (tôn trọng robots.txt, giãn cách, dừng khi bị chặn).",
            JobGroup.DATA, (CRAWL_STEP,), (JobParam.MAX_PAGES,)),
    JobSpec(JobName.IMPORT_SNAPSHOT, "Nạp bản lưu dữ liệu thô",
            "Nạp src/database/data (dữ liệu thật, chỉ có trên máy được chia sẻ riêng) vào raw.*.",
            JobGroup.DATA, (Step("Nạp bản lưu", ("crawler.snapshot", "import"), DATA_MANIFEST),)),
    JobSpec(JobName.ETL, "Chạy ETL", "Xử lý dữ liệu thô mới vào kho dw, gọi API AI bóc tách và chấm điểm, "
            "Gemini phân loại người đăng chưa có kết quả AI và bóc tách trường còn thiếu.",
            JobGroup.DATA, (ETL_STEP, GEO_STEP, GEMINI_STEP, EXTRACT_LLM_STEP)),
    JobSpec(JobName.EXPORT_DW, "Xuất bản kho ẩn danh",
            "Ghi src/database/fallback/dw_snapshot.sql.gz (không SĐT, không tên): kho dự phòng khi máy khác "
            "không thu thập được.",
            JobGroup.DATA, (Step("Xuất kho ẩn danh", ("etl.dw_snapshot",)),)),
    JobSpec(JobName.PUSH_LEADS, "Tạo lead", "Tạo / cập nhật lead chủ nhà trong EspoCRM từ kho.",
            JobGroup.CRM, (PUSH_STEP,)),
    JobSpec(JobName.SYNC, "Đồng bộ trạng thái lead", "Đưa trạng thái lead, nhóm xác minh, lượt xem SĐT về kho.",
            JobGroup.CRM, (SYNC_STEP,), scheduled=True),
    JobSpec(JobName.RECOMMEND, "Khuyến nghị tuần", "Khuyến nghị lead cần gọi + email cho môi giới, trưởng nhóm.",
            JobGroup.CRM, (Step("Khuyến nghị + email", ("recommend",)),), scheduled=True),
    JobSpec(JobName.ALERT, "Kiểm tra cảnh báo", "Email cho quản trị khi nguồn bị chặn hoặc thiếu trường bất thường.",
            JobGroup.CRM, (ALERT_STEP,), scheduled=True),
    JobSpec(JobName.SUPERSET, "Cập nhật dashboard Superset", "Tạo lại / cập nhật dataset, chart, 4 dashboard, role.",
            JobGroup.SETUP, (Step("Superset bootstrap", ("superset.bootstrap",)),)),
    JobSpec(JobName.RETENTION, "Xóa dữ liệu quá hạn",
            "Xóa lead không chuyển đổi quá hạn, SĐT quá hạn, xử lý yêu cầu xóa còn tồn.",
            JobGroup.PROTECTION, (Step("Xóa theo hạn", ("jobs.retention", "run")),), scheduled=True),
    JobSpec(JobName.DELETE_REQUEST, "Xóa theo yêu cầu chủ nhà",
            "Đánh dấu và xóa ngay SĐT, tên, lead của một chủ nhà.",
            JobGroup.PROTECTION, (Step("Xóa theo yêu cầu", ("jobs.retention", "request-delete", "{phone_hash}")),),
            (JobParam.PHONE_HASH,), hidden=True),
    JobSpec(JobName.PURGE_ALL, "Xóa toàn bộ dữ liệu thật",
            "Kết thúc đồ án: xóa lead CRM, SĐT mã hóa, dữ liệu thô, tên người đăng.",
            JobGroup.PROTECTION, (Step("Xóa toàn bộ", ("jobs.retention", "purge-all", "--xac-nhan", "{confirm}")),),
            (JobParam.CONFIRM,), hidden=True),
)}


@dataclass
class RunContext:
    """Thông tin một lần chạy đang diễn ra (để hủy từ giao diện)."""
    run_id: int
    cancelled: threading.Event = field(default_factory=threading.Event)
    proc: subprocess.Popen | None = None


_active: dict[int, RunContext] = {}
_active_lock = threading.Lock()


# ------------------------------------------------------------------ CSDL
def connect(autocommit: bool = True) -> psycopg.Connection:
    return psycopg.connect(settings.dsn, row_factory=dict_row, autocommit=autocommit)


def ensure_schema() -> None:
    """Tạo ops.job_run / ops.app_setting nếu kho cũ chưa có, áp lại view lead (file chạy lại được)."""
    with connect() as conn:
        conn.execute(ADMIN_SQL.read_text(encoding="utf-8"))
        conn.execute(OPS_SQL.read_text(encoding="utf-8"))
    # View BI phụ thuộc cột kho; lỗi (vd kho quá cũ) không được chặn cổng quản trị khởi động
    try:
        with connect() as conn:
            # 04 chạy lại được (IF NOT EXISTS): kho cũ nhận cột mới trước khi tạo lại view
            conn.execute(FACTS_SQL.read_text(encoding="utf-8"))
            conn.execute(BI_SQL.read_text(encoding="utf-8"))
    except psycopg.Error as e:
        log.warning("Không áp lại được 04_dw_facts.sql / 07_bi_views.sql: %s", e)


def get_setting(conn: psycopg.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM ops.app_setting WHERE key = %s", (key,)).fetchone()
    return row["value"] if row else None


def set_setting(conn: psycopg.Connection, key: str, value: str, user: str) -> None:
    conn.execute(
        """INSERT INTO ops.app_setting (key, value, updated_by) VALUES (%s, %s, %s)
           ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now(),
                                           updated_by = EXCLUDED.updated_by""",
        (key, value, user))


def get_secret(conn: psycopg.Connection, key: str) -> str | None:
    if not settings.phone_enc_key:
        return None
    row = conn.execute(
        "SELECT pgp_sym_decrypt(value_enc, %s) AS v FROM ops.app_setting WHERE key = %s AND value_enc IS NOT NULL",
        (settings.phone_enc_key, key)).fetchone()
    return row["v"] if row else None


def set_secret(conn: psycopg.Connection, key: str, value: str, user: str) -> bool:
    if not settings.phone_enc_key:
        return False
    conn.execute(
        """INSERT INTO ops.app_setting (key, value_enc, updated_by) VALUES (%s, pgp_sym_encrypt(%s, %s), %s)
           ON CONFLICT (key) DO UPDATE SET value_enc = EXCLUDED.value_enc, updated_at = now(),
                                           updated_by = EXCLUDED.updated_by""",
        (key, value, settings.phone_enc_key, user))
    return True


# ------------------------------------------------------------------ khóa + tạo lần chạy
def acquire(spec: JobSpec, triggered_by: str, public_params: dict) -> tuple[psycopg.Connection, int]:
    """Giữ khóa chung rồi tạo dòng ops.job_run. Đang có job khác chạy thì JobBusyError."""
    conn = connect()
    try:
        if not conn.execute("SELECT pg_try_advisory_lock(%s) AS ok", (LOCK_KEY,)).fetchone()["ok"]:
            raise JobBusyError("Đang có job khác chạy, đợi job đó xong rồi chạy lại")
        # Giữ được khóa mà vẫn còn dòng 'running' -> tiến trình trước bị dừng giữa chừng
        conn.execute(
            "UPDATE ops.job_run SET status = %s, finished_at = now(), "
            "output = output || E'\\n[Bị ngắt: tiến trình dừng trước khi kết thúc]' WHERE status = %s",
            (JobStatus.FAILED.value, JobStatus.RUNNING.value))
        run_id = conn.execute(
            "INSERT INTO ops.job_run (job, triggered_by, params) VALUES (%s, %s, %s) RETURNING id",
            (spec.name.value, triggered_by, Jsonb(public_params))).fetchone()["id"]
        return conn, run_id
    except Exception:
        conn.close()
        raise


# ------------------------------------------------------------------ chạy
class _Redactor:
    def __init__(self, extra: list[str]):
        values = [os.environ.get(name, "") for name in SECRET_ENV] + extra
        self.values = sorted({v for v in values if v and len(v) >= 4}, key=len, reverse=True)

    def add(self, value: str) -> None:
        if value and len(value) >= 4 and value not in self.values:
            self.values = sorted([*self.values, value], key=len, reverse=True)

    def __call__(self, line: str) -> str:
        line = API_KEY_RE.sub("ESPOCRM_API_KEY=***", line)
        line = PASSWORD_RE.sub(r"\1***", line)
        for value in self.values:
            line = line.replace(value, "***")
        return line


def _format_args(step: Step, params: dict) -> list[str]:
    return [arg.format(**params) for arg in step.args]


def _step_env(conn: psycopg.Connection, params: dict) -> dict[str, str]:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
    if not (env.get("ESPOCRM_API_KEY") or env.get("ESPO_API_KEY")):
        key = get_secret(conn, API_KEY_SETTING)    # API key lưu khi chạy "Khởi tạo hệ thống"
        if key:
            env["ESPOCRM_API_KEY"] = key
    if params.get(JobParam.DEMO_PASSWORD.value):
        env["ESPO_DEMO_PASSWORD"] = params[JobParam.DEMO_PASSWORD.value]
    return env


def execute(conn: psycopg.Connection, run_id: int, spec: JobSpec, params: dict,
            triggered_by: str) -> tuple[JobStatus, str, str]:
    """Chạy lần lượt các bước, cập nhật ops.job_run. Trả (trạng thái, bước lỗi, phần cuối output).

    Luôn nhả khóa và đóng kết nối khi xong.
    """
    ctx = RunContext(run_id)
    with _active_lock:
        _active[run_id] = ctx
    redact = _Redactor([params.get(JobParam.DEMO_PASSWORD.value, "")])
    lines: deque[str] = deque(maxlen=OUTPUT_LINES)
    status, failed_step, exit_code = JobStatus.SUCCESS, "", 0
    last_flush = 0.0

    def flush(step_title: str | None = None, force: bool = False) -> None:
        nonlocal last_flush
        if force or time.monotonic() - last_flush >= FLUSH_SECONDS:
            conn.execute("UPDATE ops.job_run SET output = %s, current_step = COALESCE(%s, current_step) "
                         "WHERE id = %s", ("\n".join(lines), step_title, run_id))
            last_flush = time.monotonic()

    try:
        total = len(spec.steps)
        for i, step in enumerate(spec.steps, 1):
            title = f"{i}/{total} {step.title}"
            if ctx.cancelled.is_set():
                status = JobStatus.CANCELLED
                break
            lines.append(f"==> [{datetime.now():%H:%M:%S}] {title}")
            if step.requires is not None and not step.requires.exists():
                lines.append(f"    Bỏ qua: không có {step.requires.relative_to(ROOT_DIR)}")
                flush(title, force=True)
                continue
            flush(title, force=True)
            args = _format_args(step, params)
            env = _step_env(conn, params)
            if args[0] in NEEDS_API_KEY and args[1:2] != ["setup"] and not env.get("ESPOCRM_API_KEY") \
                    and not env.get("ESPO_API_KEY"):
                lines.append("    Chưa có API key EspoCRM: chạy job 'Khởi tạo hệ thống' trước "
                             "(hoặc điền ESPOCRM_API_KEY trong .env)")
            proc = subprocess.Popen([sys.executable, "-m", *args], cwd=BACKEND_DIR, env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                    encoding="utf-8", errors="replace")
            ctx.proc = proc
            timer = threading.Timer(STEP_TIMEOUT, proc.kill)
            timer.start()
            try:
                for raw in proc.stdout:
                    raw = raw.rstrip("\n")
                    if (m := API_KEY_RE.search(raw)) and set_secret(conn, API_KEY_SETTING, m.group(1), triggered_by):
                        redact.add(m.group(1))
                        lines.append("    (đã lưu API key EspoCRM vào ops.app_setting, mã hóa)")
                    lines.append(redact(raw))
                    flush(title)
                exit_code = proc.wait()
            finally:
                timer.cancel()
                ctx.proc = None
            if ctx.cancelled.is_set():
                status = JobStatus.CANCELLED
                lines.append("==> Đã hủy theo yêu cầu")
                break
            if exit_code != 0:
                status, failed_step = JobStatus.FAILED, " ".join(args[:2])
                lines.append(f"==> Lỗi: bước '{step.title}' kết thúc với mã {exit_code}")
                break
        lines.append(f"==> [{datetime.now():%H:%M:%S}] Kết thúc: {status.value}")
    except Exception as exc:   # lỗi của bộ chạy (mất kết nối CSDL...) vẫn phải ghi lại
        status, failed_step = JobStatus.FAILED, failed_step or "runner"
        lines.append(f"==> Lỗi bộ chạy: {type(exc).__name__}: {redact(str(exc))}")
        log.exception("Job %s lỗi", spec.name.value)
    finally:
        try:
            conn.execute(
                "UPDATE ops.job_run SET status = %s, finished_at = now(), exit_code = %s, output = %s "
                "WHERE id = %s", (status.value, exit_code, "\n".join(lines), run_id))
            conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK_KEY,))
        finally:
            conn.close()
            with _active_lock:
                _active.pop(run_id, None)
    return status, failed_step, "\n".join(list(lines)[-20:])


def cancel(run_id: int) -> bool:
    """Hủy lần chạy đang diễn ra trong tiến trình này. False nếu không tìm thấy."""
    with _active_lock:
        ctx = _active.get(run_id)
    if ctx is None:
        return False
    ctx.cancelled.set()
    if ctx.proc is not None and ctx.proc.poll() is None:
        ctx.proc.terminate()
    return True


def notify_failure(job: str, step: str, tail: str) -> None:
    """Email cảnh báo cho quản trị viên khi một job lỗi (vd ETL lỗi)."""
    try:
        from crm.settings import load_settings
        from notify import mailer
        crm_settings = load_settings()
        html = mailer.page(f"Job {job} lỗi", [
            f"<p>Bước <b>{mailer.esc(step)}</b> lỗi lúc {datetime.now():%d/%m/%Y %H:%M}.</p>",
            f"<pre>{mailer.esc(tail)}</pre>",
        ])
        mailer.send(crm_settings, crm_settings.alert_email_to, f"[HTKDTM] Cảnh báo: job {job} lỗi", html)
    except Exception as exc:   # gửi mail lỗi không được làm sập scheduler
        log.error("Không gửi được email cảnh báo: %s", exc)


def default_params(spec: JobSpec) -> dict:
    params: dict = {}
    if JobParam.MAX_PAGES in spec.params:
        params[JobParam.MAX_PAGES.value] = int(os.getenv("SCHEDULE_CRAWL_MAX_PAGES", "2"))
    return params


def run_blocking(name: JobName, triggered_by: str = "scheduler", params: dict | None = None) -> bool:
    """Dùng cho lịch tự động: chạy job đến hết, lỗi thì gửi email. Đang bận thì bỏ lượt này."""
    spec = JOB_SPECS[name]
    params = {**default_params(spec), **(params or {})}
    try:
        conn, run_id = acquire(spec, triggered_by, params)
    except JobBusyError as exc:
        log.warning("Bỏ lượt %s: %s", name.value, exc)
        return False
    log.info("== Bắt đầu job %s (lần chạy %s)", name.value, run_id)
    status, step, tail = execute(conn, run_id, spec, params, triggered_by)
    log.info("== Job %s: %s", name.value, status.value)
    if status == JobStatus.FAILED:
        notify_failure(name.value, step, tail)
    return status == JobStatus.SUCCESS
