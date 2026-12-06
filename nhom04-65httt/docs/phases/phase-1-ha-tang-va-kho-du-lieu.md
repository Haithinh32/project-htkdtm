# Phase 1 – Hạ tầng và thiết kế kho dữ liệu

| | |
|---|---|
| **Phụ trách** | Ngô Hải Thịnh |
| **Thời gian** | Tuần 1 |
| **Phụ thuộc** | Không (phase nền móng) |
| **Mục trong đề cương** | 6 (kiến trúc), 8 (Star Schema) |

## Mục tiêu
Dựng môi trường chạy chung cho cả nhóm và thiết kế xong kho dữ liệu, để phase thu thập, AI và CRM/BI làm song song trên cùng một cơ sở dữ liệu.

## Kiến trúc 5 tầng
1. **Nguồn dữ liệu:** Phongtro123, Chợ Tốt (mở rộng: Phongtro.vn, Alonhadat, Facebook).
2. **Staging – schema `raw`:** dữ liệu thô nguyên trạng, kèm nguồn và thời điểm thu thập.
3. **ETL và AI:** làm sạch, chuẩn hóa, bóc tách, chấm Owner Score, gộp chủ nhà.
4. **Kho dữ liệu – schema `dw`:** Star Schema, nguồn duy nhất cho Superset và huấn luyện mô hình.
5. **Trình bày và vận hành:** EspoCRM, Superset nhúng trong EspoCRM, email.

Schema `ops` chứa dữ liệu vận hành: nhật ký lượt chạy, nhật ký chất lượng, số điện thoại mã hóa.

## Công việc
- `docker-compose.yml`: PostgreSQL 16 + PostGIS + pgcrypto. Các file SQL trong `src/database/` tự chạy ở lần khởi tạo đầu tiên.
- `.env.example`: mẫu cấu hình. File `.env` thật không commit.
- Tạo schema `raw`, `dw`, `ops`.
- Star Schema (galaxy): 3 bảng Fact dùng chung 8 bảng Dim.
- Có sẵn dữ liệu cho `dim_time` (2026–2027), `dim_property_type`, `dim_source`, `dim_lead_status`.
- Vẽ sơ đồ Star Schema cho báo cáo.
- Thêm container EspoCRM (CSDL riêng) và Apache Superset vào Docker Compose ngay tuần 1, theo mục 14 đề cương. Lộc kiểm tra đăng nhập được; cấu hình chi tiết làm ở phase 5, 6.

## Thiết kế kho

| Bảng Fact | 1 dòng = | Số đo chính |
|---|---|---|
| `fact_listing` | 1 tin đăng | giá, diện tích, giá/m², số phòng, số ảnh, số ngày hiển thị, cờ còn hiển thị, cờ bất thường |
| `fact_owner_score` | 1 người đăng × 1 lần chấm × 1 mô hình | điểm 0–100, nhóm dự đoán, nhóm thật, lý do |
| `fact_lead_activity` | 1 lead × 1 lần đổi trạng thái | số giờ ở trạng thái trước, cờ chuyển đổi |

Bảng Dim: `dim_time`, `dim_location`, `dim_property_type`, `dim_source`, `dim_poster`, `dim_broker`, `dim_lead_status`, `dim_model`.

## Sản phẩm bàn giao
- `docker-compose.yml`, `.env.example`
- `src/database/01_schemas.sql` … `05_ops.sql`
- Sơ đồ Star Schema: [`docs/star-schema.md`](../star-schema.md) (Mermaid, xuất PNG cho báo cáo)

## Tiêu chí hoàn thành
- `docker compose up -d` chạy được trên máy cả 3 thành viên, gồm PostgreSQL, EspoCRM và Superset.
- Mở được EspoCRM và Superset trên trình duyệt.
- Đủ 3 schema, 11 bảng trong `dw`, extension pgcrypto và PostGIS.
- Kho `dw` không có cột nào chứa số điện thoại dạng rõ.

## Cách chạy
```powershell
Copy-Item .env.example .env      # sửa mật khẩu, khóa trong .env
docker compose up -d
docker exec -it htkdtm-postgres psql -U htkdtm -d htkdtm
```
Đổi mật khẩu sau khi đã khởi tạo thì phải tạo lại volume: `docker compose down -v` (xóa toàn bộ dữ liệu).
