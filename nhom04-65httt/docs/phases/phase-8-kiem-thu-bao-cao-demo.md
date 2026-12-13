# Phase 8 – Tích hợp, kiểm thử, báo cáo và demo

| | |
|---|---|
| **Phụ trách** | Cả nhóm |
| **Thời gian** | Tuần 3 |
| **Phụ thuộc** | Phase 1–7 |
| **Mục trong đề cương** | 14, 16, 18 |

## Mục tiêu
Hệ thống chạy trọn vẹn bằng một lệnh Docker Compose, có báo cáo, slide, video demo và PR nộp bài đúng quy định repo.

## Kiểm thử
- **End-to-end:** máy sạch → `docker compose up -d` → crawl → ETL → lead xuất hiện trong EspoCRM → dashboard có số liệu.
- **Vai trò:** đăng nhập 3 vai trò, kiểm tra quyền xem.
- **Đóng vai môi giới:** thành viên xác minh một số lead, kiểm tra độ chính xác Owner Score cập nhật trên dashboard.
- **Dữ liệu cá nhân:** không có SĐT rõ trong `dw`, log xem số hoạt động, job xóa hoạt động.

## Báo cáo cuối kỳ (theo tiêu chí chấm)

| Tiêu chí | Nội dung | Phase |
|---|---|---|
| a. Pipeline | Nguồn, ETL, kho | 2, 3 |
| b. Star Schema và OLAP | Sơ đồ, grain, ví dụ roll-up/drill-down/slice/dice/pivot | 1, 3 |
| c. Dashboard Superset | KPI, 4 dashboard | 6 |
| d. Mô hình học máy | Dữ liệu nhãn, baseline, chỉ số đánh giá | 4 |
| e. Khuyến nghị hành động | Khuyến nghị tuần, 3–5 insight | 6 |
| f. Website có phân quyền | EspoCRM, 3 vai trò | 5 |
| g. Tự động hóa | APScheduler, email | 7 |
| h. Hồ sơ và triển khai | Đề cương, kế hoạch, phân công, GitHub, Docker Compose | 8 |

## Sản phẩm bàn giao
- `docs/` báo cáo cuối kỳ (DOCX/PDF), slide, link video demo
- `danhsachnhom.md` cập nhật nhiệm vụ, tỷ lệ đóng góp, email, hướng dẫn chạy
- Pull Request `[Nộp bài] nhom04-65httt - <Tên đề tài>` vào `main` của repo gốc

## Tiêu chí hoàn thành
- Mọi file trong PR đều nằm trong `nhom04-65httt/`.
- Không commit `.env`, `node_modules/`, `venv/`, dữ liệu thật, file nén lớn.
- Thành viên khác clone về chạy được theo hướng dẫn.
