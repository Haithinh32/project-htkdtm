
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


Gemini API thật và thư viện Instructor chưa được
tích hợp vào pipeline vận hành.

Phiên bản hiện tại sử dụng Pydantic để kiểm tra schema,
Mock API để kiểm thử phản hồi và Evidence Validation
để kiểm chứng giá trị bằng bằng chứng cục bộ.

Mock Gemini chỉ phục vụ kiểm thử kỹ thuật.
M3_verified_local không thực hiện cuộc gọi Gemini thật.

Đây là phương án triển khai cục bộ nhằm duy trì khả năng
hoạt động độc lập của hệ thống và hạn chế dữ liệu gửi
đến dịch vụ bên ngoài.

Hạng mục tích hợp Gemini và Instructor theo đề cương
vẫn chưa hoàn thành.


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


### 4.6. Quy ước metadata mô hình trong Data Warehouse

Sau đợt kiểm tra tích hợp ngày 14/12/2026,
ETL thực hiện ánh xạ tên mô hình theo đề cương.

| Tên mô hình API | Tên mô hình DW | Phiên bản DW |
|---|---|---|
| owner_score_baseline | keyword_baseline | owner_score_baseline@0.1 |
| owner_score_logistic | owner_score | owner_score_logistic@version |

Tên và phiên bản API được giữ nguyên.

Hàm dw_model() trong etl/ai_client.py chịu trách nhiệm
chuyển đổi metadata khi ghi vào dw.dim_model.

View ops.v_lead_candidates ưu tiên mô hình chính
owner_score. Người đăng chưa được mô hình chính chấm
thì sử dụng kết quả keyword_baseline nếu có.

Quy ước mới đã được kiểm chứng đối với Baseline
trong smoke test và PostgreSQL End-to-End.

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

Sử dụng PostgreSQL thử nghiệm độc lập:

- Container: `htkdtm-ai-e2e-db`.
- Database: `htkdtm_ai_e2e`.
- User: `ai_e2e`.
- Host: `127.0.0.1`.
- Port: `55432`.
- Password: biến môi trường `AI_E2E_PASSWORD`.
- Dữ liệu lưu tạm thời bằng tmpfs.

Khởi tạo cơ sở dữ liệu thử nghiệm bằng các file SQL:

- `01_schemas.sql`
- `02_raw.sql`
- `03_dw_dims.sql`
- `04_dw_facts.sql`
- `05_ops.sql`
- `06_crm.sql`
- `07_bi_views.sql`

Không nạp DW snapshot vào database thử nghiệm.

Không sử dụng PostgreSQL chính hoặc volume chứa
dữ liệu thực tế để chạy kiểm thử.

Sau khi PostgreSQL thử nghiệm và AI Service sẵn sàng,
chạy lệnh từ thư mục `src/backend`:

    .\.venv\Scripts\python.exe -m etl.ai_e2e

Chương trình thực hiện:

- Khởi tạo dữ liệu RAW giả lập.
- Gọi pipeline ETL và AI Service thật.
- Thực thi SQL trên PostgreSQL thử nghiệm.
- Kiểm tra kết quả bóc tách thông tin.
- Kiểm tra kết quả Owner Score.
- Kiểm tra metadata mô hình theo quy ước mới.
- Kiểm tra Watermark và Quality Log.
- Kiểm tra cơ chế nạp dữ liệu tăng dần.
- Kiểm tra không phát sinh bản ghi trùng.
- Rollback giao dịch chứa dữ liệu kiểm thử.
- Xác nhận rollback bằng kết nối độc lập.

Trong quá trình kiểm thử, connection context của ETL
được thay thế để giữ các thao tác trong một giao dịch.
Do đó, bài kiểm thử không kiểm chứng cơ chế commit
giao dịch trên cơ sở dữ liệu vận hành chính.

Kết quả kiểm thử ngày 14/12/2026:

| Chỉ tiêu | Kết quả |
|---|---|
| Trạng thái E2E | PASS |
| Tin được nạp | 2 |
| Tin được AI bổ sung | 2 |
| Người đăng được phân loại | 1 |
| Lỗi AI | 0 |
| DW Model Name | keyword_baseline |
| DW Model Version | owner_score_baseline@0.1 |
| Rollback Verified | True |
| Persistent Test Rows | 0 |
| Thời gian thực thi | 0,4659 giây |

