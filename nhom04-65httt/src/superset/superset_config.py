import os

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

# Metadata của Superset lưu bằng SQLite trong volume superset_home (đủ cho đồ án)
SQLALCHEMY_DATABASE_URI = "sqlite:////app/superset_home/superset.db"

BABEL_DEFAULT_LOCALE = "vi"

# Cho phép nhúng dashboard vào EspoCRM (phase 6)
FEATURE_FLAGS = {"EMBEDDED_SUPERSET": True}
TALISMAN_ENABLED = False
WTF_CSRF_ENABLED = True
