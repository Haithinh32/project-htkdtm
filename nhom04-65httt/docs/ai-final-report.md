# BÁO CÁO TỔNG KẾT PHÂN HỆ AI – PHASE 4

**Dự án:** Hệ thống thông minh thu thập dữ liệu đa nguồn và tự động hóa CRM quản lý chủ nhà cho thuê.

**Nhóm:** 04 – 65HTTT

**Người thực hiện:** Nguyễn Văn Hiếu

**Ngày cập nhật:** 16/12/2026

**Cập nhật V4.** Xem mục 9–12 về so sánh mô hình, triển khai LR2, kiểm thử EspoCRM và kết quả bóc tách. Các bảng ở mục 2, 4, 5 và 6 ghi lại lần bàn giao trước V4.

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
- Gán nhãn thủ công tập bóc tách và đo P/R/F1.
- Đánh giá Gemini với khóa hợp lệ trên cùng tập đã gán nhãn.
- Đánh giá hiệu năng dưới tải vận hành.

Không sử dụng Weak Label thay thế Gold Label chưa được xác minh.

## 8. Kết luận tại lần bàn giao ban đầu

Phân hệ AI đã hoàn thành các thành phần kỹ thuật, API, quy trình chuẩn bị dữ liệu và kiểm thử tích hợp trong phạm vi dữ liệu hiện có.

Toàn bộ 400 Unit Test và HTTP Smoke Test đã thành công. Kiểm thử PostgreSQL End-to-End đạt yêu cầu.

Hệ thống tại Commit 30 sử dụng Keyword Baseline. Tập Gold V4 đã đủ số nhãn để thử huấn luyện Logistic Regression bốn lớp. Kết quả V4 được trình bày ở mục 9.

Phân hệ AI sẵn sàng bàn giao cho nhóm để tích hợp và tiếp tục phát triển, không đồng nghĩa với việc đã hoàn thành toàn bộ mục tiêu huấn luyện và đánh giá mô hình.

## 9. Thử nghiệm Owner Score V4 (Commit 32–33)

Cả bốn phương pháp dùng cùng 37 mẫu kiểm thử và cùng nội dung gồm tối đa năm tiêu đề cùng mô tả đã che thông tin liên hệ. Baseline chỉ xét từ khóa. Mẫu từ chối phân loại tính là một lần bỏ sót lớp thật. Các chỉ số dưới đây tính theo phần trăm.

| Mô hình | Độ phủ | Accuracy | Macro P | Macro R | Macro F1 |
|---|---:|---:|---:|---:|---:|
| Baseline | 35.14 | 32.43 | 45.00 | 36.67 | 40.00 |
| LR1 | 100.00 | 54.05 | 62.42 | 56.67 | 59.02 |
| LR1B | 100.00 | 54.05 | 58.33 | 56.67 | 57.27 |
| LR2 | 100.00 | 56.76 | 57.94 | 59.17 | 56.31 |

Baseline trả kết quả cho 13/37 mẫu và đúng 12/13 lần. LR2 đúng 21/37 khi chấm toàn bộ. LR1 đạt macro F1 cao nhất trên tập test. So với LR1B cùng 22 đặc trưng, thêm 262 nhãn yếu môi giới vào LR2 làm macro F1 giảm 0,96 điểm phần trăm. LR1 sử dụng thêm hai đặc trưng liên quan đến company_ad nên không thể quy toàn bộ chênh lệch LR1 và LR2 cho nhãn yếu.

### Precision / Recall / F1 theo lớp

Dấu — biểu thị precision không xác định do không có dự đoán cho lớp đó. Khi tính macro precision, các lớp này đóng góp 0.

| Nhóm | Số mẫu | Baseline | LR1 | LR1B | LR2 |
|---|---:|---:|---:|---:|---:|
| chinh_chu | 12 | 100.0 / 66.67 / 80.0 | 80.0 / 66.67 / 72.73 | 80.0 / 66.67 / 72.73 | 88.89 / 66.67 / 76.19 |
| moi_gioi | 10 | — / 0.0 / 0.0 | 36.36 / 40.0 / 38.1 | 40.0 / 40.0 / 40.0 | 50.0 / 30.0 / 37.5 |
| pass_phong | 5 | 80.0 / 80.0 / 80.0 | 100.0 / 80.0 / 88.89 | 80.0 / 80.0 / 80.0 | 50.0 / 80.0 / 61.54 |
| van_hanh_mini | 10 | — / 0.0 / 0.0 | 33.33 / 40.0 / 36.36 | 33.33 / 40.0 / 36.36 | 42.86 / 60.0 / 50.0 |