Sau khi hoàn thành kiểm thử, dừng container và
xóa biến môi trường chứa mật khẩu thử nghiệm:

    docker stop htkdtm-ai-e2e-db
    Remove-Item Env:AI_E2E_PASSWORD

Không sử dụng lệnh docker compose down -v.

Kết quả E2E xác nhận khả năng tích hợp kỹ thuật
giữa AI Service, ETL và PostgreSQL trên dữ liệu
giả lập, không đại diện cho độ chính xác của
mô hình trên dữ liệu gán nhãn thực tế.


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

Kết quả xác nhận ngày 14/12/2026,
sau khi đồng bộ bản sửa lỗi tích hợp của nhóm trưởng.

| Hạng mục | Kết quả |
|---|---|
| Docker Compose AI Service | Hoạt động |
| GET /health | PASS |
| AIClient Unit Test | 5/5 PASS |
| HTTP Integration Smoke Test | 6/6 PASS |
| PostgreSQL End-to-End | PASS |
| Live API Failures | 0 |
| Rollback Verified | True |
| Persistent Test Rows | 0 |

Thời gian kiểm thử:

- AIClient: 0,72 giây.
- HTTP Integration: 0,2848 giây.
- PostgreSQL End-to-End: 0,4659 giây.

Kết quả E2E:

- Tạo 2 bản ghi RAW giả lập.
- AI bổ sung giá thuê cho cả 2 bản ghi.
- ETL nạp thành công 2 tin đăng.
- Phân loại 1 người đăng là chính chủ.
- Từ chối phân loại 1 người đăng do thiếu căn cứ.
- Owner Score của người được phân loại: 90.
- Metadata DW: keyword_baseline.
- Model Version: owner_score_baseline@0.1.
- Lượt ETL thứ hai không nạp lại tin cũ.
- Không phát sinh bản ghi Owner Score trùng.
- Rollback toàn bộ dữ liệu kiểm thử thành công.

Các kết quả xác nhận tính tương thích kỹ thuật giữa
AI, ETL và PostgreSQL trên môi trường thử nghiệm.

Không sử dụng các kết quả này để khẳng định độ chính
xác của Logistic Regression trên dữ liệu thực tế.

Xem kết quả chi tiết tại docs/tien-do.md, mục 4.5.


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

### Kết quả Owner Score Labeling – Commit 26

Quy trình Label Studio → JSON Export → Gold Import → Training Readiness đã được thực thi thành công.

- Manifest samples: 200.
- Imported tasks: 200.
- Accepted labels: 34.
- Abstained: 166.
- Weak candidates: 277.
- Ready for pilot training: false.
- Ready for LR2: false.
- Models trained: 0.

Dữ liệu Gold được tạo theo phương pháp AI-assisted annotation, chưa phải tập kiểm thử được gán nhãn độc lập.

Hệ thống tiếp tục sử dụng Owner Score Keyword Baseline. Chưa triển khai Logistic Regression vào API do chưa đủ dữ liệu huấn luyện.

Toàn bộ dataset, manifest, annotation và model artifact được lưu tại môi trường local, không commit lên repository.

### Commit 27 – Owner Score Dataset V3

Bổ sung công cụ supplement_owner_dataset.py và bộ kiểm thử test_supplement_owner_dataset.py.

Kết quả thực nghiệm:

- Reserved manual groups: 274.
- Accepted labels: 40.
- Abstained: 234.
- Weak candidates: 240.
- Manual group overlap: 0.
- Manual poster overlap: 0.
- Unit tests: 10/10 PASS.
- Ready for pilot training: false.
- Ready for LR2: false.
- Models trained: 0.

Cần bổ sung tối thiểu 5 nhãn môi giới để đạt ngưỡng kỹ thuật huấn luyện thử nghiệm. Ngưỡng này không bảo đảm chất lượng mô hình.

Owner Score API tiếp tục sử dụng Keyword Baseline. Chưa thay đổi API contract, ETL hoặc cấu hình triển khai mô hình.

