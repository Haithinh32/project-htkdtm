# Danh Sách Nhóm Và Phân Công Nhiệm Vụ

## 1. Thông Tin Chung

- **Tên nhóm:** nhom04-65httt
- **Tên lớp học phần:** Hệ thống kinh doanh thông minh
- **Tên đề tài:** Xây dựng hệ thống thông minh thu thập, bóc tách dữ liệu và tự động hóa CRM quản lý chủ nhà cho thuê từ đa nguồn, ứng dụng AI nhận diện tin chính chủ
- **Giảng viên hướng dẫn:** TS. Đỗ Oanh Cường

---

## 2. Danh Sách Thành Viên

| STT | Họ và Tên | Mã Sinh Viên | Lớp Sinh Hoạt | Vai Trò | Nhiệm Vụ Phân Công | Tỷ Lệ Đóng Góp (%) | Email |
| :-: | :--- | :-: | :-: | :--- | :--- | :-: | :--- |
| 1 | Ngô Hải Thịnh | 2351160554 | 65HTTT | Nhóm trưởng | Thu thập, ETL và kho dữ liệu: crawler, lịch chạy, ETL, Star Schema, nhật ký chất lượng, mã hóa và xóa dữ liệu theo hạn; điều phối nhóm, Docker Compose | 40% | ngo.haithinh2005@gmail.com |
| 2 | Nguyễn Văn Hiếu | 2351160520 | 65HTTT | Thành viên | AI: chủ trì gán nhãn, mô hình bóc tách, Owner Score, API FastAPI, đánh giá mô hình | 30% | [Email] |
| 3 | Đặng Thành Lộc | 2351160534 | 65HTTT | Thành viên | CRM và BI: cấu hình EspoCRM, KPI và dashboard Superset | 30% | [Email] |

---

## 3. Cấu Trúc Mã Nguồn Trong Thư Mục Nhóm

Mã nguồn của nhóm phải được đặt trong thư mục này theo cấu trúc khuyến nghị:

```text
<tennhom-tenlop>/
├── danhsachnhom.md        # Tệp tin thông tin nhóm này
├── README.md              # (Tùy chọn) Hướng dẫn cài đặt và chạy mã nguồn của riêng nhóm
├── docs/                  # Tài liệu phân tích, thiết kế, báo cáo đồ án
│   └── baocao.pdf
└── src/                   # Mã nguồn của dự án
    ├── backend/
    └── frontend/
```

---

## 4. Hướng Dẫn Cài Đặt Và Thực Thi Mã Nguồn

### 4.1. Môi trường yêu cầu
- Hệ điều hành: Windows 10/11 (Docker Desktop, WSL2), Ubuntu 22.04 hoặc macOS có Docker
- Nền tảng thực thi: Docker Engine và Docker Compose v2; RAM trống khoảng 8 GB. Mọi thành phần chạy trong container:
  Python 3.12 (ETL, crawler, cổng quản trị FastAPI), Python 3.11 (API AI FastAPI), Node.js 22 (build giao diện React),
  EspoCRM 9.0 (CRM), Apache Superset 6.1 (BI), Label Studio 1.23 (gán nhãn)
- Cơ sở dữ liệu: PostgreSQL 16 + PostGIS 3.4 + pgcrypto (kho `raw`, `dw`, `ops`); MariaDB 11.4 (riêng cho EspoCRM)
- Tùy chọn: khóa Gemini API bản miễn phí (`GEMINI_API_KEY`); để trống thì các bước gọi Gemini tự bỏ qua

### 4.2. Các bước cài đặt và khởi chạy
Không cần cài gói phụ thuộc trên máy: Docker tự build. Không cần file gửi riêng: lần khởi tạo đầu hệ thống tự thu thập
toàn bộ dữ liệu thô (cần mạng); mất mạng hoặc nguồn lỗi thì dùng kho ẩn danh dự phòng
(`src/database/fallback/dw_snapshot.sql.gz`).

1. Bước 1: Thiết lập cấu hình môi trường, chạy trong thư mục `nhom04-65httt`:
   `Copy-Item .env.example .env` (Linux/macOS: `cp .env.example .env`). Để nguyên giá trị mẫu vẫn chạy được.
2. Bước 2: Build và khởi chạy toàn bộ hệ thống: `docker compose up -d --build`
   (lần đầu mất vài phút; EspoCRM cần thêm 1–2 phút để tự cài).
3. Bước 3: Mở <http://localhost:8090>, đăng nhập bằng `ESPOCRM_ADMIN_USERNAME` / `ESPOCRM_ADMIN_PASSWORD` trong `.env`,
   vào **Vận hành → Khởi tạo hệ thống → Chạy** (lần đầu khoảng 15–20 phút): tạo tài khoản demo, 4 dashboard Superset,
   thu thập toàn bộ dữ liệu thô, chạy ETL + AI, tạo lead trong EspoCRM.
4. Bước 4: Dùng hệ thống trong cổng 8090: **Quản lý lead** (EspoCRM), **Báo cáo** (4 dashboard Superset),
   **Phân tích AI** (bóc tách tin, chấm Owner Score). Chi tiết và các địa chỉ khác: [README.md](README.md).
