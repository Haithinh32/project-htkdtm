# Phase 4 – Mô hình AI

| | |
|---|---|
| **Phụ trách** | Nguyễn Văn Hiếu (dự kiến; cả nhóm cùng gán nhãn) |
| **Thời gian** | Tuần 1 (gán nhãn) – Tuần 2 (mô hình, API) |
| **Phụ thuộc** | Phase 2 (dữ liệu thô, mẫu gán nhãn) |
| **Mục trong đề cương** | 9 (mô hình học máy) |

## Mục tiêu
Hai mô hình đóng gói thành API cho ETL gọi: bóc tách thông tin tin đăng và Owner Score phân loại người đăng.

## Mô hình 1 – Bóc tách thông tin tin đăng
Trích xuất tên chủ nhà, SĐT, giá, diện tích, địa chỉ, loại hình, số phòng từ văn bản tự do.

Phân tầng:
1. Chuẩn hóa viết tắt + regex cho SĐT, giá, diện tích.
2. `underthesea` tách từ, nhận diện tên và địa chỉ.
3. Gemini API (bản miễn phí) trả JSON theo schema qua thư viện `instructor`, **chỉ gọi cho tin còn thiếu trường**. SĐT và tên được che trước khi gửi.
4. Kiểm tra cuối: mọi giá trị trích ra phải xuất hiện trong văn bản gốc, chống LLM bịa thông tin.

Đánh giá: F1 từng trường trên tập gán tay; tỉ lệ tin phải gọi Gemini.

## Mô hình 2 – Owner Score
Phân loại mỗi người đăng vào 4 nhóm: chính chủ, môi giới, pass phòng/ở ghép, vận hành chung cư mini. Trả về điểm chính chủ 0–100 và lý do.

- **Dữ liệu:** khoảng 200 tin do cả nhóm gán nhãn (Label Studio); cờ `company_ad` của Chợ Tốt làm nhãn yếu.
- **Đặc trưng hành vi:** số tin của cùng SĐT/tài khoản, số khu vực, số loại hình, số tin đang đăng trên Chợ Tốt.
- **Đặc trưng nội dung:** từ khóa ("miễn trung gian", "phí môi giới", "nhận ký gửi", "pass", "ở ghép"), độ giống văn bản giữa các tin.
- **Phương pháp:** Logistic Regression (scikit-learn), so với baseline chỉ dùng từ khóa.
- **Đánh giá:** precision, recall, F1 theo từng nhóm; chia train/test theo người đăng để một người không nằm ở cả hai tập.

## API (FastAPI)
| Endpoint | Đầu vào | Đầu ra |
|---|---|---|
| `POST /extract` | văn bản tin đăng | các trường trích xuất (JSON) |
| `POST /score` | đặc trưng người đăng | nhóm dự đoán, điểm 0–100, lý do |

Kết quả do ETL ghi vào `dw.fact_owner_score` và `dw.dim_poster`; phiên bản mô hình ghi vào `dw.dim_model`.

## Sản phẩm bàn giao
- Tập dữ liệu có nhãn (xuất từ Label Studio)
- Mã huấn luyện, file mô hình, bảng kết quả đánh giá so với baseline
- Service FastAPI trong Docker Compose

## Tiêu chí hoàn thành
- Owner Score tốt hơn baseline từ khóa trên tập test.
- API chạy trong Docker Compose, ETL gọi được.
- Không gửi SĐT hoặc tên dạng rõ sang Gemini.

## Rủi ro (mục 17 đề cương)
| Rủi ro | Mức | Phương án dự phòng |
|---|---|---|
| Gemini hết hạn mức miễn phí | Trung bình | Xếp hàng tin chờ sang ngày sau; chuyển model Flash-Lite; tầng regex và underthesea vẫn chạy |
| Ít nhãn, Owner Score chưa tốt | Trung bình | Giữ mô hình đơn giản; dùng cờ `company_ad` làm nhãn yếu; báo cáo kết quả so với baseline |
