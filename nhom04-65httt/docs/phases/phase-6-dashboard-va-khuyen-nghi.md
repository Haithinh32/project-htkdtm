# Phase 6 – Dashboard BI và khuyến nghị hành động

| | |
|---|---|
| **Phụ trách** | Đặng Thành Lộc |
| **Thời gian** | Tuần 3 |
| **Phụ thuộc** | Phase 3 (kho `dw` có dữ liệu), Phase 5 (EspoCRM để nhúng) |
| **Mục trong đề cương** | 10 (dashboard), 11 (khuyến nghị) |

## Mục tiêu
Trực quan hóa thị trường cho thuê và hiệu quả môi giới bằng Apache Superset, nhúng vào EspoCRM, kèm khuyến nghị hằng tuần.

## Bộ KPI

| KPI | Định nghĩa |
|---|---|
| Số tin mới | Số tin thu thập trong kỳ, theo nguồn, phường, loại hình |
| Tỉ lệ chính chủ | Tin của người đăng chính chủ / tổng số tin trong kỳ |
| Giá thuê trung vị | Trung vị giá theo phường và loại hình (trung vị để tin mồi không làm lệch) |
| Giá thuê/m² trung vị | Trung vị của giá / diện tích |
| Số ngày hiển thị | Từ lúc đăng đến khi tin biến mất khỏi nguồn |
| Tỉ lệ chuyển đổi lead | Lead Đã ký gửi / lead đã liên hệ, theo môi giới |
| Độ chính xác Owner Score | Tỉ lệ dự đoán đúng trên lead đã xác minh |

## 4 dashboard
1. **Tổng quan thị trường:** thẻ KPI, tin mới theo ngày, tỉ lệ chính chủ theo nguồn.
2. **Nguồn cung theo khu vực:** bản đồ nhiệt theo phường, drill-down quận cũ → phường mới.
3. **Giá thuê:** trung vị theo phường × loại hình, phân bố giá, danh sách tin giá thấp bất thường.
4. **Lead và hiệu suất:** phễu trạng thái, chuyển đổi theo môi giới, độ chính xác Owner Score theo tuần.

Bộ lọc dùng chung: thời gian, phường, loại hình, nguồn, nhóm người đăng.

## Khuyến nghị hằng tuần (email + EspoCRM)
- Lead nên gọi trước: điểm chính chủ cao, tin đăng trong 48 giờ, giá hợp lý so với trung vị phường.
- Khu vực nên tập trung: phường có số tin chính chủ tăng mạnh so với tuần trước.
- Cảnh báo tin giá thấp bất thường (có thể là tin mồi).
- Cảnh báo lead ở trạng thái Mới quá lâu chưa liên hệ.

Báo cáo cuối kỳ: 3–5 insight về thị trường cho thuê Hà Nội có số liệu, mỗi insight kèm đề xuất hành động.

## Sản phẩm bàn giao
- Dashboard Superset xuất được (export ZIP/YAML); container Superset đã dựng ở phase 1
- Câu SQL dataset cho từng biểu đồ
- Script sinh khuyến nghị (`src/backend/recommend/`)

## Tiêu chí hoàn thành
- 4 dashboard có bộ lọc và drill-down, đọc trực tiếp schema `dw`.
- Dashboard hiển thị trong EspoCRM (hoặc tab riêng nếu không nhúng được).
- Email khuyến nghị gửi được với dữ liệu thật.

## Rủi ro (mục 17 đề cương)
| Rủi ro | Mức | Phương án dự phòng |
|---|---|---|
| Không nhúng được Superset vào EspoCRM | Thấp | Mở dashboard ở tab riêng, dùng tài khoản Superset theo vai trò |
