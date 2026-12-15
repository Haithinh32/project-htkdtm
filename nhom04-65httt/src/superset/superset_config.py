import os

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

# Metadata của Superset lưu bằng SQLite trong volume superset_home (đủ cho đồ án)
SQLALCHEMY_DATABASE_URI = "sqlite:////app/superset_home/superset.db"

BABEL_DEFAULT_LOCALE = "vi"

# Cho phép nhúng dashboard vào EspoCRM (phase 6)
# DASHBOARD_RBAC: giới hạn từng dashboard theo role (dashboard 4 chỉ Trưởng nhóm xem)
# DRILL_BY: chuột phải để đi từ quận cũ xuống phường mới
FEATURE_FLAGS = {"EMBEDDED_SUPERSET": True, "DASHBOARD_RBAC": True, "DRILL_BY": True}

# Nền bản đồ cho bản đồ nhiệt ở dashboard 2 (khóa miễn phí ở mapbox.com)
MAPBOX_API_KEY = os.environ.get("MAPBOX_API_KEY", "")
# Mở API /api/v1/security/roles/ để superset/bootstrap.py tự tạo role MoiGioi, TruongNhom
# (chỉ admin gọi được)
FAB_ADD_SECURITY_API = True
TALISMAN_ENABLED = False
WTF_CSRF_ENABLED = True
