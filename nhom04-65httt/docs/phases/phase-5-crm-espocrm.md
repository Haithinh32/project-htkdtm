# Phase 5 – Website quản lý lead (EspoCRM)

| | |
|---|---|
| **Phụ trách** | Đặng Thành Lộc |
| **Thời gian** | Tuần 2 |
| **Phụ thuộc** | Phase 1 (Docker Compose), Phase 3 (`ops.v_lead_candidates`) |
| **Mục trong đề cương** | 12.1, 12.2 |

## Mục tiêu
EspoCRM là website chính của hệ thống: môi giới đăng nhập, nhận lead chủ nhà đã gộp trùng, chăm sóc và cập nhật trạng thái.

## Công việc
- Dùng container EspoCRM đã dựng ở phase 1 (CSDL riêng, tách khỏi kho `dw`).
- Cấu hình trường lead: phường, loại hình, điểm chính chủ, lý do Owner Score, các tin đăng đã gộp.
- Trạng thái lead: Mới → Đang liên hệ → Xác minh chính chủ / Loại (môi giới) → Đã ký gửi → Đã cho thuê.
- Tạo/cập nhật lead qua REST API từ `ops.v_lead_candidates` (giải mã SĐT bằng `pgp_sym_decrypt` với `PHONE_ENC_KEY`).
- SĐT chỉ hiện đầy đủ khi bấm "Liên hệ"; mỗi lần xem ghi vào `ops.phone_view_log`.
- Đồng bộ ngược trạng thái lead về `dw.fact_lead_activity` hằng ngày (kèm `dim_broker`).
- Khi môi giới xác minh, ghi nhóm thật vào `fact_owner_score.true_group` để đo độ chính xác mô hình.

## Phân quyền

| Vai trò | Quyền |
|---|---|
| Môi giới | Xem và chăm sóc lead được giao; xem dashboard thị trường và giá |
| Trưởng nhóm môi giới | Toàn bộ lead của nhóm; giao lead; xem dashboard hiệu suất |
| Quản trị viên | Quản lý người dùng, nguồn thu thập, lịch chạy; xem nhật ký chất lượng; xóa dữ liệu theo yêu cầu |

## Sản phẩm bàn giao
- Cấu hình EspoCRM xuất được để dựng lại
- Script đẩy lead và đồng bộ trạng thái (`src/backend/crm/`)
- Tài khoản mẫu cho 3 vai trò để demo

## Tiêu chí hoàn thành
- Lead mới xuất hiện trong EspoCRM sau một lượt ETL, không bị trùng khi chạy lại.
- Mỗi vai trò chỉ thấy đúng phần dữ liệu được phép.
- Đổi trạng thái lead → ngày hôm sau có dòng tương ứng trong `fact_lead_activity`.
