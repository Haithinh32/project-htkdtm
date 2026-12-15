"""Giá trị cố định dùng chung của cổng quản trị."""
from enum import Enum

from jobs.runner import JobGroup, JobName, JobParam, JobStatus  # noqa: F401  (dùng lại enum của bộ chạy)


class UserRole(str, Enum):
    ADMIN = "admin"            # quản trị viên: vận hành toàn hệ thống, xem mọi dashboard
    LEADER = "truong_nhom"     # trưởng nhóm môi giới: CRM của nhóm + dashboard lead/hiệu suất
    USER = "user"              # môi giới: CRM của mình + dashboard thị trường


class ServiceName(str, Enum):
    POSTGRES = "postgres"
    ESPOCRM = "espocrm"
    SUPERSET = "superset"
    AI = "ai"


class ServiceStatus(str, Enum):
    UP = "up"
    DOWN = "down"
    NOT_CONFIGURED = "not_configured"


class ErrorCode(str, Enum):
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    JOB_BUSY = "JOB_BUSY"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class SettingKey(str, Enum):
    SCHEDULER_ENABLED = "scheduler_enabled"


class EspoScope(str, Enum):
    """Mức quyền đọc Lead trong ACL EspoCRM (App/user), dùng để nhận ra trưởng nhóm."""
    TEAM = "team"
    ALL = "all"


class AiSource(str, Enum):
    """Nguồn tin đăng mà mô hình AI đã học (crawler.chotot / crawler.phongtro123)."""
    CHOTOT = "chotot"
    PHONGTRO123 = "phongtro123"


class PropertyType(str, Enum):
    NHA_NGUYEN_CAN = "nha_nguyen_can"
    CHUNG_CU = "chung_cu"
    CAN_HO_MINI = "can_ho_mini"
    PHONG_TRO = "phong_tro"
