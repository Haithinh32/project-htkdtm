# BÁO CÁO TỔNG KẾT PHÂN HỆ AI – PHASE 4

**Dự án:** Hệ thống thông minh thu thập dữ liệu đa nguồn và tự động hóa CRM quản lý chủ nhà cho thuê.

**Nhóm:** 04 – 65HTTT

**Người thực hiện:** Nguyễn Văn Hiếu

**Ngày cập nhật:** 16/12/2026

## 1. Phạm vi thực hiện

Phân hệ AI được phát triển nhằm hỗ trợ bóc tách thông tin bất động sản, bổ sung các trường dữ liệu còn thiếu, phân loại người đăng và cung cấp Owner Score cho pipeline ETL, Data Warehouse và CRM.

Các thành phần đã xây dựng:

- Regex Extraction.
- Underthesea NLP.
- Gemini Mock và Evidence Validation.
- Extraction Evaluation Pipeline.
- Owner Score Keyword Baseline.
- Feature Engineering.
- Label Studio và Targeted Sampling.
- Gold Dataset và Weak Label Pipeline.
- Logistic Regression Training Pipeline.
- Model Evaluation Pipeline.
- FastAPI Service.
- Docker Deployment.
- Backend Integration.
- PostgreSQL End-to-End Integration.

## 2. Kết quả kiểm thử tổng thể tại Commit 30

| Hạng mục | Kết quả | Thời gian |
|---|---|---:|
| Docker Build | PASS | 3,2 giây |
| Health API | PASS | |
| AI Unit Test | 389/389 PASS | 3,52 giây |
| Dependencies Check | PASS | |
| AIClient Unit Test | 5/5 PASS | 0,83 giây |
| HTTP Integration Smoke Test | 6/6 PASS | 0,6434 giây |
| PostgreSQL End-to-End | PASS | 0,4705 giây |

Tổng cộng: 394 Unit Test và 6 HTTP Smoke Test đều PASS, cùng một bài kiểm thử End-to-End thành công.

## 3. Dữ liệu Owner Score

### 3.1. Tập Gold V4 (Commit 31)

Nhập lại 200 mẫu từ `annotations_hieu.json` theo `manifest.json` cho kết quả trùng khớp với `owner_gold.json` đã lưu. Mỗi mẫu có một lượt gán nhãn và không có dự đoán đính kèm trong bản xuất Label Studio. Có 20 mẫu không đủ căn cứ nên được giữ ngoài tập Gold.

| Nhóm | Số nhãn hợp lệ |
|---|---:|
| Chính chủ | 58 |
| Môi giới | 50 |
| Pass phòng | 23 |
| Vận hành mini | 49 |
| **Tổng** | **180** |

Cả bốn nhóm đều đạt ngưỡng 20 nhãn của V4. Bộ mẫu được chọn theo nhóm dự đoán trước để tăng số ví dụ ở các lớp hiếm. Tỷ lệ các lớp trong bảng không đại diện cho toàn bộ người đăng trong kho. Khi đánh giá, cần chia theo `split_group` và dùng chung tập kiểm thử cho Logistic Regression và baseline.

Chạy thử `split_manual_rows` với seed 42 cho 143 mẫu huấn luyện và 37 mẫu kiểm thử, không có `split_group` trùng giữa hai tập. Tập kiểm thử gồm 12 chính chủ, 10 môi giới, 5 pass phòng và 10 vận hành mini. Với chỉ 5 mẫu pass phòng, một dự đoán sai làm recall của nhóm này giảm 20 điểm phần trăm.

### 3.2. Tập tham chiếu V1–V3

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng số người đăng trong DW | 4.675 |
| Bản ghi đủ điều kiện | 4.650 |
| Số mẫu đã gán nhãn | 274 |
| Gold Label hợp lệ | 40 |
| Chính chủ | 25 |
| Môi giới | 0 |
| Pass phòng | 9 |
| Vận hành mini | 6 |
| Không đủ căn cứ | 234 |
| Weak Label candidates | 240 |
| Manual/Weak group overlap | 0 |
| Manual/Weak poster overlap | 0 |

