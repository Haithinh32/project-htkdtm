
# TÀI LIỆU BÀN GIAO PHÂN HỆ AI - PHASE 4

## 1. Thông tin chung

- Dự án: Hệ thống thông minh thu thập dữ liệu đa nguồn
  và tự động hóa CRM quản lý chủ nhà cho thuê.
- Nhóm: 04 - 65HTTT.
- Người phụ trách: Nguyễn Văn Hiếu.
- Nhánh phát triển: nhom04-65httt-hieu.
- API Version: 0.1.0.
- Công nghệ: Python 3.11, FastAPI, Underthesea,
  scikit-learn, PostgreSQL và Docker.

## 2. Phạm vi phân hệ AI

Phân hệ AI gồm hai chức năng chính:

1. Bóc tách thông tin từ văn bản tin đăng.
2. Phân loại người đăng và tính Owner Score.

Kết quả AI được chuyển về ETL thông qua HTTP API.
ETL chịu trách nhiệm ghi kết quả vào Data Warehouse.

## 3. Mô hình bóc tách thông tin

### 3.1. Phương pháp

- Chuẩn hóa văn bản và từ viết tắt.
- Regex bóc tách giá, diện tích, số phòng và loại hình.
- Underthesea nhận diện thực thể tên và địa chỉ.
- Bổ sung thông tin bằng bằng chứng cục bộ.
- Kiểm tra và chuẩn hóa kết quả theo hợp đồng API.

### 3.2. Cấu hình thực nghiệm

- M1_regex: phương pháp Regex.
- M2_regex_nlp: Regex kết hợp Underthesea.
- M3_verified_local: bổ sung kiểm chứng bằng chứng cục bộ.

Cấu hình phục vụ API hiện tại là M3_verified_local.

Gemini API thật chưa được kích hoạt.
Mock Gemini chỉ phục vụ kiểm thử kỹ thuật.

### 3.3. Đầu ra API

- price_vnd.
- area_m2.
- property_type.
- bedrooms.

Không tự tạo dữ liệu khi không đủ bằng chứng.
Các giá trị không xác định được trả về null.

## 4. Mô hình Owner Score

### 4.1. Các nhóm phân loại

- chinh_chu.
- moi_gioi.
- pass_phong.
- van_hanh_mini.

### 4.2. Phương pháp

- Keyword Baseline.
- Logistic Regression đa lớp.
- Đặc trưng hành vi.
- Đặc trưng nội dung.
- Độ tương đồng giữa các tiêu đề.
- Nhãn yếu từ company_ad của Chợ Tốt.

### 4.3. Các cấu hình mô hình

| Mô hình | Đặc trưng đầu vào | Dữ liệu huấn luyện |
|---|---:|---|
| Baseline | Quy tắc từ khóa | Không huấn luyện |
| LR1 | 24 | Nhãn thủ công |
| LR1B | 22 | Nhãn thủ công |
| LR2 | 22 | Nhãn thủ công và nhãn yếu |

### 4.4. Nguyên tắc huấn luyện

- Chia train/test theo cụm người đăng.
- Không để cùng cụm xuất hiện ở cả train và test.
- Nhãn yếu chỉ được sử dụng trong train.
- Loại bỏ đặc trưng không biến thiên.
- Chuẩn hóa đặc trưng bằng StandardScaler.
- Cân bằng trọng số giữa các lớp.
- Giới hạn ảnh hưởng của nhãn yếu.
- Lưu schema và phiên bản mô hình.

### 4.5. Chế độ triển khai hiện tại

Keyword Baseline 0.1.

Nếu không đủ căn cứ hoặc có tín hiệu mâu thuẫn,
API trả predicted_group và owner_score bằng null.

Điểm baseline là điểm quy ước,
không phải xác suất đã hiệu chuẩn.

Logistic Regression chỉ được kích hoạt sau khi
huấn luyện trên nhãn thực tế và lựa chọn mô hình.

## 5. Các API

| Phương thức | Endpoint | Chức năng |
|---|---|---|
| GET | /health | Kiểm tra trạng thái |
| POST | /extract | Bóc tách thông tin |
| POST | /score | Phân loại người đăng |
| GET | /docs | Swagger UI |
| GET | /openapi.json | OpenAPI Schema |

Hợp đồng chi tiết: docs/api-ai.md.

## 6. Hướng dẫn triển khai

Chạy từ thư mục nhom04-65httt:

    docker compose up -d --build --no-deps api
    docker compose ps api

API trên Windows host:

    http://127.0.0.1:8001

API trong mạng Docker Compose:

    http://api:8000

