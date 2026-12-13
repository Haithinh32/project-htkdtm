# Tiến độ dự án – Nhóm 4 (65HTTT)

Tích `[x]` khi xong. Chi tiết từng phase xem trong [phases/](phases/).

**Phụ trách:** Thịnh = Thu thập, ETL, kho dữ liệu · Hiếu = AI (dự kiến) · Lộc = CRM và BI

**Rủi ro lớn nhất (mục 17 đề cương):** không đủ thời gian (mức Cao). Ưu tiên phạm vi bắt buộc; phase 9 chỉ làm khi phase 1–8 đã xong.

## Tổng quan

| Phase | Nội dung | Phụ trách | Tuần | Tài liệu |
|:-:|---|---|:-:|---|
| 1 | Hạ tầng và thiết kế kho dữ liệu | Thịnh (+ Lộc kiểm tra EspoCRM, Superset) | 1 | [phase-1](phases/phase-1-ha-tang-va-kho-du-lieu.md) |
| 2 | Thu thập dữ liệu | Thịnh + cả nhóm gán nhãn | 1 | [phase-2](phases/phase-2-thu-thap-du-lieu.md) |
| 3 | ETL và nạp kho | Thịnh | 2 | [phase-3](phases/phase-3-etl-va-nap-kho.md) |
| 4 | Mô hình AI | Hiếu | 1–2 | [phase-4](phases/phase-4-mo-hinh-ai.md) |
| 5 | CRM (EspoCRM) | Lộc | 2 | [phase-5](phases/phase-5-crm-espocrm.md) |
| 6 | Dashboard và khuyến nghị | Lộc | 3 | [phase-6](phases/phase-6-dashboard-va-khuyen-nghi.md) |
| 7 | Tự động hóa và bảo vệ dữ liệu | Thịnh (lịch chạy, xóa dữ liệu) + Lộc (email) | 3 | [phase-7](phases/phase-7-tu-dong-hoa-va-bao-ve-du-lieu.md) |
| 8 | Kiểm thử, báo cáo, demo | Cả nhóm | 3 | [phase-8](phases/phase-8-kiem-thu-bao-cao-demo.md) |
| 9 | Mở rộng (nếu còn thời gian) | – | sau | [phase-9](phases/phase-9-mo-rong.md) |

---

## Phase 1 – Hạ tầng và thiết kế kho dữ liệu (Thịnh)
- [x] `docker-compose.yml` với PostgreSQL 16 + PostGIS + pgcrypto
- [x] `.env.example`
- [x] Tạo schema `raw`, `dw`, `ops`
- [x] Bảng staging `raw.listing_raw`, `raw.listing_seen`, `raw.poster_raw`
- [x] 8 bảng Dim, có sẵn dữ liệu `dim_time`, `dim_property_type`, `dim_source`, `dim_lead_status`
- [x] 3 bảng Fact
- [x] Bảng `ops`: `crawl_run`, `quality_log`, `etl_watermark`, `contact`, `phone_view_log`; view `v_lead_candidates`
- [x] Chạy thử `docker compose up -d`, kiểm tra đủ bảng và extension
- [x] Thêm container EspoCRM (CSDL riêng) vào Docker Compose
- [x] Thêm container Superset vào Docker Compose
- [x] README hướng dẫn chạy
- [ ] Lộc đăng nhập được EspoCRM và Superset
- [x] Vẽ sơ đồ Star Schema cho báo cáo ([star-schema.md](star-schema.md))
- [ ] Cả 3 thành viên chạy được Docker Compose trên máy mình

## Phase 2 – Thu thập dữ liệu (Thịnh)
- [x] Khung `src/backend/` (`requirements.txt`, `config.py`, `db.py`)
- [x] Crawler Phongtro123 (Scrapy, JSON-LD, nạp tăng dần)
- [x] Crawler Phongtro123: trang chi tiết (tên, ID, số tin người đăng)
- [x] Crawler Chợ Tốt (httpx, API, ~1 req/s, thông tin người đăng)
- [x] Ghi `ops.crawl_run`; dừng nguồn khi gặp 403/429/captcha
- [x] Cập nhật `raw.listing_seen`
- [x] Chạy đợt thu thập đầu tiên (quét toàn bộ: 4.631 tin Chợ Tốt, 5.013 tin Phongtro123)
- [x] Script xuất ~200 tin sang Label Studio (che SĐT)
- [ ] Xuất ~200 tin sang Label Studio (sau đợt thu thập đầu)
- [ ] Cả nhóm gán nhãn xong ~200 tin

## Phase 3 – ETL và nạp kho (Thịnh)
- [x] Làm sạch: trùng, thiếu giá, ngoài Hà Nội, HTML, Unicode
- [x] Chuẩn hóa giá, diện tích (kể cả lấy từ mô tả), giá/m², loại hình
- [x] Đổi địa chỉ sang phường mới (`vietnamadminunits`), nạp `dim_location`
- [x] SĐT: chuẩn hóa, mã hóa vào `ops.contact`, băm vào `dim_poster`
- [x] Gộp chủ nhà (`owner_cluster_id`), tính đặc trưng hành vi
- [x] Cờ giá/diện tích bất thường
- [x] Đánh dấu tin biến mất, tính số ngày hiển thị
- [x] Nạp Dim → Fact, nạp tăng dần theo `etl_watermark`
- [x] Ghi `ops.quality_log`
- [x] Tích hợp API `/extract`, `/score` (phía ETL; hợp đồng trong [api-ai.md](api-ai.md))
- [ ] Chạy thử `/extract`, `/score` với API thật của Hiếu
- [x] Unit test chuẩn hóa giá, diện tích, SĐT
- [x] Câu SQL mẫu OLAP và 3 câu hỏi nghiệp vụ
- [x] Chạy ETL trên dữ liệu thật: 9.630 tin trong `dw` (4.631 Chợ Tốt + 4.999 Phongtro123)
- [x] Chia sẻ kho `dw` ẩn danh qua GitHub (`src/database/06_dw_snapshot.sql.gz`, tự nạp khi khởi tạo)
- [ ] Bổ sung trang chi tiết Phongtro123 cho toàn bộ tin, xuất lại `dw` snapshot