### Chọn cấu hình triển khai thử

Chạy kiểm tra chéo phân tầng 5 phần theo nhóm trên 143 mẫu huấn luyện, seed 42, với nhãn yếu chỉ đưa vào huấn luyện LR2. Macro F1 gộp các dự đoán ngoài phần huấn luyện lần lượt là 48,24% (LR1), 49,61% (LR1B) và 49,91% (LR2). Chọn LR2 theo kết quả này. Chênh lệch 0,30 điểm với LR1B quá nhỏ để kết luận nhãn yếu cải thiện hiệu quả ổn định. Tập test đã được xem khi lập báo cáo, cần đánh giá thêm trên đợt dữ liệu mới trước khi áp dụng rộng rãi.

### Ma trận nhầm lẫn LR2

Hàng là nhãn thật, cột là dự đoán.

| Nhóm | Chính chủ | Môi giới | Pass phòng | Vận hành mini |
|---|---:|---:|---:|---:|
| chinh_chu | 8 | 1 | 0 | 3 |
| moi_gioi | 0 | 3 | 3 | 4 |
| pass_phong | 0 | 0 | 4 | 1 |
| van_hanh_mini | 1 | 2 | 1 | 6 |

LR2 bỏ sót 7/10 môi giới, gồm 4 trường hợp xếp sang vận hành mini và 3 sang pass phòng. Trong 9 dự đoán chính chủ có 1 trường hợp vận hành mini. Nếu dùng dự đoán để tạo Lead, cần xác minh trước khi liên hệ. Cả 200 mẫu V4 có mô tả nhưng dữ liệu nhà kho trên máy thiếu RAW. Hiệu quả khi chỉ có tiêu đề có thể khác đáng kể.

### Tái lập

Từ thư mục `src/ai`, đặt `$v` là thư mục V4 và `$out` là đường dẫn mới ngoài Git. Dùng cùng phiên bản scikit-learn 1.9.1 khi tạo và nạp mô hình.

```powershell
python evaluate_owner_features.py --manifest "$v/manifest.json" --weak-output "$v/weak_v4.json"
$inputs = @("--manifest", "$v/manifest.json", "--gold", "$v/owner_gold.json", "--weak", "$v/weak_v4.json")
python train_owner_model.py train @inputs --out $out --seed 42
python select_owner_model.py @inputs --models $out
python evaluate_owner_models.py evaluate @inputs --models $out --output "$out/evaluation.json"
```

## 10. Triển khai và kiểm thử Lead (Commit 34–35)

API cục bộ tải LR2 phiên bản `0.1-LR2-4a5132a7d99a` từ thư mục chỉ đọc. ETL thử trên PostgreSQL tách biệt ghi một dòng `dw.dim_model` có tên `owner_score` và hai dòng `dw.fact_owner_score`. Lần chạy thứ hai không có tin mới nên không ghi thêm điểm. Cả hai dự đoán đều để trống nhãn xác minh. Sau rollback, số bản ghi thử tồn tại là 0.

Trên hai tin giả lập, LR2 chấm 80,59 điểm cho mẫu chính chủ và 24,02 cho mẫu môi giới. Điều kiện xét Lead dựa vào nhóm dự đoán chính chủ của mô hình ưu tiên, liên hệ chưa yêu cầu xóa và độ mới của tin còn hoạt động. Hệ thống không áp dụng ngưỡng 80 điểm. Job gộp danh tính theo cụm và tìm lại Lead theo phoneHash nếu mất ánh xạ.

Kiểm thử với EspoCRM 9.0 và MariaDB 11.4 riêng tạo đúng một Lead, cập nhật và nối lại cùng bản ghi mà vẫn giữ trạng thái đang liên hệ. Khi mô phỏng đổi nhóm sang môi giới, ứng viên biến mất nhưng Lead trước đó vẫn được giữ. Phản hồi từ chối được giả lập tại biên HTTP vì LR2 hiện luôn chọn một lớp. ETL bỏ qua lần chấm đó, nên điểm cũ vẫn có thể được dùng nếu đã tồn tại. Chưa chấm lại toàn bộ kho và chưa gửi liên hệ tới người thật.