Swagger UI:

    http://127.0.0.1:8001/docs

Đối với ETL chạy trên Windows, cấu hình .env:

    AI_API_PORT=8001
    AI_API_URL=http://127.0.0.1:8001

Để vô hiệu hóa AI:

    AI_API_URL=

Không đưa file .env lên GitHub.

## 7. Hướng dẫn kiểm thử

### 7.1. Kiểm thử AI

    docker run --rm --network none htkdtm-ai:local python -m pytest tests -q -p no:cacheprovider

### 7.2. Kiểm thử HTTP Integration

Chạy từ src/backend bằng môi trường Python 3.11:

    .\.venv\Scripts\python.exe -m etl.ai_smoke

### 7.3. Kiểm thử End-to-End

Sử dụng PostgreSQL riêng:

- Container: htkdtm-ai-e2e-db.
- Database: htkdtm_ai_e2e.
- User: ai_e2e.
- Host: 127.0.0.1.
- Port: 55432.
- Password: biến môi trường AI_E2E_PASSWORD.

Khởi tạo bằng các file SQL 01-05.
Không nạp DW snapshot vào database thử nghiệm.

    .\.venv\Scripts\python.exe -m etl.ai_e2e

Chương trình gọi ETL và AI Service thật,
thực thi SQL trên PostgreSQL thử nghiệm,
sau đó rollback dữ liệu kiểm thử.

## 8. Quyền riêng tư và bảo vệ dữ liệu

- Che số điện thoại trước khi gửi dữ liệu đến AI.
- Không trả tên hoặc số điện thoại ngoài hợp đồng API.
- Không đưa dữ liệu gán nhãn cá nhân lên GitHub.
- Không đưa .env hoặc API key lên GitHub.
- Không đưa mô hình thử nghiệm lên GitHub.
- Chỉ tải file Joblib từ nguồn tin cậy.
- AI Service không ghi trực tiếp vào PostgreSQL.
- Không gửi dữ liệu đến Gemini ở cấu hình hiện tại.

## 9. Kết quả thực nghiệm đã ghi nhận

### 9.1. Owner Score Baseline trên DW

- 4.675 danh tính người đăng.
- 4.650 bản ghi đủ điều kiện đánh giá độ bao phủ.
- 753 bản ghi được phân loại.
- Độ bao phủ: 16,19%.

Đây là độ bao phủ phân loại,
không phải Accuracy trên dữ liệu gán nhãn.

### 9.2. Dataset Owner Score

- 200 mẫu dành cho gán nhãn thủ công.
- 277 ứng viên nhãn yếu.
- 24 đặc trưng đầu vào.
- 22 đặc trưng khi loại company_ad
  và chỉ báo thiếu company_ad.

### 9.3. Thử nghiệm mô hình giả lập

- 48 mẫu giả lập.
- 36 mẫu train.
- 12 mẫu test.
- 8 mẫu nhãn yếu giả lập.
- 4 mô hình được đánh giá.
- 5 phép so sánh mô hình.
- Accuracy và Macro F1 trên demo: 100%.

Kết quả giả lập chỉ xác nhận pipeline kỹ thuật.
Không chứng minh chất lượng mô hình trên dữ liệu thật.

### 9.4. Kết quả kiểm thử tích hợp cuối cùng

Cập nhật theo log thực tế của commit 22 và commit 23.

## 10. Công việc còn phụ thuộc

- Hoàn thành gán nhãn thủ công.
- Kiểm tra chất lượng và phân bố nhãn.
- Huấn luyện Logistic Regression thực tế.
- Đánh giá Precision, Recall và F1 trên tập test thật.
- So sánh hiệu quả với Baseline.
- Kiểm chứng ảnh hưởng của nhãn yếu.
- Lựa chọn mô hình và ngưỡng bằng validation độc lập.
- Tích hợp Gemini thật nếu đáp ứng điều kiện sử dụng
  và yêu cầu bảo vệ dữ liệu.
- Đánh giá hiệu năng dưới tải thực tế.

## 11. Kết luận

Phân hệ AI đã được thiết kế thành các module độc lập
và đóng gói dưới dạng FastAPI Service.

Kiến trúc hỗ trợ tích hợp với ETL và Data Warehouse,
đồng thời cho phép thay thế Keyword Baseline bằng
Logistic Regression mà không thay đổi hợp đồng API.

Mức độ hoàn thành kiểm thử được xác nhận theo log
thực nghiệm, không đồng nhất với việc hoàn thành
toàn bộ mục tiêu đánh giá mô hình trên dữ liệu thật.
