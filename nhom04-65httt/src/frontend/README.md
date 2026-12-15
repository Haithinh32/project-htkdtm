# Website hệ thống HTKDTM (frontend)

Một website duy nhất <http://localhost:8090> chứa cả hệ thống: CRM, báo cáo, AI và vận hành. React 19 + Vite +
Ant Design; backend là FastAPI trong [src/backend/admin](../backend/admin). Khi chạy bằng Docker, container
`admin` phục vụ giao diện, API (`/api`) và EspoCRM (`/crm`, chuyển tiếp tới container EspoCRM).

Người dùng đăng nhập **một lần** bằng tài khoản EspoCRM, không phải mở link EspoCRM / Superset / API AI riêng:

| Thành phần | Cách nằm trong website |
|---|---|
| EspoCRM (quản lý lead, 3 vai trò) | Backend chuyển tiếp `/crm/*` tới EspoCRM nên CRM chạy cùng địa chỉ với website và nhúng được (EspoCRM chỉ cho nhúng cùng nguồn). Lúc đăng nhập, backend lấy token EspoCRM, trình duyệt ghi vào `localStorage espo-user-auth` như chính EspoCRM, nên khung CRM mở ra là đã đăng nhập. Đăng xuất website thì hủy luôn token. |
| 4 dashboard Superset | Embedded SDK (`@superset-ui/embedded-sdk`) + guest token. Backend dùng tài khoản admin Superset xin token cho đúng dashboard vai trò đó được xem, hết hạn sau 5 phút (SDK tự xin lại). Cấu hình ở [superset_config.py](../superset/superset_config.py) (`GUEST_ROLE_NAME`). |
| API AI | Backend gọi nội bộ (`/api/ai/extract`, `/api/ai/score`), trình duyệt không gọi thẳng API AI. |

Phần tùy biến vẫn nằm ở chỗ cũ:

| Phần | Nằm ở đâu |
|---|---|
| Website (thư mục này) | `src/frontend`, backend [src/backend/admin](../backend/admin) |
| Tùy biến EspoCRM (trường lead, quyền, hook) | [src/backend/crm/espocrm/](../backend/crm/espocrm/) |
| Nút "Liên hệ" (hiện SĐT, ghi nhật ký) | [reveal-phone.js](../backend/crm/espocrm/client/custom/src/handlers/lead/reveal-phone.js) |
| 4 dashboard Superset | [src/backend/superset/bootstrap.py](../backend/superset/bootstrap.py) |

## Đăng nhập và vai trò

| Vai trò (theo tài khoản EspoCRM) | Thấy gì |
|---|---|
| Quản trị (user admin EspoCRM, hoặc `ESPOCRM_ADMIN_USERNAME` trong `.env`) | Mọi trang, 4 dashboard |
| Trưởng nhóm môi giới (quyền đọc lead cả nhóm) | Tổng quan, Quản lý lead, Báo cáo (4 dashboard), Phân tích AI |
| Môi giới | Tổng quan, Quản lý lead, Báo cáo (3 dashboard thị trường, không có dashboard lead), Phân tích AI |

`ESPOCRM_ADMIN_USERNAME` / `ESPOCRM_ADMIN_PASSWORD` trong `.env` đăng nhập được ngay cả khi EspoCRM
chưa cài xong, để chạy "Khởi tạo hệ thống" ở lần đầu (khi đó khung CRM sẽ hỏi đăng nhập EspoCRM).

## Các trang

| Trang | Ai dùng | Chức năng | Thay cho |
|---|---|---|---|
| Tổng quan | mọi người | Lối vào các chức năng, tình trạng 4 dịch vụ; quản trị thấy thêm số liệu kho, lượt thu thập / ETL gần nhất | `docker compose ps` |
| Quản lý lead (CRM) | mọi người | EspoCRM đầy đủ ngay trong trang | mở <http://localhost:8080> và đăng nhập lại |
| Báo cáo | mọi người | 4 dashboard Superset theo vai trò, có bộ lọc | mở <http://localhost:8088> với tài khoản Superset riêng |
| Phân tích AI | mọi người | Bóc tách tin đăng, chấm Owner Score một người đăng | gọi <http://localhost:8001/docs> |
| Vận hành | quản trị | Nút chạy từng job, log trực tiếp, lịch sử chạy, hủy job | các lệnh ở bảng dưới |
| Dữ liệu thu thập | quản trị | Nhật ký `ops.crawl_run` (bị chặn, lỗi) và chất lượng `ops.quality_log` | truy vấn SQL |
| Bảo vệ dữ liệu | quản trị | Xóa theo yêu cầu chủ nhà (nhập SĐT, băm ngay trên máy chủ), xóa toàn bộ khi kết thúc đồ án (gõ `XOA-HET`) | `python -m jobs.retention ...` |
| Lịch chạy tự động | quản trị | Bật / tắt lịch, giờ chạy kế tiếp (mặc định TẮT; hỏi giảng viên trước khi bật) | `docker compose --profile scheduler up` |

Job trên trang Vận hành (định nghĩa ở [jobs/runner.py](../backend/jobs/runner.py)):

| Job | Các bước (`python -m ...` trong `src/backend`) |
|---|---|
| Khởi tạo hệ thống | `jobs.espo_rebuild` (kèm đặt siteUrl = `ESPOCRM_SITE_URL`) → `crm setup --demo-users` → `superset.bootstrap` → `crawler.snapshot import` (nếu có bản lưu) → `etl.load` → `crm push-leads` → `crm sync` |
| Thu thập → ETL → lead → cảnh báo | `crawler.run_all --max-pages N` → `etl.load` → `crm push-leads` → `jobs.alert` |
| Thu thập / Nạp bản lưu / ETL / Xuất kho ẩn danh | `crawler.run_all` / `crawler.snapshot import` / `etl.load` / `etl.dw_snapshot` |
| Tạo lead / Đồng bộ / Khuyến nghị / Cảnh báo | `crm push-leads` / `crm sync` / `recommend` / `jobs.alert` |
| Cập nhật dashboard Superset | `superset.bootstrap` |
| Xóa dữ liệu quá hạn | `jobs.retention run` |

- Mỗi lúc chỉ một job chạy (khóa advisory PostgreSQL, dùng chung với `scheduler.py`).
- Mỗi lần chạy ghi vào `ops.job_run` ([08_admin.sql](../database/08_admin.sql)); output đã che mật khẩu, API key.
- Job lỗi gửi email cho `ALERT_EMAIL_TO`.
- API key EspoCRM do bước `crm setup` tạo được lưu mã hóa (`pgp_sym_encrypt`, khóa `PHONE_ENC_KEY`) trong
  `ops.app_setting`; các job sau tự dùng, không cần chép vào `.env`.

## Phát triển

```powershell
# Terminal 1: backend (cổng 8090)
cd src/backend
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m admin

# Terminal 2: giao diện có hot reload tại http://localhost:5173 (gọi /api và /crm sang cổng 8090)
cd src/frontend
npm install
npm run dev
```

`npm run build` tạo `dist/`; `python -m admin` tự phục vụ `dist/` nếu có. Tài liệu API: <http://localhost:8090/api/docs>.

Cấu trúc `src/`: `pages/` (mỗi trang một file), `components/`, `config/api.js` (mọi đường dẫn API),
`constants/` (trạng thái, tên job, nhãn), `context/AuthContext.jsx`, `hooks/useApi.js`, `services/http.js`.
