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

## Dữ liệu có sẵn

Lần `docker compose up` đầu tiên tự nạp `src/database/06_dw_snapshot.sql.gz`: kho `dw` đã xử lý
từ dữ liệu thật (~9.600 tin Phongtro123 + Chợ Tốt), **đã ẩn danh** (không SĐT, không tên người đăng).
Đủ để làm dashboard (phase 6), thử SQL OLAP, huấn luyện/thử Owner Score trên đặc trưng hành vi.

Không có dữ liệu thô (`raw.*`) và SĐT mã hóa (`ops.contact`). Ai cần thì tự thu thập:

```powershell
cd src/backend
python -m venv .venv; .venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m crawler.chotot --all
.venv\Scripts\python -m crawler.phongtro123 --all --detail-limit 0
.venv\Scripts\python -m etl.load
```

Người giữ dữ liệu thô cập nhật file chia sẻ bằng `python -m etl.dw_snapshot` (tự kiểm tra không còn SĐT/tên).

## Chạy tự động (phase 7)

Lịch chạy bằng APScheduler, chi tiết trong [docs/phases/phase-7-tu-dong-hoa-va-bao-ve-du-lieu.md](docs/phases/phase-7-tu-dong-hoa-va-bao-ve-du-lieu.md).
Chỉ bật sau khi hỏi giảng viên:

```bash
docker compose --profile scheduler up -d --build
```

Chạy tay một job: `cd src/backend` rồi `python scheduler.py --once pipeline` (hoặc `alert`, `sync`, `retention`, `recommend`).

## Lưu ý
- Các file trong `src/database/` chỉ chạy khi volume còn trống. Máy đã có dữ liệu thì chạy tay file SQL
  mới/sửa (các file viết để chạy lại được), ví dụ:
  `docker compose exec -T postgres psql -U htkdtm -d htkdtm < src/database/05_ops.sql`.
  Không dùng `docker compose down -v` trên máy có dữ liệu thô thật (**xóa toàn bộ dữ liệu**).
- Không commit file `.env`.