Dataset V3 được lưu tại LOCALAPPDATA/htkdtm-ai/owner_score_v3. Không commit dữ liệu thực tế, manifest, annotation hoặc model artifact lên repository.

### Commit 28 – Evidence Availability Audit

Bổ sung công cụ audit_owner_evidence.py để kiểm tra khả năng liên kết dữ liệu mô tả giữa RAW và DW.

Kết quả:

- Audit status: raw_empty.
- RAW listing: 0.
- RAW poster: 0.
- DW listing: 9.630.
- DW poster: 4.675.
- Gold Label: 40.
- Weak candidates: 240.
- Matched description groups: 0.
- Models trained: 0.
- Database writes: 0.
- External requests: 0.

Điểm nghẽn hiện tại là thiếu dữ liệu nguồn phục vụ xác minh nhãn môi giới.

Không thay đổi API contract, không triển khai model chưa được huấn luyện và không ghi nhận kết quả Accuracy, Precision, Recall hoặc F1-score khi chưa thực hiện đánh giá trên dữ liệu thực tế.

### Commit 29 – Keyword Baseline Evaluation

Bổ sung evaluate_owner_review.py và test_evaluate_owner_review.py.

Kết quả thực nghiệm:

- Model: owner_score_baseline.
- Version: 0.1.
- Reviewed samples: 274.
- Accepted reference samples: 40.
- Abstained reference samples: 234.
- Overall reference agreement: 96,35%.
- Accepted reference agreement: 75%.
- Classification coverage: 10,95%.
- Macro F1-score: N/A.
- Independent test set: false.
- Models trained: 0.
- Unit tests: 8/8 PASS.
- Regression tests: 27/27 PASS.

Keyword Baseline đang hoạt động theo cơ chế phân loại có từ chối dự đoán khi thiếu bằng chứng.

Chưa triển khai Logistic Regression do thiếu Gold Label lớp môi giới. Không thay đổi API contract, ETL hoặc database trong commit này.

Kết quả đánh giá chỉ phản ánh mức độ đồng thuận với tập tham chiếu có AI hỗ trợ.

## Commit 30 – Final Integration Verification

Ngày kiểm thử: 15/12/2026.

| Hạng mục | Kết quả |
|---|---|
| Docker AI Build | PASS |
| Health API | PASS |
| AI Unit Test | 389/389 PASS |
| AIClient Unit Test | 5/5 PASS |
| HTTP Smoke Test | 6/6 PASS |
| PostgreSQL End-to-End | PASS |
| Live API Failures | 0 |
| External Gemini Calls | 0 |
| Rollback Verified | True |
| Persistent Test Rows | 0 |

Dataset V3 được kiểm tra lại trên Docker với 274 nhóm, 40 Gold Label và 240 Weak Label.

Kết quả đánh giá Baseline được tái lập thành công: mức độ đồng thuận 96,35%, độ phủ phân loại 10,95%, đồng thuận trên Gold 75%.

API tiếp tục sử dụng owner_score_baseline phiên bản 0.1. Chưa tải Logistic Regression và chưa bật Gemini thật.

Container PostgreSQL thử nghiệm đã được dừng và biến môi trường AI_E2E_PASSWORD đã được xóa.

Báo cáo tổng kết chi tiết tại docs/ai-final-report.md.

Trạng thái bàn giao: hoàn thành kiểm thử tích hợp kỹ thuật trong phạm vi hiện tại; việc huấn luyện và đánh giá Logistic Regression thực tế vẫn phụ thuộc vào dữ liệu Gold đủ điều kiện.
## Bàn giao V4 sau Commit 36

API hiện chạy LR2. Các kết quả mới thay thế trạng thái triển khai ở Commit 30. Xem [báo cáo mục 9–12](ai-final-report.md) và [cấu hình API](api-ai.md).

### Dữ liệu riêng

Các đường dẫn dưới đây nằm trong `%LOCALAPPDATA%\htkdtm-ai` của tài khoản Windows chạy dự án. Giữ các tệp này ngoài Git.

