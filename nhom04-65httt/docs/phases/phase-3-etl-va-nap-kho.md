# Phase 3 – ETL và nạp kho dữ liệu

| | |
|---|---|
| **Phụ trách** | Ngô Hải Thịnh |
| **Thời gian** | Tuần 2 |
| **Phụ thuộc** | Phase 1, Phase 2; API `/extract`, `/score` của phase 4 (có thể chạy tạm khi chưa có) |
| **Mục trong đề cương** | 7 (ETL), 8.3 (OLAP) |

## Mục tiêu
Biến dữ liệu thô thành kho `dw` sạch, chuẩn hóa, gộp theo chủ nhà, nạp tăng dần và chạy lại được.

## Công việc

### Làm sạch
- Loại tin trùng theo (nguồn, mã tin); bỏ tin thiếu giá hoặc ngoài Hà Nội.
- Bỏ thẻ HTML, ký tự đặc biệt; chuẩn hóa Unicode tiếng Việt.

### Chuẩn hóa
- Giá về VNĐ/tháng ("7tr5" → 7.500.000); diện tích về m²; tính giá/m².
- Diện tích lấy thêm từ mô tả bằng regex (Phongtro123 thiếu ở khoảng một nửa số tin).
- Loại hình về 4 nhóm: nhà nguyên căn, chung cư, căn hộ mini/dịch vụ, phòng trọ.
- Địa chỉ cũ → phường mới bằng `vietnamadminunits`; giữ cả quận cũ để drill-down.

### Số điện thoại
- Chuẩn hóa bằng `phonenumbers`.
- Lưu bản mã hóa `pgp_sym_encrypt` vào `ops.contact`.
- Kho `dw` chỉ lưu bản băm SHA-256 có salt (`dim_poster.phone_hash`).

### Làm giàu
- Gọi `/extract` cho tin còn thiếu trường; gọi `/score` để chấm Owner Score.
- Gộp tin cùng bản băm SĐT hoặc cùng ID người đăng Chợ Tốt thành một chủ nhà (`owner_cluster_id`).
- Tính đặc trưng hành vi: số tin, số khu vực, số loại hình của mỗi người đăng.
- Cờ bất thường: giá thấp hơn nhiều so với trung vị cùng phường và loại hình; diện tích phi lý.
- Tin biến mất khỏi nguồn → `is_active = FALSE`, tính `days_visible`.

### Nạp
- Dim trước, Fact sau; upsert theo khóa tự nhiên.
- Nạp tăng dần theo mốc `ops.etl_watermark.last_raw_id`.
- Ghi `ops.quality_log`: tỉ lệ thiếu từng trường, số tin lỗi, theo nguồn và lượt chạy.

## Giao diện với phase khác
- **Phase 4 (AI):** ETL gọi `POST /extract` và `POST /score`; kết quả ghi vào `fact_owner_score`, `dim_poster.poster_group`.
- **Phase 5 (CRM):** view `ops.v_lead_candidates` trả về người đăng có điểm mới nhất là chính chủ và có SĐT.
- **Phase 6 (BI):** Superset đọc trực tiếp schema `dw`.

## Sản phẩm bàn giao
- `src/backend/etl/` (`clean.py`, `normalize.py`, `phone.py`, `address.py`, `owner_merge.py`, `quality.py`, `load.py`)
- Unit test cho chuẩn hóa giá, diện tích, SĐT
- Câu SQL mẫu cho các thao tác OLAP (roll-up, drill-down, slice, dice, pivot)

## Tiêu chí hoàn thành
- Chạy ETL hai lần liên tiếp: lần hai không làm tăng số dòng trong `dw`.
- Không có SĐT dạng rõ trong schema `dw`.
- `ops.quality_log` có dữ liệu cho mỗi lượt chạy.
- Trả lời được bằng SQL: tin chính chủ theo phường/tuần, giá trung vị theo phường × loại hình, tỉ lệ chính chủ theo nguồn.

## Rủi ro (mục 17 đề cương)
| Rủi ro | Mức | Phương án dự phòng |
|---|---|---|
| Phongtro123 thiếu diện tích ở nhiều tin | Trung bình | Lấy diện tích từ mô tả bằng regex hoặc Gemini |
