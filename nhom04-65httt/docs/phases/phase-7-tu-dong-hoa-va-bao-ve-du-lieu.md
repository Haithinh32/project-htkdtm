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

## Tiêu chí hoàn thành
- Để hệ thống chạy 24 giờ: có các lượt crawl/ETL thành công trong `ops.crawl_run`.
- Giả lập nguồn trả 429 → nhận được email cảnh báo, crawler dừng nguồn đó.
- Dữ liệu cũ hơn hạn bị xóa sau job đêm; yêu cầu xóa được xử lý.

## Rủi ro (mục 17 đề cương)
| Rủi ro | Mức | Phương án dự phòng |
|---|---|---|
| Rủi ro pháp lý về dữ liệu cá nhân | Thấp | Không vượt chặn; mã hóa và băm SĐT; xóa dữ liệu thật sau đồ án; **hỏi giảng viên trước khi chạy định kỳ** |