- `owner_score_v4` chứa manifest, nhãn thủ công, 180 mẫu Gold và `weak_v4.json` gồm 262 nhãn yếu.
- `owner_model_v4` chứa LR1, LR1B, LR2, thông tin chia tập, báo cáo huấn luyện và `evaluation.json`.
- `extraction_review_v4.json` chứa 100 đoạn RAW trích từ V4. Trường `title` của định dạng cũ chứa toàn bộ đoạn cần đọc. Tệp `extraction_gold.json` cũ chỉ có tiêu đề và chưa được gán nhãn.

### Hoàn tất phần gán tay

Đã tạo bản sao riêng `extraction_labeled_v4.json` để gán nhãn. Trên máy mới, sao chép tệp review sang tên này nếu chưa có. Giữ nguyên sample_id, source và nội dung. Thay từng giá trị UNREVIEWED trong labels bằng giá thuê tháng tính theo đồng, diện tích m², mã loại hình, số phòng ngủ, tên người đăng và địa chỉ tương ứng. Dùng số cho giá, diện tích và phòng ngủ. Loại hình nhận một trong bốn mã `nha_nguyen_can`, `chung_cu`, `can_ho_mini`, `phong_tro`. Dùng JSON null khi không nêu, chuỗi "SKIP" nếu không thể đánh giá. Không chép nhãn từ DW hoặc dự đoán mô hình.

Chạy trong `src/ai` với môi trường đã cài requirements. Lệnh cuối chỉ dùng khi đã cấu hình GEMINI_API_KEY trong biến môi trường và muốn gọi dịch vụ thật. Chương trình chỉ chuyển các cụm bằng chứng được phép và chia tối đa 25 mẫu mỗi lô.

```powershell
$dir = "$env:LOCALAPPDATA\htkdtm-ai"
python audit_price_differences.py
python audit_extraction_v4.py --input "$dir/extraction_review_v4.json"
python evaluate_extraction.py evaluate --input "$dir/extraction_labeled_v4.json"
python evaluate_extraction.py evaluate --input "$dir/extraction_labeled_v4.json" --gemini
```

Để lấy lại mẫu từ manifest, thêm `--manifest "$dir/owner_score_v4/manifest.json"` vào lệnh audit_extraction_v4 và chỉ định đường dẫn mới cho `--input`. Công cụ từ chối ghi đè tệp đã có.

### Kiểm thử vận hành

Chạy `docker compose exec -T api python -m pytest -p no:cacheprovider -q tests` tại thư mục nhóm. Tại `src/backend`, chạy `python -m etl.ai_smoke --url http://127.0.0.1:8001` và `python -m pytest -q`. Một số bài tích hợp cần dịch vụ thử riêng.

- `etl.ai_e2e` dùng PostgreSQL cổng 55432, database `htkdtm_ai_e2e`, user `ai_e2e`, biến `AI_E2E_PASSWORD`, schema 01–06 không nạp snapshot.
- `tests/test_owner_crm_e2e.py` cần thêm EspoCRM 9.0 riêng tại 127.0.0.1 cổng 18080 với trường tùy chỉnh của nhóm, tài khoản admin và biến `AI_E2E_CRM_PASSWORD`. Kịch bản có tạo, cập nhật và dọn Lead thử.
- `tests/test_crm_bi.py` dùng `DW_TEST_DSN` trỏ tới kho thử khác có snapshot. Bộ kiểm thử này làm sạch các bảng thử nên chỉ dùng database riêng có chữ test trong tên.

## Đợt RAW mới và gán nhãn trực tiếp trong Label Studio

Đây là tập đánh giá mới thay cho các đoạn trích V4 trong hướng dẫn trước. Chỉ gán nhãn một lần trong Label Studio. Không cần điền lại tệp JSON cũ. Dữ liệu RAW của đợt này nằm riêng trong database `htkdtm_v4_raw_20261216` trên PostgreSQL cục bộ. Không đưa dữ liệu RAW, tác vụ, khóa hoặc nhãn cá nhân lên Git.

