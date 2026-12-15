# Phase 7 – Tự động hóa và bảo vệ dữ liệu cá nhân

| | |
|---|---|
| **Phụ trách** | Ngô Hải Thịnh (lịch chạy, mã hóa, xóa dữ liệu theo hạn) · Đặng Thành Lộc (email tự động: cảnh báo và khuyến nghị) – theo mục 15 đề cương |
| **Thời gian** | Tuần 3 |
| **Phụ thuộc** | Phase 2, 3 (crawler, ETL chạy được thủ công) |
| **Mục trong đề cương** | 5.4 (nguyên tắc), 12.3 (tự động hóa) |

## Mục tiêu
Toàn bộ chuỗi chạy tự động theo lịch, có cảnh báo khi lỗi, và tuân thủ Luật Bảo vệ dữ liệu cá nhân 2025.

## Lịch chạy (APScheduler)

| Tác vụ | Tần suất |
|---|---|
| Thu thập → ETL → chấm Owner Score → tạo lead | Vài lần mỗi ngày |
| Đồng bộ trạng thái lead từ EspoCRM về kho | Hằng ngày |
| Xóa dữ liệu quá hạn | Hằng đêm |
| Email khuyến nghị cho môi giới | Hằng tuần |

## Email cảnh báo cho quản trị viên (Lộc)
Thịnh cung cấp dữ liệu lỗi trong `ops.crawl_run` và `ops.quality_log`; Lộc viết phần gửi email.
- Nguồn bị chặn (403, 429, captcha) – lấy từ `ops.crawl_run.status = 'blocked'`.
- ETL lỗi hoặc tỉ lệ thiếu trường tăng bất thường trong `ops.quality_log`.

## Bảo vệ dữ liệu cá nhân
- SĐT mã hóa bằng pgcrypto (`ops.contact`); kho `dw` chỉ lưu bản băm.
- Che SĐT và tên trước khi gửi văn bản cho Gemini.
- Lead không chuyển đổi tự xóa sau 90 ngày (`LEAD_RETENTION_DAYS`).
- Xóa ngay khi chủ nhà yêu cầu: đánh dấu `ops.contact.delete_requested_at`, job đêm xóa bản mã hóa và lead liên quan.
- Mỗi lần xem số đầy đủ được ghi log (`ops.phone_view_log`).
- Xóa toàn bộ dữ liệu thật sau khi kết thúc đồ án.

## Sản phẩm bàn giao
- `src/backend/scheduler.py`, `src/backend/jobs/retention.py` (Thịnh)
- `src/backend/jobs/alert.py` (Lộc)
- Service scheduler trong Docker Compose
- Website hệ thống (Thịnh): `src/backend/admin` (FastAPI) + `src/frontend` (React), service `admin`, <http://localhost:8090>:
  một địa chỉ, đăng nhập một lần, CRM (EspoCRM ở `/crm`), 4 dashboard (Superset nhúng bằng guest token), AI và vận hành.
  Bộ chạy job dùng chung `src/backend/jobs/runner.py`, lịch sử chạy `ops.job_run` (`src/database/08_admin.sql`)

## Cách chạy (đã làm)

Cách chính: cổng quản trị <http://localhost:8090> → trang **Lịch chạy tự động** (bật / tắt, mặc định TẮT),
trang **Vận hành** (chạy ngay từng job, xem log), trang **Bảo vệ dữ liệu** (yêu cầu xóa, xóa toàn bộ).
Hướng dẫn: [src/frontend/README.md](../../src/frontend/README.md).

Dòng lệnh tương đương, chạy trong thư mục `src/backend`:

```bash
python scheduler.py --list            # xem 5 job và giờ chạy kế tiếp
python scheduler.py --once pipeline   # chạy ngay một job: pipeline | alert | sync | retention | recommend
python scheduler.py                   # chạy lịch, giữ tiến trình

python -m jobs.retention run                          # job đêm: xóa quá hạn + xử lý yêu cầu xóa
python -m jobs.retention request-delete 0912345678    # chủ nhà yêu cầu xóa (SĐT hoặc phone_hash), xóa ngay
python -m jobs.retention purge-all --xac-nhan XOA-HET # kết thúc đồ án: xóa toàn bộ dữ liệu thật
```

Trong Docker (chỉ bật sau khi hỏi giảng viên): `docker compose --profile scheduler up -d --build`.
Giờ chạy đổi trong `.env` (các biến `SCHEDULE_*`).

| Job | Mặc định | Các bước |
|---|---|---|
| `pipeline` | 6h, 12h, 18h | `crawler.run_all` → `etl.load` → `crm push-leads` → `jobs.alert` |
| `alert` | 15 phút/lần | `jobs.alert` |
| `sync` | 23:30 hằng ngày | `crm sync` |
| `retention` | 02:00 hằng đêm | `jobs.retention run` |
| `recommend` | 07:00 thứ Hai | `recommend` |

- Mỗi bước là một tiến trình con; cả hệ thống chỉ một job chạy tại một thời điểm (khóa advisory PostgreSQL,
  dùng chung giữa cổng quản trị và service scheduler); job đến giờ mà đang bận thì bỏ lượt đó.
- Mỗi lần chạy ghi vào `ops.job_run` (output đã che mật khẩu, API key).
- Bước nào lỗi (gồm ETL lỗi) thì dừng job và gửi email cho `ALERT_EMAIL_TO`.
- Yêu cầu xóa: xóa lead trong EspoCRM, bản mã hóa SĐT, tên người đăng trong `dw`, dữ liệu thô của
  người đó. Vẫn giữ `phone_hash` + mốc yêu cầu để lần thu thập sau không tạo lại lead, ETL không ghi lại tên.
- SĐT không còn thấy quá `LEAD_RETENTION_DAYS` ngày và không gắn lead thì bị xóa khỏi `ops.contact`.

## Tiêu chí hoàn thành
- Để hệ thống chạy 24 giờ: có các lượt crawl/ETL thành công trong `ops.crawl_run`.
- Giả lập nguồn trả 429 → nhận được email cảnh báo, crawler dừng nguồn đó.
- Dữ liệu cũ hơn hạn bị xóa sau job đêm; yêu cầu xóa được xử lý.

## Rủi ro (mục 17 đề cương)
| Rủi ro | Mức | Phương án dự phòng |
|---|---|---|
| Rủi ro pháp lý về dữ liệu cá nhân | Thấp | Không vượt chặn; mã hóa và băm SĐT; xóa dữ liệu thật sau đồ án; **hỏi giảng viên trước khi chạy định kỳ** |