## Phase 4 – Mô hình AI (Hiếu)
- [ ] Dựng Label Studio, thống nhất định nghĩa 4 nhóm người đăng
- [ ] Bóc tách tầng 1: viết tắt + regex
- [ ] Bóc tách tầng 2: underthesea
- [ ] Bóc tách tầng 3: Gemini + instructor (che SĐT, tên trước khi gửi)
- [ ] Kiểm tra giá trị trích ra có trong văn bản gốc
- [ ] Đánh giá F1 từng trường, tỉ lệ gọi Gemini
- [ ] Baseline Owner Score chỉ dùng từ khóa
- [ ] Owner Score Logistic Regression (đặc trưng hành vi + nội dung + `company_ad`)
- [ ] Đánh giá precision/recall/F1 theo nhóm, chia tập theo người đăng
- [ ] API FastAPI `/extract`, `/score` trong Docker Compose
- [ ] Ghi phiên bản mô hình vào `dim_model`
- [ ] Kết nối PostgreSQL thông qua cấu hình chung của backend
- [ ] Tích hợp dữ liệu thực tế từ kho DW vào module AI
- [ ] Chạy thử Regex trên 9.630 tiêu đề tin đăng
- [ ] Kiểm tra 4.675 bản ghi người đăng phục vụ Owner Score
- [ ] Thống kê độ bao phủ các trường thông tin
- [ ] Kiểm thử tự động: 35/35 test thành công
- [ ] Cải tiến Regex dựa trên dữ liệu thực tế

## Phase 5 – CRM EspoCRM (Lộc)
- [ ] Cấu hình trường lead và 6 trạng thái
- [ ] Phân quyền 3 vai trò, tạo tài khoản mẫu
- [ ] Đẩy lead từ `ops.v_lead_candidates` qua REST API, không trùng khi chạy lại
- [ ] Ẩn SĐT, chỉ hiện khi bấm "Liên hệ", ghi `ops.phone_view_log`
- [ ] Đồng bộ trạng thái lead về `dw.fact_lead_activity`, `dim_broker`
- [ ] Ghi nhóm thật khi xác minh vào `fact_owner_score.true_group`

## Phase 6 – Dashboard và khuyến nghị (Lộc)
- [ ] Kết nối Superset tới schema `dw`
- [ ] Dataset SQL cho 7 KPI
- [ ] Dashboard 1: Tổng quan thị trường
- [ ] Dashboard 2: Nguồn cung theo khu vực (bản đồ, drill-down)
- [ ] Dashboard 3: Giá thuê
- [ ] Dashboard 4: Lead và hiệu suất
- [ ] Bộ lọc dùng chung
- [ ] Nhúng dashboard vào EspoCRM
- [ ] Sinh khuyến nghị hằng tuần (4 loại)
- [ ] Viết 3–5 insight có số liệu

## Phase 7 – Tự động hóa và bảo vệ dữ liệu (Thịnh, Lộc)
- [ ] `scheduler.py`: crawl → ETL → chấm điểm → tạo lead vài lần/ngày
- [ ] Job đồng bộ lead hằng ngày
- [ ] Job xóa lead quá 90 ngày và xóa theo yêu cầu
- [ ] Email cảnh báo nguồn bị chặn / ETL lỗi (Lộc)
- [ ] Email khuyến nghị hằng tuần (Lộc)
- [ ] Hỏi giảng viên trước khi bật chạy định kỳ
- [ ] Đóng gói scheduler vào Docker Compose
- [ ] Chạy thử 24 giờ liên tục

## Phase 8 – Kiểm thử, báo cáo, demo (cả nhóm)
- [ ] Kiểm thử end-to-end trên máy sạch
- [ ] Kiểm thử phân quyền 3 vai trò
- [ ] Kiểm tra không có SĐT rõ trong `dw`
- [ ] Cập nhật `danhsachnhom.md` (nhiệm vụ, tỷ lệ đóng góp, email, hướng dẫn chạy)
- [ ] Báo cáo cuối kỳ
- [ ] Slide
- [ ] Video demo
- [ ] Mở Pull Request nộp bài
- [ ] Xóa dữ liệu thật sau khi kết thúc đồ án

## Phase 9 – Mở rộng (tùy chọn)
- [ ] Nguồn Phongtro.vn
- [ ] Nguồn Alonhadat
- [ ] Facebook qua extension send-to-webhook
- [ ] Node-RED
- [ ] PhoBERT tinh chỉnh
- [ ] Chống trùng nâng cao (Splink, datasketch, imagehash)
- [ ] Vòng phản hồi huấn luyện lại Owner Score
- [ ] Chatbot hỏi đáp trên kho