## 11. Đối chiếu giá trên 9.630 tiêu đề

Dùng `audit_price_differences.py` để phân nhóm theo dấu hiệu trong tiêu đề và độ lệch. Mỗi dòng thuộc một nhóm. Các nhóm là giả thuyết để rà soát vì giá lưu trong kho cũng có thể sai.

| Dấu hiệu trước khi sửa | Số tin |
|---|---:|
| Chênh lệch tối đa 10% so với DW | 37 |
| Khuyến mãi, hỗ trợ hoặc tiền cọc | 25 |
| Dấu phân cách hàng nghìn trước đơn vị k | 6 |
| Số địa chỉ đi cùng Đ. hoặc Đồng | 3 |
| Ký hiệu bố cục phòng 1K | 3 |
| Đơn giá điện | 1 |
| Giá DW dưới 1.000 đồng | 1 |
| Chưa xác định | 13 |
| **Tổng** | **89** |

Không phát hiện trường hợp có đơn vị ngày/năm rõ ràng trong nhóm lệch theo quy tắc này. Thiếu nội dung đầy đủ để kết luận giá từng phòng hay cả căn ở các tin mơ hồ. Regex đã xử lý các mẫu như 3.300k, loại ngữ cảnh tặng tiền, hỗ trợ, địa chỉ và đơn giá điện.

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Có giá cố định để đối chiếu | 2.158 | 2.135 |
| Khớp DW | 2.069 | 2.081 |
| Lệch DW | 89 | 54 |
| Tỷ lệ khớp trên số đã so | 95,88% | 97,47% |

Số khớp tăng 12 và số so sánh giảm 23. Việc giảm 35 trường hợp lệch bao gồm cả các trường hợp ngừng đưa ra giá. Tỷ lệ khớp DW không đo độ chính xác trên nhãn thủ công.

## 12. Đánh giá bóc tách và hồi quy (Commit 36)

Kho cục bộ không có bản ghi trong `raw.listing_raw`. Thay vào đó, lấy 50 đoạn mô tả Chợ Tốt và 50 đoạn Phongtro123 đã che liên hệ từ manifest V4, seed 42. Mỗi đoạn dài tối đa 700 ký tự. Các đoạn thuộc mẫu chọn theo nhóm người đăng nên kết quả không đại diện toàn kho. Không ghép tiêu đề với mô tả khi chưa xác định được chúng thuộc cùng một tin.

| Trường có dự đoán trên 100 đoạn | Regex | Regex + Underthesea | Sau kiểm chứng cục bộ |
|---|---:|---:|---:|
| Giá | 31 | 31 | 31 |
| Diện tích | 49 | 49 | 49 |
| Loại hình | 63 | 63 | 63 |
| Phòng ngủ | 17 | 17 | 17 |
| Tên người đăng | 0 | 3 | 3 |
| Địa chỉ | 0 | 21 | 21 |

Sau tầng 2 có 95/100 đoạn thiếu ít nhất một trong bốn trường API. Sau bước kiểm chứng cục bộ, 31/100 đoạn còn trường thiếu có bằng chứng đủ điều kiện gửi Gemini. Chưa có khóa Gemini trên máy nên số lượt gọi thật của lần đánh giá này bằng 0. Tích hợp dùng schema phản hồi Gemini, Pydantic và bộ kiểm chứng sẵn có. Không cần thêm Instructor để thực hiện lại các bước kiểm tra kiểu, thử lại và kiểm tra ngữ cảnh đã có.

Bộ kiểm chứng cục bộ nghiêm ngặt loại 322/330 cụm ứng viên riêng biệt tính theo từng trường trong từng đoạn, gồm 162/163 cụm giá, 60/65 diện tích, 68/68 loại hình và 32/34 phòng ngủ. Nhiều ứng viên trong một mệnh đề, giá trị mâu thuẫn hoặc ngữ cảnh không phù hợp đều có thể khiến cả trường bị loại. Số này không phải số lỗi Gemini hay số dự đoán sai. Tầng cục bộ không bổ sung thêm trường nào trên tập này.

Tập 100 đoạn đang chờ gán nhãn thủ công. Chưa thể báo cáo Precision, Recall, F1 từng trường hoặc so sánh chất lượng Gemini trên cùng nhãn. Chương trình chặn đánh giá khi còn `UNREVIEWED`.

