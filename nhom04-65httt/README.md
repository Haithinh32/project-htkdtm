# Nhóm 4 – 65HTTT: Thu thập dữ liệu đa nguồn và CRM quản lý chủ nhà cho thuê

Tiến độ: [docs/tien-do.md](docs/tien-do.md) · Sơ đồ kho: [docs/star-schema.md](docs/star-schema.md)

## Yêu cầu
- Docker Desktop (Windows 10/11) hoặc Docker Engine + Compose v2
- Python 3.11+ (để chạy crawler, ETL ngoài container)

## Khởi chạy

```powershell
Copy-Item .env.example .env        # chạy thật lâu dài thì đổi mật khẩu, khóa, SUPERSET_SECRET_KEY
docker compose up -d --build
```

Máy mới (ví dụ máy chấm) không cần file nào gửi riêng: `.env.example` giữ nguyên vẫn chạy được, kho đã có sẵn
9.700 tin ẩn danh trong `src/database/06_dw_snapshot.sql.gz`. Đã thử: clone mới → chép `.env.example` → `docker compose up`
→ **Khởi tạo hệ thống** chạy đủ 10 bước, dashboard ra đúng các số trong `docs/bao-cao-ket-qua.md`.
Không có `GEMINI_API_KEY` thì các bước gọi Gemini tự bỏ qua; kết quả Gemini đã chấm sẵn nằm trong kho.
Không cần thư mục `src/database/data/` (dữ liệu thô có SĐT, cố ý không đưa lên git) và không cần file mô hình LR.

Sau đó cả hệ thống nằm trong **một website** <http://localhost:8090>, không cần dòng lệnh và không phải
mở từng địa chỉ riêng:

1. Đăng nhập bằng `ESPOCRM_ADMIN_USERNAME` / `ESPOCRM_ADMIN_PASSWORD` trong `.env`.
2. Vào **Vận hành → Khởi tạo hệ thống → Chạy** (chỉ lần đầu, khoảng vài phút): rebuild EspoCRM, tạo
   team / role / tài khoản demo, 4 dashboard Superset, nạp dữ liệu, chạy ETL + AI, tạo lead, đồng bộ lead về kho.
3. Từ đó mọi người (quản trị, trưởng nhóm, môi giới) đăng nhập **một lần** bằng tài khoản EspoCRM và dùng ngay
   trong trang: **Quản lý lead** (EspoCRM nằm trong cổng, đã đăng nhập sẵn), **Báo cáo** (4 dashboard Superset
   theo vai trò, không cần tài khoản Superset), **Phân tích AI** (bóc tách tin, chấm Owner Score) và các trang
   quản trị. Chi tiết: [src/frontend/README.md](src/frontend/README.md).

| Dịch vụ | Địa chỉ | Tài khoản |
|---|---|---|
| **Website hệ thống** | <http://localhost:8090> | tài khoản EspoCRM (demo tạo ở bước 2) |
| EspoCRM (gốc, khi cần sửa sâu) | <http://localhost:8080> | như trên; trong website là <http://localhost:8090/crm/> |
| Superset (gốc, khi cần sửa chart) | <http://localhost:8088> | `SUPERSET_ADMIN_USERNAME` / `SUPERSET_ADMIN_PASSWORD` |
| API AI | <http://localhost:8001/docs> | |
| PostgreSQL (kho) | `localhost:5432` | `POSTGRES_USER` / `POSTGRES_PASSWORD` |

Lần đầu EspoCRM mất 1–2 phút để cài đặt; Superset mất khoảng 1 phút để khởi tạo (job Khởi tạo tự đợi).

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

Không có dữ liệu thô (`raw.*`) và SĐT mã hóa (`ops.contact`). Ai cần thì tự thu thập: bấm **Vận hành → Thu thập tin mới** rồi **Chạy ETL** trên cổng quản trị, hoặc chạy tay:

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
Bật / tắt trên cổng quản trị, trang **Lịch chạy tự động** (mặc định TẮT; chỉ bật sau khi hỏi giảng viên).

Không dùng cổng quản trị thì có thể chạy service scheduler riêng (không bật cùng lúc với lịch trên cổng):
`docker compose --profile scheduler up -d --build`, hoặc chạy tay một job: `cd src/backend` rồi
`python scheduler.py --once pipeline` (hoặc `alert`, `sync`, `retention`, `recommend`).

## Lưu ý
- Các file trong `src/database/` chỉ chạy khi volume còn trống. Máy đã có dữ liệu thì chạy tay file SQL
  mới/sửa (các file viết để chạy lại được), ví dụ:
  `docker compose exec -T postgres psql -U htkdtm -d htkdtm < src/database/05_ops.sql`.
  Không dùng `docker compose down -v` trên máy có dữ liệu thô thật (**xóa toàn bộ dữ liệu**).
- Không commit file `.env`.
