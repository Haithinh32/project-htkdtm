# BÁO CÁO TỔNG KẾT PHÂN HỆ AI – PHASE 4

**Dự án:** Hệ thống thông minh thu thập dữ liệu đa nguồn và tự động hóa CRM quản lý chủ nhà cho thuê.

**Nhóm:** 04 – 65HTTT

**Người thực hiện:** Nguyễn Văn Hiếu

**Ngày tổng kết:** 15/12/2026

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

## 2. Kết quả kiểm thử tổng thể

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

## 3. Kết quả xây dựng dữ liệu Owner Score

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

## 4. Kết quả Keyword Baseline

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

## 6. Trạng thái triển khai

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

Tập Gold Dataset V3 chưa có nhãn lớp môi giới nên chưa đủ điều kiện huấn luyện Logistic Regression bốn lớp.

Các công việc còn lại:

- Bổ sung dữ liệu RAW hoặc nguồn bằng chứng hợp lệ.
- Bổ sung tối thiểu 5 Gold Label lớp môi giới để đạt ngưỡng thử nghiệm.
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

Hệ thống hiện sử dụng Keyword Baseline. Pipeline Logistic Regression đã được xây dựng nhưng chưa huấn luyện trên dữ liệu thực tế do thiếu dữ liệu gán nhãn đủ điều kiện.

Phân hệ AI sẵn sàng bàn giao cho nhóm để tích hợp và tiếp tục phát triển, không đồng nghĩa với việc đã hoàn thành toàn bộ mục tiêu huấn luyện và đánh giá mô hình.