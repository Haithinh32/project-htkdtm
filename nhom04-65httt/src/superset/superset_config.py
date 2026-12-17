import os

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

# Metadata của Superset lưu bằng SQLite trong volume superset_home (đủ cho đồ án)
SQLALCHEMY_DATABASE_URI = "sqlite:////app/superset_home/superset.db"

# Không đặt BABEL_DEFAULT_LOCALE = "vi": Superset 6.1 không có bản dịch tiếng Việt và mặc định LANGUAGES = {},
# nên giao diện đầy đủ (trang đăng nhập, dashlet trong EspoCRM) đọc LANGUAGES["vi"].flag -> lỗi
# "Cannot read properties of undefined (reading 'flag')" và chỉ hiện trang trắng. Tên chart, dashboard
# vẫn là tiếng Việt do superset/bootstrap.py đặt; dashboard nhúng trên cổng 8090 không bị ảnh hưởng.
BABEL_DEFAULT_LOCALE = "en"

# Cho phép nhúng dashboard vào EspoCRM (phase 6)
# DASHBOARD_RBAC: giới hạn từng dashboard theo role (dashboard 4 chỉ Trưởng nhóm xem)
# DRILL_BY: chuột phải để đi từ quận cũ xuống phường mới
FEATURE_FLAGS = {"EMBEDDED_SUPERSET": True, "DASHBOARD_RBAC": True, "DRILL_BY": True}

# Nền bản đồ cho bản đồ nhiệt ở dashboard 2: OpenStreetMap, không cần khóa.
# Mục đầu tiên là mặc định; chart do superset/bootstrap.py tạo dùng OSM_TILE_URL.
OSM_TILE_URL = "tile://https://tile.openstreetmap.org/{z}/{x}/{y}.png"
DECKGL_BASE_MAP = [[OSM_TILE_URL, "OpenStreetMap"]]
# Tùy chọn: có khóa Mapbox (mapbox.com) thì thêm được các nền Mapbox
MAPBOX_API_KEY = os.environ.get("MAPBOX_API_KEY", "")
if MAPBOX_API_KEY:
    DECKGL_BASE_MAP.append(["mapbox://styles/mapbox/light-v9", "Mapbox Light"])
# Mở API /api/v1/security/roles/ để superset/bootstrap.py tự tạo role MoiGioi, TruongNhom
# (chỉ admin gọi được)
FAB_ADD_SECURITY_API = True
TALISMAN_ENABLED = False
WTF_CSRF_ENABLED = True

# Cổng quản trị (http://localhost:8090) nhúng dashboard bằng Embedded SDK + guest token:
# người dùng không cần tài khoản Superset, cổng chỉ cấp token cho đúng dashboard vai trò đó được xem.
# Khách dùng quyền của Gamma (giao diện); dữ liệu chỉ đọc được qua dataset của dashboard trong token.
GUEST_ROLE_NAME = "Gamma"
GUEST_TOKEN_JWT_SECRET = os.environ.get("SUPERSET_GUEST_TOKEN_SECRET") or SECRET_KEY
GUEST_TOKEN_JWT_EXP_SECONDS = 300

# Tắt dò định dạng ngày khi refresh dataset (superset/bootstrap.py gọi refresh ở lần Khởi tạo thứ 2 trở đi).
# Superset 6.1 gọi database.get_df(sql, dataset.schema): schema "dw" bị truyền vào tham số catalog, nên kết
# nối tới database tên "dw" (không tồn tại) và log lỗi 'database "dw" does not exist' cho mọi cột ngày.
# Cột ngày trong các view dw.* đều là kiểu DATE/TIMESTAMP thật, không cần dò định dạng chuỗi.
DATASET_AUTO_DETECT_DATETIME_FORMATS = False