Kết quả hồi quy gồm 426 kiểm thử AI, 125 kiểm thử backend, 6/6 kiểm thử HTTP trên LR2 và 6/6 trên baseline. ETL tích hợp PostgreSQL chạy lại sau khi build API và rollback thành công.

## 13. Đối chiếu trên đợt RAW mới ngày 16/12/2026

Đợt mới chạy trong database riêng. Không thay đổi kho 9.630 tin hay đưa liên hệ thật vào CRM. Crawler lấy 64 tin Chợ Tốt và 59 tin Phongtro123, trong đó có 52 trang chi tiết Phongtro123. Cả hai nguồn báo thành công và không có lỗi HTTP.

Sau khi thu thập xong, ETL chạy lại toàn bộ 123 tin, nạp 122 tin, loại một tin Phongtro123 vì thiếu giá, gọi bóc tách cho 6 tin và chấm 91 người đăng bằng LR2. Không có lỗi API. Lượt tăng dần tiếp theo nạp 0 tin và ghi 0 điểm mới. Có 182 dòng lịch sử điểm do đã chạy một lượt khi crawler đang bổ sung trang chi tiết và một lượt đầy đủ. Không cộng hai lượt để đếm số người đăng.

Cả 91 danh tính đang gắn với tin đều có điểm và khớp nhóm mới nhất trong DW. Khi bổ sung chi tiết, một số tin chuyển sang tài khoản có mã người đăng. Có 5 danh tính cũ còn điểm chính chủ dù không còn tin. Sau khi thêm điều kiện kiểm tra tin hiện hữu trong `ops.v_lead_candidates`, số ứng viên giảm từ 25 xuống 20. Truy vấn đẩy CRM chọn 19 cụm đủ điều kiện, không trùng owner_key. Không chạy job gửi liên hệ.

### Bóc tách trên 100 tin có tiêu đề và mô tả cùng nguồn

Lấy mẫu theo seed 42 từ phiên bản mới nhất, 50 tin mỗi nguồn. Với Phongtro123 chỉ lấy trang có mô tả chi tiết. Các mẫu trong mục này khác 100 đoạn trích ở mục 12. Đã đối chiếu đủ 100 văn bản với bản xuất Label Studio và xác nhận không có dự đoán kèm theo.

| Số tin có kết quả | Regex | Regex + Underthesea | Kiểm chứng cục bộ |
|---|---:|---:|---:|
| Giá | 53 | 53 | 53 |
| Diện tích | 48 | 48 | 48 |
| Loại hình | 83 | 83 | 83 |
| Phòng ngủ | 17 | 17 | 17 |
| Tên người đăng | 0 | 3 | 3 |
| Địa chỉ | 0 | 10 | 10 |

Sau tầng 2, có 91/100 tin thiếu ít nhất một trường API. Bộ kiểm chứng cục bộ loại 308/316 cụm ứng viên. Có 21 tin đủ điều kiện gửi Gemini, số cuộc gọi thật là 0 vì chưa có khóa. Các số trên đo độ phủ và điều kiện gọi dịch vụ. Chưa có nhãn thủ công nên chưa tính được P/R/F1 bóc tách.

## 14. So sánh Owner Score V5 và V4 ngày 17/12/2026

Giữ phân hoạch V4 theo người đăng. V5 dùng 143 mẫu train thủ công, thêm sáu đặc trưng hành vi và TF-IDF từ 1–2 tiếng cùng ký tự 3–5 trong từng từ. Giữ dấu tiếng Việt, che liên hệ và thay chuỗi chữ số bằng từ chung. Fit IDF và chuẩn hóa trong từng fold. LR2 dùng thêm 262 mẫu yếu chỉ có vector số V4. Kết quả so sánh phản ánh cả sự khác nhau về dữ liệu huấn luyện.

Thử 18 tổ hợp tham số với 5 fold theo nhóm, lặp ở 3 seed. V5 chọn C=10, trọng số lớp balanced, hệ số văn bản 4. Macro F1 trung bình trên các dự đoán ngoài fold là 54,95% so với 48,58% của LR2. Vì chính các fold này dùng để chọn tham số, kết quả có thể lạc quan.

| Kiểm thử trên 37 mẫu | LR2 V4 | LR5 V5 |
|---|---:|---:|
| Số dự đoán đúng | 21 | 22 |
| Accuracy | 56,76% | 59,46% |
| Macro F1 | 56,31% | 63,56% |
| Precision chính chủ | 88,89% | 80,00% |
| Recall môi giới | 30,00% | 40,00% |