Mở dự án **Bóc tách RAW V4 - 100 tin** tại [Label Studio cục bộ](http://127.0.0.1:8091/). Chỉ đọc phần tiêu đề và mô tả trên màn hình. Không tra dữ liệu trong DW, không dùng dự đoán AI. Nhập giá theo tháng bằng số đồng không kèm dấu phân cách, diện tích theo m², số phòng ngủ bằng số nguyên, chọn loại hình rồi chép địa chỉ và tên người đăng nếu nêu rõ. Nhập `-` khi tin không đề cập, `SKIP` khi có nhiều giá trị mâu thuẫn hoặc không thể đánh giá. Lưu từng mẫu bằng Submit.

Sau khi đủ 100 mẫu, chạy từ thư mục nhóm trong PowerShell. Bộ xuất đối chiếu mã và nội dung với tệp tác vụ ban đầu, từ chối tác vụ thiếu trường, đã bị sửa, có dự đoán đính kèm hoặc có nhiều lượt gán. Tệp Gold cũ sẽ không bị ghi đè.

```powershell
$dir = "$env:LOCALAPPDATA/htkdtm-ai/extraction_raw_20261216"
$env:LABEL_STUDIO_TOKEN = docker compose exec -T label-studio printenv LABEL_STUDIO_USER_TOKEN
& ./src/ai/venv/Scripts/python.exe src/ai/label_extraction_raw.py export --dir $dir
if ($LASTEXITCODE -ne 0) { throw "Kiểm tra lại tiến độ hoặc dữ liệu đã gán" }
docker compose run --rm --no-deps -v "${dir}:/review:ro" api python evaluate_extraction.py evaluate --input /review/gold.json
```

Để đánh giá bổ sung với Gemini, cấu hình `GEMINI_API_KEY` trong `.env` cục bộ rồi chạy lại lệnh Docker cuối có thêm `--gemini`. Lệnh này có thể phát sinh phí và chỉ gửi các cụm bằng chứng được phép. Báo cáo ghi riêng số mẫu gửi đi và số lần gọi API. Không suy ra chỉ số từ dữ liệu chưa gán.

Để kiểm tra lại ETL trên dữ liệu đợt này, đặt `$env:POSTGRES_DB="htkdtm_v4_raw_20261216"` trong phiên PowerShell riêng ở `src/backend`, rồi chạy `.\.venv\Scripts\python.exe -m etl.audit_owner_leads`. Công cụ chỉ đọc và báo lỗi nếu thiếu điểm, lệch nhóm, có ứng viên không còn tin hoặc trùng cụm. Bản sửa view đã áp dụng cho database riêng. Cổng quản trị (admin, scheduler) tự áp lại `src/database/05_ops.sql` mỗi lần khởi động, nên database cũ nhận view mới sau `docker compose up -d --build admin`. Không xóa volume để cập nhật view.

## Thử nghiệm V5 ngày 17/12/2026

Giữ cấu hình API ở LR2 V4. Thư mục V5 chỉ dùng cho đánh giá ngoại tuyến. Không sao chép artifact V5 vào thư mục V4. Từ src/ai, dùng môi trường scikit-learn 1.9.1 và các thư mục tin cậy ngoài Git. Khi chạy lại, chọn tên thư mục đầu ra mới.

```powershell
$dir = "$env:LOCALAPPDATA/htkdtm-ai"
$inputs = @("--gold", "$dir/owner_score_v4", "--v4", "$dir/owner_model_v4", "--out", "$dir/owner_model_v5_repeat")
python train_owner_v5.py @inputs
python evaluate_owner_v5.py @inputs
python shadow_owner_v5.py --v4 "$dir/owner_model_v4" --out "$dir/owner_model_v5_repeat"
```

Chạy lệnh cuối với POSTGRES_DB trỏ tới database cần đối chiếu. Lệnh đọc người đăng có tiêu đề, chỉ in thống kê tổng hợp. Ba tệp đầu ra gồm cv.json, LR5.joblib và comparison.json. Mô hình chứa từ điển văn bản, cần giữ riêng như dữ liệu huấn luyện. Xem mục 14–15 của báo cáo AI để biết tiêu chí triển khai và giới hạn kết quả.

Đối với kiểm thử EspoCRM, biến AI_E2E_CRM_PORT cho phép chọn cổng của dịch vụ dùng riêng cho kiểm thử trên localhost. Lần chạy này dùng 28080 để tránh tác động tới hệ thống nhóm đang dùng cổng 18080.