Quy trình gán nhãn sử dụng phương pháp AI-assisted annotation và người dùng xác nhận trên Label Studio. Chưa có tập kiểm thử được đánh giá độc lập.

## 4. Kết quả Keyword Baseline trên tập tham chiếu V1–V3

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng mẫu tham chiếu | 274 |
| Mẫu được phân loại | 30 |
| Mẫu từ chối phân loại | 244 |
| Mức độ đồng thuận toàn tập | 96,35% |
| Mức độ đồng thuận trên Gold | 75% |
| Độ phủ phân loại toàn tập | 10,95% |
| Macro F1-score | N/A |

Kết quả thực nghiệm được tái lập trên môi trường Windows và Docker.

Các chỉ số phản ánh mức độ đồng thuận với tập tham chiếu có AI hỗ trợ, không phải độ chính xác tổng quát của mô hình.

## 5. Kết quả End-to-End Integration

- Hai bản ghi RAW giả lập được nạp thành công.
- AI bổ sung dữ liệu cho hai tin đăng.
- Một người đăng được phân loại.
- Một người đăng được từ chối phân loại do thiếu căn cứ.
- Owner Score: 90.
- Metadata DW: keyword_baseline.
- Model version: owner_score_baseline@0.1.
- Lượt ETL thứ hai không nạp lại dữ liệu.
- AI failures: 0.
- Rollback verified: true.
- Persistent test rows: 0.

Bài kiểm thử sử dụng PostgreSQL độc lập và dữ liệu giả lập. Connection context của ETL được thay thế để giữ các thao tác trong một giao dịch kiểm thử.

Không sử dụng database vận hành chính.

## 6. Trạng thái triển khai tại Commit 30

- AI Service: FastAPI.
- Docker image: htkdtm-ai:local.
- API version: 0.1.0.
- Extraction mode: M3_verified_local.
- Score mode: baseline.
- Model name: owner_score_baseline.
- Model version: 0.1.
- Trained model loaded: false.
- Gemini enabled: false.

## 7. Hạn chế và công việc còn lại

Tại lần kiểm tra Commit 28, RAW listing và RAW poster đều không có bản ghi. Việc thiếu mô tả tin đăng hạn chế khả năng xác minh nhãn người đăng.

V4 đã bổ sung mô tả từ RAW và 50 nhãn môi giới. Mỗi mẫu chỉ có một lượt gán nhãn nên chưa đo được mức độ đồng thuận giữa những người gán nhãn.

Các công việc còn lại:

- Kiểm chứng độc lập dữ liệu đánh giá.
- Huấn luyện LR1, LR1B và LR2 trên dữ liệu thực tế.
- Đánh giá và so sánh mô hình trên tập kiểm thử độc lập.
- Triển khai Logistic Regression nếu đáp ứng yêu cầu.
- Tích hợp Gemini và Instructor thực tế nếu đủ điều kiện.
- Đánh giá hiệu năng dưới tải vận hành.

Không sử dụng Weak Label thay thế Gold Label chưa được xác minh.

## 8. Kết luận

Phân hệ AI đã hoàn thành các thành phần kỹ thuật, API, quy trình chuẩn bị dữ liệu và kiểm thử tích hợp trong phạm vi dữ liệu hiện có.

Toàn bộ 400 Unit Test và HTTP Smoke Test đã thành công. Kiểm thử PostgreSQL End-to-End đạt yêu cầu.

Hệ thống tại Commit 30 sử dụng Keyword Baseline. Tập Gold V4 đã đủ số nhãn để thử huấn luyện Logistic Regression bốn lớp. Chưa có kết quả so sánh hai mô hình trên tập kiểm thử V4.

Phân hệ AI sẵn sàng bàn giao cho nhóm để tích hợp và tiếp tục phát triển, không đồng nghĩa với việc đã hoàn thành toàn bộ mục tiêu huấn luyện và đánh giá mô hình.