| Nhãn thật | Số mẫu | Precision V5 | Recall V5 | F1 V5 |
|---|---:|---:|---:|---:|
| Chính chủ | 12 | 80,00% | 66,67% | 72,73% |
| Môi giới | 10 | 36,36% | 40,00% | 38,10% |
| Pass phòng | 5 | 100,00% | 80,00% | 88,89% |
| Vận hành mini | 10 | 50,00% | 60,00% | 54,55% |

**Quyết định giữ LR2.** V5 chỉ nhận đúng 8/12 chính chủ như LR2, nhưng gán nhầm một môi giới và một đơn vị vận hành thành chính chủ. V4 gán nhầm một trường hợp. V5 bỏ sót 6/10 môi giới, trong đó 5 bị xếp sang vận hành mini. F1 pass phòng tăng do giảm số dương tính giả từ 4 xuống 0. Tập test nhỏ và đã xem từ V4. Chưa đạt các mục tiêu thử nghiệm và cần tập đánh giá mới trước khi thay thế mô hình. Không điều chỉnh tiếp theo 37 nhãn test.

## 15. Kiểm thử tích hợp và kết luận nghiệm thu ngày 17/12/2026

Đã đồng bộ nhánh nhóm tại 1b92903. Dùng bản sao tạm của đợt RAW 123 tin ngày 16/12 và schema mới. Không kết nối CRM thật với dữ liệu liên hệ của đợt này.

| Kiểm tra | Kết quả |
|---|---|
| AI / backend | 451/451 và 139/139 đạt |
| HTTP trên LR2 và baseline | 6/6 mỗi chế độ |
| ETL PostgreSQL với dữ liệu mô phỏng | Đạt, rollback thành công |
| ETL trên dữ liệu thật | 122/123 tin được nạp, 1 bị loại, 91 người đăng có điểm và không lỗi API |
| Lượt ETL tăng dần kế tiếp | 0 tin mới, 0 điểm mới |
| CRM trên dữ liệu thật | 20 ứng viên, 19 cụm trong hàng đợi, 0 trùng owner_key, 0 Lead được gửi |
| EspoCRM riêng | Tạo, cập nhật, nối lại và dọn Lead mô phỏng thành công |
| Dashboard | Truy vấn của 29 biểu đồ trên 4 dashboard chạy được với snapshot và dữ liệu CRM kiểm thử |
| Dịch vụ nhóm trên máy | Trang quản trị, EspoCRM, health Superset và API trả HTTP 200 |

Trên đợt RAW, view BI có 91 dòng so sánh người đăng. 103 tin lấy trường từ nguồn và 19 tin dùng từ khóa. Sáu lần gọi bóc tách không điền thêm trường nên không có tin được ghi nhận phương thức AI. Kiểm thử đã cập nhật theo quy tắc loại ứng viên có từ 10 tin hoặc từ 4 khu vực và cách Superset biểu diễn chiều nhóm bằng biểu thức SQL.

### So sánh ngoại tuyến trên 91 người đăng

| Nhóm dự đoán | LR2 V4 | LR5 V5 |
|---|---:|---:|
| Chính chủ | 35 | 46 |
| Môi giới | 35 | 29 |
| Pass phòng | 8 | 2 |
| Vận hành mini | 13 | 14 |

Hai mô hình cùng dự đoán một nhóm cho 51/91 người đăng, gồm 29 trường hợp cùng xếp chính chủ. Có 17 trường hợp chỉ V5 xếp chính chủ và 6 trường hợp chỉ V4 xếp chính chủ. Chưa có nhãn xác minh cho đợt này. Không thể kết luận mô hình nào đúng hơn từ độ đồng thuận. Nên ưu tiên xác minh 23 trường hợp bất đồng về chính chủ để phân tích lỗi và lấy thêm mẫu ngẫu nhiên độc lập để ước lượng chất lượng.

**Kết luận.** Luồng tích hợp LR2 đã qua các bài kiểm thử trên. Chưa thay mô hình và chưa ghi điểm V5 vào kho. Kiểm tra HTTP và SQL không bao gồm rà soát trực quan từng dashboard, kiểm thử tải hay gửi liên hệ thật. Phần đánh giá bóc tách độc lập ở mục 13 vẫn còn mở.
