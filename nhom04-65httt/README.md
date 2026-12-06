# Nhóm 4 – 65HTTT: Thu thập dữ liệu đa nguồn và CRM quản lý chủ nhà cho thuê

Tiến độ: [docs/tien-do.md](docs/tien-do.md) · Sơ đồ kho: [docs/star-schema.md](docs/star-schema.md)

## Yêu cầu
- Docker Desktop (Windows 10/11) hoặc Docker Engine + Compose v2
- Python 3.11+ (để chạy crawler, ETL ngoài container)

## Khởi chạy

```powershell
Copy-Item .env.example .env        # sửa mật khẩu, khóa, SUPERSET_SECRET_KEY
docker compose up -d --build
docker compose ps                  # chờ các dịch vụ ở trạng thái healthy/running
```

| Dịch vụ | Địa chỉ | Tài khoản |
|---|---|---|
| PostgreSQL (kho) | `localhost:5432` | `POSTGRES_USER` / `POSTGRES_PASSWORD` |
| EspoCRM | <http://localhost:8080> | `ESPOCRM_ADMIN_USERNAME` / `ESPOCRM_ADMIN_PASSWORD` |
| Superset | <http://localhost:8088> | `SUPERSET_ADMIN_USERNAME` / `SUPERSET_ADMIN_PASSWORD` |

Lần đầu EspoCRM mất 1–2 phút để cài đặt; Superset mất khoảng 1 phút để khởi tạo.

### Kiểm tra kho dữ liệu

```powershell
docker exec -it htkdtm-postgres psql -U htkdtm -d htkdtm -c "\dt dw.*"
docker exec -it htkdtm-postgres psql -U htkdtm -d htkdtm -c "\dx"
```

Kết quả đúng: 11 bảng trong `dw`, có extension `pgcrypto` và `postgis`.

### Kết nối Superset tới kho

Settings → Database Connections → + Database → PostgreSQL, URI:

```
postgresql://<POSTGRES_USER>:<POSTGRES_PASSWORD>@postgres:5432/<POSTGRES_DB>
```

(Dùng host `postgres`, không phải `localhost`, vì Superset chạy trong cùng mạng Docker.)

## Lưu ý
- Các file trong `src/database/` chỉ chạy khi volume còn trống. Sửa schema hoặc đổi mật khẩu
  thì phải tạo lại: `docker compose down -v` (**xóa toàn bộ dữ liệu**).
- Không commit file `.env`.
