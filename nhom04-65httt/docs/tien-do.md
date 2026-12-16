# Tiến độ dự án – Nhóm 4 (65HTTT)

Tích `[x]` khi xong. Chi tiết từng phase xem trong [phases/](phases/).

**Phụ trách:** Thịnh = Thu thập, ETL, kho dữ liệu · Hiếu = AI (dự kiến) · Lộc = CRM và BI

**Rủi ro lớn nhất (mục 17 đề cương):** không đủ thời gian (mức Cao). Ưu tiên phạm vi bắt buộc; phase 9 chỉ làm khi phase 1–8 đã xong.

## Tổng quan

| Phase | Nội dung | Phụ trách | Tuần | Tài liệu |
|:-:|---|---|:-:|---|
| 1 | Hạ tầng và thiết kế kho dữ liệu | Thịnh (+ Lộc kiểm tra EspoCRM, Superset) | 1 | [phase-1](phases/phase-1-ha-tang-va-kho-du-lieu.md) |
| 2 | Thu thập dữ liệu | Thịnh + cả nhóm gán nhãn | 1 | [phase-2](phases/phase-2-thu-thap-du-lieu.md) |
| 3 | ETL và nạp kho | Thịnh | 2 | [phase-3](phases/phase-3-etl-va-nap-kho.md) |
| 4 | Mô hình AI | Hiếu | 1–2 | [phase-4](phases/phase-4-mo-hinh-ai.md) |
| 5 | CRM (EspoCRM) | Lộc | 2 | [phase-5](phases/phase-5-crm-espocrm.md) |
| 6 | Dashboard và khuyến nghị | Lộc | 3 | [phase-6](phases/phase-6-dashboard-va-khuyen-nghi.md) |
| 7 | Tự động hóa và bảo vệ dữ liệu | Thịnh (lịch chạy, xóa dữ liệu) + Lộc (email) | 3 | [phase-7](phases/phase-7-tu-dong-hoa-va-bao-ve-du-lieu.md) |
| 8 | Kiểm thử, báo cáo, demo | Cả nhóm | 3 | [phase-8](phases/phase-8-kiem-thu-bao-cao-demo.md) |
| 9 | Mở rộng (nếu còn thời gian) | – | sau | [phase-9](phases/phase-9-mo-rong.md) |

---

## Phase 1 – Hạ tầng và thiết kế kho dữ liệu (Thịnh)
- [x] `docker-compose.yml` với PostgreSQL 16 + PostGIS + pgcrypto
- [x] `.env.example`
- [x] Tạo schema `raw`, `dw`, `ops`
- [x] Bảng staging `raw.listing_raw`, `raw.listing_seen`, `raw.poster_raw`
- [x] 8 bảng Dim, có sẵn dữ liệu `dim_time`, `dim_property_type`, `dim_source`, `dim_lead_status`
- [x] 3 bảng Fact
- [x] Bảng `ops`: `crawl_run`, `quality_log`, `etl_watermark`, `contact`, `phone_view_log`; view `v_lead_candidates`
- [x] Chạy thử `docker compose up -d`, kiểm tra đủ bảng và extension
- [x] Thêm container EspoCRM (CSDL riêng) vào Docker Compose
- [x] Thêm container Superset vào Docker Compose
- [x] README hướng dẫn chạy
- [x] Lộc đăng nhập được EspoCRM và Superset
- [x] Vẽ sơ đồ Star Schema cho báo cáo ([star-schema.md](star-schema.md))
- [ ] Cả 3 thành viên chạy được Docker Compose trên máy mình

## Phase 2 – Thu thập dữ liệu (Thịnh)
- [x] Khung `src/backend/` (`requirements.txt`, `config.py`, `db.py`)
- [x] Crawler Phongtro123 (Scrapy, JSON-LD, nạp tăng dần)
- [x] Crawler Phongtro123: trang chi tiết (tên, ID, số tin người đăng)
- [x] Crawler Chợ Tốt (httpx, API, ~1 req/s, thông tin người đăng)
- [x] Ghi `ops.crawl_run`; dừng nguồn khi gặp 403/429/captcha
- [x] Cập nhật `raw.listing_seen`
- [x] Chạy đợt thu thập đầu tiên (quét toàn bộ: 4.631 tin Chợ Tốt, 5.013 tin Phongtro123)
- [x] Script xuất ~200 tin sang Label Studio (che SĐT)

## Phase 3 – ETL và nạp kho (Thịnh)
- [x] Làm sạch: trùng, thiếu giá, ngoài Hà Nội, HTML, Unicode
- [x] Chuẩn hóa giá, diện tích (kể cả lấy từ mô tả), giá/m², loại hình
- [x] Đổi địa chỉ sang phường mới (`vietnamadminunits`), nạp `dim_location`
- [x] SĐT: chuẩn hóa, mã hóa vào `ops.contact`, băm vào `dim_poster`
- [x] Gộp chủ nhà (`owner_cluster_id`), tính đặc trưng hành vi
- [x] Cờ giá/diện tích bất thường
- [x] Đánh dấu tin biến mất, tính số ngày hiển thị
- [x] Nạp Dim → Fact, nạp tăng dần theo `etl_watermark`
- [x] Ghi `ops.quality_log`
- [x] Tích hợp API `/extract`, `/score` (phía ETL; hợp đồng trong [api-ai.md](api-ai.md))
- [x] Chạy thử `/extract`, `/score` với API thật của Hiếu (5.011 tin bóc tách, 755 người đăng chấm điểm, 0 lỗi)
- [x] Unit test chuẩn hóa giá, diện tích, SĐT
- [x] Câu SQL mẫu OLAP và 3 câu hỏi nghiệp vụ
- [x] Chạy ETL trên dữ liệu thật: 9.630 tin trong `dw` (4.631 Chợ Tốt + 4.999 Phongtro123)
- [x] Chia sẻ kho `dw` ẩn danh qua GitHub (`src/database/06_dw_snapshot.sql.gz`, tự nạp khi khởi tạo)
- [x] Bổ sung trang chi tiết Phongtro123 cho toàn bộ tin, xuất lại `dw` snapshot
## Phase 4 – Mô hình AI (Hiếu)

### 4.1. Chuẩn bị dữ liệu và môi trường

- [x] Khởi tạo module AI và cấu hình thư viện
- [x] Kết nối PostgreSQL thông qua cấu hình chung của backend
- [x] Tích hợp dữ liệu thực tế từ kho DW vào module AI
- [x] Kiểm tra 9.630 tin đăng từ Chợ Tốt và Phongtro123
- [x] Kiểm tra 4.675 bản ghi người đăng phục vụ Owner Score
- [x] Dựng Label Studio, thống nhất định nghĩa 4 nhóm người đăng (Thịnh: service `label-studio` profile `labeling` cổng 8091, `src/ai/label_studio_setup.py`, quy tắc ở [owner-labeling.md](owner-labeling.md) mục V4)
- [x] Xuất tập V4: 200 người đăng lấy mẫu theo nhóm dự đoán (60 môi giới, 60 chính chủ, 40 vận hành mini, 40 pass phòng; 100/100 theo nguồn), kèm đoạn mô tả RAW đã che SĐT, chia 3 phần để mỗi mẫu có 2 người gán độc lập
- [x] Xuất 200 mẫu người đăng ở định dạng nhập Label Studio (100 Chợ Tốt + 100 Phongtro123, xem Commit 16 ở 4.3)
- [ ] Cả nhóm gán nhãn xong khoảng 200 mẫu người đăng
- [ ] Hoàn thiện tập dữ liệu gán nhãn phục vụ huấn luyện và đánh giá

### 4.2. Mô hình bóc tách thông tin

#### Tầng 1 – Chuẩn hóa văn bản và Regex

- [x] Xây dựng bộ chuẩn hóa văn bản tiếng Việt
- [x] Chuẩn hóa từ viết tắt trong tin đăng bất động sản
- [x] Bóc tách thông tin bằng Regex
- [x] Nhận diện các định dạng giá thuê
- [x] Bóc tách giá cố định và khoảng giá
- [x] Bóc tách diện tích cố định và khoảng diện tích
- [x] Bóc tách số phòng ngủ, số nhà vệ sinh
- [x] Bóc tách số điện thoại
- [x] Nhận diện loại hình bất động sản
- [x] Chạy thử Regex trên 9.630 tiêu đề tin đăng thực tế
- [x] Thống kê độ bao phủ các trường thông tin
- [x] Kiểm thử tự động commit 08: 35/35 test thành công
- [x] Cải tiến Regex giá thuê dựa trên hạn chế phát hiện từ thực nghiệm
- [x] Tách module xử lý giá thuê thành price_extractor.py
- [x] Nhận diện giá thuê không có từ khóa giá
- [x] Mở rộng nhận diện khoảng giá
- [x] Bổ sung quy tắc loại trừ tiền cọc và chi phí dịch vụ
- [x] Xây dựng 30 trường hợp kiểm thử giá thuê bổ sung
- [x] So sánh độ bao phủ trước và sau cải tiến
- [x] Xây dựng evaluate_price.py để đánh giá kết quả
- [x] Đối chiếu kết quả bóc tách với giá trong DW
- [x] Kiểm thử hồi quy toàn bộ module AI sau commit 09
- [x] Phân tích 89 trường hợp giá không khớp với DW (mục 11 báo cáo AI)
- [x] Chuẩn hóa đầu ra theo hợp đồng API AI - ETL
  - [x] Xây dựng module api_contract.py
  - [x] Chuẩn hóa 4 mã loại hình bất động sản
  - [x] Kết hợp tiêu đề và nội dung tin đăng
  - [x] Kiểm tra kiểu dữ liệu đầu ra
  - [x] Loại bỏ các trường ngoài hợp đồng API
  - [x] Kiểm thử tương thích ngược với Regex
  - [x] Bổ sung 21 trường hợp kiểm thử
  - [x] Kiểm thử hồi quy toàn bộ module AI
  - [x] Thực nghiệm trên 9.630 tin đăng

- [x] Hoàn thiện nhận diện loại hình và số phòng ngủ
  - [x] Xây dựng module housing_extractor.py
  - [x] Hỗ trợ văn bản tiếng Việt có dấu và không dấu
  - [x] Mở rộng các định dạng số phòng ngủ
  - [x] Xử lý số phòng ngủ không xác định hoặc mâu thuẫn
  - [x] Mở rộng từ khóa nhận diện 4 nhóm bất động sản
  - [x] Đồng bộ mã loại hình với hợp đồng API ETL
  - [x] Bổ sung quy tắc hạn chế nhận diện sai do ngữ cảnh
  - [x] Xây dựng 38 trường hợp kiểm thử bổ sung
  - [ ] Kiểm thử hồi quy toàn bộ module AI
  - [x] Xây dựng evaluate_housing.py
  - [x] Thực nghiệm trên 9.630 tin đăng
  - [x] So sánh độ bao phủ trước và sau cải tiến
  - [x] Đối chiếu loại hình và số phòng ngủ với DW
  - [ ] Phân tích các trường hợp không khớp với DW


#### Tầng 2 – Xử lý ngôn ngữ tự nhiên

- [x] Tích hợp Underthesea (đã tích hợp; đánh giá trên RAW và nhãn thật còn thiếu)
  - [x] Cài đặt và cố định phiên bản Underthesea 9.5.0
  - [x] Xây dựng module nlp_extractor.py
  - [x] Tách từ tiếng Việt bằng word_tokenize
  - [x] Nhận diện thực thể bằng NER
  - [x] Xử lý và kết hợp các nhãn BIO
  - [x] Nhận diện thực thể tên người PER
  - [x] Nhận diện thực thể địa danh LOC
  - [x] Bóc tách tên chủ nhà theo ngữ cảnh
  - [x] Bóc tách địa chỉ theo ngữ cảnh
  - [x] Bổ sung quy tắc đối chiếu thực thể với văn bản gốc
  - [x] Bổ sung quy tắc xử lý thông tin thiếu hoặc mâu thuẫn
  - [x] Xây dựng extraction_pipeline.py
  - [x] Kết hợp kết quả Regex và Underthesea
  - [x] Giữ nguyên cấu trúc hợp đồng API AI - ETL
  - [x] Xây dựng 11 trường hợp kiểm thử
  - [ ] Kiểm thử hồi quy toàn bộ module AI
  - [x] Xây dựng evaluate_nlp.py
  - [x] Thực nghiệm trên 9.630 tin đăng
  - [x] Thống kê độ bao phủ tên và địa chỉ
  - [x] Thống kê thời gian và lỗi xử lý NLP

- [ ] Đánh giá NLP trên nội dung tin đăng RAW đầy đủ
- [ ] Đánh giá Precision, Recall và F1 trên tập gán nhãn


#### Tầng 3 – Gemini và Instructor

- [x] Tích hợp Gemini API thật (Thịnh, 16/12): `GeminiClient` trong `src/ai/gemini_extractor.py`, endpoint
  `POST /extract/llm`, bước ETL `etl/extract_gemini.py` chạy trong job ETL / lịch tự động.
  Không dùng thư viện instructor: dùng `responseSchema` JSON của Gemini + Pydantic (cùng mục đích, ít phụ thuộc)
  - [x] Chỉ gửi cụm bằng chứng (vd "25 m2", "2pn"), không gửi văn bản tin, tên, SĐT
  - [x] Giá trị Gemini phải khớp một cụm có thật trong văn bản gốc, đúng ngữ cảnh (không nhầm tiền cọc):
    `validate_llm_choice` trong `evidence_validator.py`
  - [x] Hết hạn mức ngày thì dừng, lượt sau chạy tiếp; quá tải 503 thì đổi model dự phòng
  - [x] Sửa lỗi thiết kế: `merge_response` trước dùng `validate_evidence`, hàm này từ chối mọi văn bản có nhiều
    giá trị khác nhau, mà văn bản chỉ có một giá trị thì M3 đã tự điền -> tầng 3 không bao giờ bổ sung được gì.
    Nay dùng `validate_llm_choice` (Gemini chọn giữa các ứng viên có thật trong văn bản); M3 cục bộ giữ luật chặt
  - [x] Sửa lỗi ETL: `fill_missing` không gọi `/extract` khi tin chỉ thiếu số phòng ngủ; nay gọi cả với nhà
    nguyên căn / chung cư thiếu phòng ngủ (phòng trọ, căn hộ mini thì không)
  - [x] Xây dựng schema đầu ra bằng Pydantic
  - [x] Chuẩn hóa kiểu dữ liệu đầu ra
  - [x] Xây dựng privacy_filter.py
  - [x] Loại bỏ văn bản thô khỏi payload
  - [x] Giới hạn các trường được phép bổ sung
  - [x] Xác định trường còn thiếu sau Regex và NLP
  - [x] Bỏ qua trường không có bằng chứng phù hợp
  - [x] Xây dựng gemini_extractor.py
  - [x] Xây dựng Mock API để kiểm thử offline
  - [x] Xây dựng quy tắc kiểm tra bằng chứng trong payload
  - [x] Xây dựng cơ chế không ghi đè kết quả cũ
  - [x] Xử lý khoảng giá và khoảng diện tích
  - [x] Xây dựng cơ chế xử lý phản hồi lỗi
  - [x] Bổ sung 16 trường hợp kiểm thử
  - [ ] Kiểm thử hồi quy toàn bộ module AI
  - [x] Xây dựng evaluate_gemini.py
  - [x] Chạy Dry Run trên 9.630 tin đăng
  - [x] Thống kê tỷ lệ ứng viên xử lý tầng 3
  - [ ] Kiểm chứng ngữ nghĩa của giá trị trích xuất
  - [ ] Kiểm chứng đầy đủ cơ chế bảo vệ dữ liệu cá nhân
  - [ ] Tích hợp Instructor với dịch vụ thật
  - [ ] Kiểm thử timeout và giới hạn lượt gọi API thật
  - [ ] Đánh giá tỷ lệ gọi API thực tế


##### Giải trình phương án triển khai Gemini và Instructor

Theo đề cương mục 9.1, tầng bóc tách thứ ba sử dụng Gemini API kết hợp thư viện Instructor để nhận phản hồi có cấu trúc theo schema. Phiên bản hiện tại triển khai trước các thành phần cục bộ:

- Pydantic: định nghĩa và kiểm tra schema đầu ra.
- privacy_filter.py: giới hạn trường và bằng chứng được phép đưa vào payload.
- gemini_extractor.py: xác định trường thiếu, định nghĩa schema phản hồi và Mock API phục vụ kiểm thử offline.
- evidence_validator.py: đối chiếu giá trị với bằng chứng, kiểm tra ngữ cảnh trong văn bản gốc và bảo toàn các giá trị đã có.

Việc sử dụng Pydantic trực tiếp cho phép kiểm thử schema mà không phụ thuộc vào dịch vụ LLM bên ngoài. Dry Run tại commit 13 xác định 629/9.630 tin là ứng viên xử lý tầng 3 (6,53%); số lượt gọi Gemini thật bằng 0. Tỷ lệ này không phải tỷ lệ gọi API thực tế.

AI Service hiện triển khai M3_verified_local (Regex + Underthesea + kiểm chứng bằng chứng cục bộ). Mock Gemini không được dùng để tạo kết quả giả trong API vận hành. Chưa tích hợp Gemini thật và Instructor; Pydantic và Mock API không thay thế đầy đủ khả năng gọi LLM, sinh phản hồi có cấu trúc hoặc retry của Instructor.

Do đó, mục tích hợp Gemini API và Instructor vẫn để chưa hoàn thành. Nếu tiếp tục triển khai dịch vụ thật, cần đáp ứng điều kiện sử dụng, kiểm chứng bảo vệ dữ liệu cá nhân, kiểm thử timeout, retry, giới hạn lượt gọi và đánh giá chất lượng trên tập gán nhãn. Không coi việc chỉ cài thư viện là hoàn thành tích hợp.

#### Kiểm chứng và đánh giá mô hình bóc tách

- [ ] Kiểm tra giá trị trích ra có trong văn bản gốc
  - [x] Xây dựng module evidence_validator.py
  - [x] Chuẩn hóa số viết bằng chữ tiếng Việt
  - [x] Xây dựng quy tắc kiểm chứng giá thuê
  - [x] Xây dựng quy tắc kiểm chứng diện tích
  - [x] Xây dựng quy tắc kiểm chứng số phòng ngủ
  - [x] Xây dựng quy tắc kiểm chứng loại hình
  - [x] Kiểm tra bằng chứng trong văn bản gốc
  - [x] Kiểm tra bằng chứng thuộc payload được phép
  - [x] Đối chiếu giá trị với bằng chứng
  - [x] Xây dựng quy tắc loại trừ ngữ cảnh không phù hợp
  - [x] Xây dựng quy tắc từ chối giá trị mâu thuẫn
  - [x] Tích hợp bộ kiểm chứng vào tầng 3 giả lập
  - [x] Không ghi đè kết quả đã bóc tách
  - [x] Xây dựng evaluate_validation.py
  - [x] Thực nghiệm Evidence Validator phiên bản 1
  - [x] Xây dựng diagnose_validation.py
  - [x] Chẩn đoán nguyên nhân từ chối 637 lượt trường
  - [x] Cải tiến quy tắc kiểm tra ngữ cảnh
  - [x] Xây dựng Evidence Validator phiên bản 2
  - [x] Bổ sung tổng cộng 49 trường hợp kiểm thử
  - [x] Thực nghiệm lại trên 9.630 tin đăng
  - [x] So sánh kết quả trước và sau cải tiến
  - [ ] Kiểm thử hồi quy toàn bộ module AI
  - [ ] Đánh giá kết quả kiểm chứng trên tập gán nhãn
  - [ ] Kiểm chứng độc lập kết quả Regex và NLP
  - [ ] Kiểm chứng toàn bộ pipeline trên dữ liệu RAW

#### Đánh giá mô hình bóc tách - Commit 15

- [x] Xây dựng extraction_metrics.py
  - [x] Xây dựng cách tính TP, FP, FN, TN theo từng trường
  - [x] Xây dựng cách tính Precision, Recall và F1-score
  - [x] Tính tỷ lệ khớp chính xác
  - [x] Xử lý trường hợp mẫu số bằng 0
  - [x] Kiểm tra tính hợp lệ của nhãn
  - [x] Phân biệt nhãn thiếu và chưa gán nhãn

- [x] Xây dựng evaluate_extraction.py
  - [x] Xây dựng cấu hình M1 - Regex
  - [x] Xây dựng cấu hình M2 - Regex + Underthesea
  - [x] Xây dựng cấu hình M3 - Verified Local
  - [x] Xây dựng chế độ thực nghiệm giả lập
  - [x] Thực nghiệm trên 9.630 tin đăng
  - [x] So sánh độ bao phủ giữa các cấu hình
  - [x] So sánh kết quả với DW
  - [x] Thống kê hiệu quả bổ sung từ bằng chứng

- [ ] Hoàn thiện tập đánh giá gán nhãn thủ công
  - [x] Lấy mẫu 50 tin Chợ Tốt
  - [x] Lấy mẫu 50 tin Phongtro123
  - [x] Xây dựng định dạng và quy tắc gán nhãn
  - [ ] Gán nhãn và rà soát 100 tin đăng
  - [ ] Tính Precision, Recall và F1 từng trường trên nhãn thật
  - [ ] So sánh chất lượng ba cấu hình trên tập gán nhãn

- [x] Bổ sung bộ kiểm thử cho extraction_metrics.py
- [x] Kiểm thử hồi quy toàn bộ module AI tại Commit 36, 426/426 đạt
- [x] Tổng hợp kết quả thực nghiệm trên DW

**Lưu ý:** Độ bao phủ và tỷ lệ khớp với DW chỉ là chỉ số đối chiếu tham khảo, không thay thế Precision, Recall và F1 trên tập gán nhãn thủ công.

#### Các hạn chế cần tiếp tục xử lý

- [ ] Đánh giá trên nội dung RAW đầy đủ
- [ ] Đánh giá trường số điện thoại bằng nhãn phù hợp
- [ ] Đánh giá Gemini và Instructor với dịch vụ thật
- [x] Thống kê tỷ lệ gọi Gemini thực tế (kho thật 16/12, `ops.llm_extract_log`): 1.954/9.630 tin còn thiếu
  trường sau tầng 1–2; chỉ **1 tin** có bằng chứng mà tầng cục bộ không chốt được nên phải gọi Gemini (0,01%),
  Gemini điền 1 trường hợp lệ; 12 tin thiếu số phòng ngủ được điền bằng tầng 1–2; 1.941 tin văn bản không ghi
  thông tin (để trống, không bịa). Thử trên 50 tin nhiều ứng viên: Gemini trả null cho tin đăng nhiều căn
  (đúng), chọn được 3 giá trị hợp lệ
- [ ] Kiểm chứng độc lập toàn bộ kết quả Regex và NLP


### 4.3. Mô hình Owner Score

#### Commit 16 - Chuẩn bị dữ liệu gán nhãn Owner Score

- [x] Xây dựng owner_dataset.py
- [x] Kết nối và truy vấn dữ liệu người đăng từ DW
- [x] Chuẩn bị 5 đặc trưng hành vi
- [x] Tổng hợp tối đa 5 tiêu đề mỗi người đăng
- [x] Xây dựng mã cụm phục vụ chia train/test
- [x] Xây dựng cơ chế lấy mẫu theo nguồn
- [x] Loại bỏ mẫu trùng cụm người đăng
- [x] Xây dựng cơ chế lọc thông tin liên hệ
- [x] Xây dựng cấu hình Label Studio
- [x] Xây dựng chương trình nhập và kiểm tra nhãn
- [x] Bảo toàn company_ad phục vụ nghiên cứu nhãn yếu
- [x] Xây dựng 16 trường hợp kiểm thử
- [x] Thực nghiệm truy vấn 4.675 bản ghi người đăng
- [x] Xác định 4.650 bản ghi đủ điều kiện
- [x] Xác định 4.644 cụm đủ điều kiện
- [x] Xuất thành công 200 mẫu phục vụ gán nhãn
- [x] Cân bằng 100 mẫu Chợ Tốt và 100 mẫu Phongtro123
- [x] Không trùng cụm trong 200 mẫu

#### Commit 17 - Baseline Owner Score bằng từ khóa

- [x] Xây dựng owner_baseline.py
  - [x] Xây dựng bộ từ khóa cho 4 nhóm người đăng
  - [x] Chuẩn hóa tiếng Việt có dấu và không dấu
  - [x] Xây dựng quy tắc xử lý phủ định
  - [x] Xây dựng quy tắc xử lý ngữ cảnh tìm thuê
  - [x] Xử lý tín hiệu mâu thuẫn
  - [x] Xử lý trường hợp không đủ căn cứ
  - [x] Loại bỏ tiêu đề trùng lặp
  - [x] Giới hạn tối đa 5 tiêu đề
  - [x] Xây dựng Owner Score theo quy tắc
  - [x] Giải thích lý do phân loại
  - [x] Quản lý tên và phiên bản mô hình
  - [x] Chạy thử thành công 6 tình huống cơ bản

- [x] Xây dựng evaluate_owner_baseline.py
  - [x] Thống kê phân bố nhóm dự đoán
  - [x] Thống kê độ bao phủ phân loại
  - [x] Thống kê kết quả theo nguồn dữ liệu
  - [x] Thống kê trường hợp thiếu căn cứ
  - [x] Thống kê trường hợp mâu thuẫn
  - [x] Thống kê Owner Score
  - [x] Xây dựng chương trình tính Precision, Recall và F1
  - [x] Xây dựng chương trình tính Macro F1
  - [x] Xây dựng chương trình tạo Confusion Matrix

- [x] Xây dựng 25 trường hợp kiểm thử
- [ ] Xác nhận kết quả kiểm thử tự động
- [ ] Kiểm thử hồi quy toàn bộ module AI
- [ ] Xác nhận đánh giá trên 8 mẫu giả lập
- [x] Thực nghiệm trên 4.675 bản ghi người đăng
- [x] Xử lý 4.650 bản ghi đủ điều kiện
- [x] Phân loại được 753 bản ghi
- [x] Độ bao phủ phân loại đạt 16,19%
- [x] Phân tích kết quả và hạn chế của baseline
- [ ] Đánh giá trên tập nhãn thủ công
- [ ] So sánh với Logistic Regression

#### Commit 18 - Feature Engineering và nhãn yếu

- [x] Xây dựng owner_features.py
  - [x] Xây dựng Feature Schema phiên bản 1.0
  - [x] Chuẩn hóa 5 đặc trưng hành vi
  - [x] Áp dụng Log Transformation
  - [x] Xử lý giá trị hành vi bị thiếu
  - [x] Mã hóa company_ad
  - [x] Xây dựng 5 đặc trưng nhận diện dữ liệu thiếu
  - [x] Tái sử dụng tín hiệu từ khóa của baseline
  - [x] Bổ sung đặc trưng nội dung mở rộng
  - [x] Tách token từ tiêu đề
  - [x] Tính Jaccard Similarity
  - [x] Tính độ tương đồng trung bình và lớn nhất
  - [x] Xây dựng bộ 24 đặc trưng đầy đủ
  - [x] Xây dựng bộ 22 đặc trưng dành cho nhãn yếu
  - [x] Cố định thứ tự đặc trưng
  - [x] Loại mã định danh khỏi vector huấn luyện

- [x] Xây dựng evaluate_owner_features.py
  - [x] Thực nghiệm trên 4.650 bản ghi đủ điều kiện
  - [x] Trích xuất 4.650 vector hợp lệ
  - [x] Thống kê 111.600 giá trị đặc trưng
  - [x] Thống kê dữ liệu bị thiếu
  - [x] Thống kê độ tương đồng văn bản
  - [x] Thống kê company_ad theo nguồn
  - [x] Phát hiện đặc trưng có phương sai bằng 0

- [x] Xây dựng quy trình chuẩn bị nhãn yếu
  - [x] Xác định 338 bản ghi company_ad=true
  - [x] Không mặc định company_ad=false là chính chủ
  - [x] Xây dựng quy tắc loại tín hiệu mâu thuẫn
  - [x] Xây dựng quy tắc loại cụm trùng lặp
  - [x] Giữ riêng 200 cụm gán nhãn thủ công
  - [x] Xuất thành công 277 ứng viên nhãn yếu
  - [x] Không trùng poster_key với tập thủ công
  - [x] Không trùng split_group với tập thủ công
  - [x] Loại company_ad khỏi vector dùng nhãn yếu
  - [x] Xuất owner_weak.json
  - [ ] Kiểm chứng chất lượng nhãn yếu

- [x] Xây dựng 30 trường hợp kiểm thử
- [ ] Xác nhận kết quả kiểm thử tự động
- [ ] Kiểm thử hồi quy toàn bộ module AI
- [x] Tổng hợp kết quả Feature Engineering
- [ ] Hoàn thiện tập nhãn thủ công
- [ ] Huấn luyện Logistic Regression


#### Commit 19 - Huấn luyện Logistic Regression

- [x] Xây dựng owner_model.py
  - [x] Xây dựng Logistic Regression đa lớp
  - [x] Xây dựng LR1 với 24 đặc trưng
  - [x] Xây dựng LR1B với 22 đặc trưng
  - [x] Xây dựng LR2 kết hợp nhãn yếu
  - [x] Áp dụng VarianceThreshold
  - [x] Áp dụng StandardScaler
  - [x] Chỉ fit preprocessing trên train chính
  - [x] Xử lý mất cân bằng lớp
  - [x] Giới hạn trọng số nhãn yếu
  - [x] Tính xác suất của 4 nhóm
  - [x] Tính Owner Score
  - [x] Giải thích kết quả dự đoán
  - [x] Quản lý phiên bản mô hình

- [x] Xây dựng train_owner_model.py
  - [x] Xây dựng kiểm tra dữ liệu manifest
  - [x] Xây dựng kiểm tra nhãn thủ công
  - [x] Xây dựng kiểm tra schema nhãn yếu
  - [x] Xây dựng điều kiện tối thiểu của 4 lớp
  - [x] Chia train/test theo cụm người đăng
  - [x] Phân tầng theo lớp
  - [x] Cố định random seed
  - [x] Xây dựng cơ chế chống rò rỉ dữ liệu
  - [x] Xây dựng cơ chế lưu fingerprint
  - [x] Xây dựng chức năng lưu mô hình bằng Joblib
  - [x] Xây dựng chức năng xuất báo cáo huấn luyện

- [x] Phát hiện lỗi import SciPy trên Windows
- [x] Thử nghiệm hai phiên bản SciPy
- [x] Kiểm tra bằng môi trường ảo độc lập
- [x] Xây dựng môi trường Machine Learning trên Docker Linux
- [x] Huấn luyện thành công 3 cấu hình trên dữ liệu giả lập
- [x] Kiểm chứng cơ chế lọc đặc trưng
- [x] Kiểm chứng cơ chế cân bằng trọng số
- [x] Kiểm chứng cách tính Owner Score
- [x] Xây dựng 19 trường hợp kiểm thử
- [ ] Xác nhận kết quả pytest
- [ ] Kiểm thử hồi quy toàn bộ module AI
- [ ] Xác nhận lưu và đọc lại Joblib
- [x] Kiểm tra điều kiện huấn luyện thực tế (chưa đủ nhãn để huấn luyện)
- [ ] Hoàn thành tập nhãn thủ công
- [ ] Huấn luyện mô hình trên dữ liệu thật
- [ ] Lưu mô hình được huấn luyện thực tế
- [ ] Đánh giá trên tập test độc lập
- [ ] So sánh Logistic Regression với baseline


#### Commit 20 - Đánh giá và so sánh mô hình Owner Score

- [x] Xây dựng evaluate_owner_models.py
  - [x] Xây dựng cơ chế khôi phục tập test từ split.json
  - [x] Xây dựng kiểm tra fingerprint của manifest
  - [x] Xây dựng kiểm tra fingerprint của tập gold
  - [x] Xây dựng kiểm tra fingerprint của tập nhãn yếu
  - [x] Xây dựng kiểm tra tính toàn vẹn train/test
  - [x] Xây dựng kiểm tra trùng lặp cụm người đăng
  - [x] Xây dựng kiểm tra rò rỉ nhãn yếu
  - [x] Xây dựng kiểm tra phiên bản scikit-learn
  - [x] Xây dựng kiểm tra metadata mô hình
  - [x] Xây dựng chức năng đọc mô hình Joblib

- [x] Xây dựng chương trình tính chỉ số đánh giá
  - [x] Accuracy
  - [x] Precision theo từng lớp
  - [x] Recall theo từng lớp
  - [x] F1-score theo từng lớp
  - [x] Macro Precision
  - [x] Macro Recall
  - [x] Macro F1
  - [x] Classification Coverage
  - [x] Classified-only Accuracy
  - [x] Confusion Matrix
  - [x] Xử lý dự đoán unclassified
  - [x] Xử lý tập đánh giá thiếu lớp

- [x] Xây dựng chương trình so sánh
  - [x] So sánh Baseline với LR1
  - [x] So sánh Baseline với LR1B
  - [x] So sánh Baseline với LR2
  - [x] Xây dựng phép so sánh ảnh hưởng company_ad
  - [x] Xây dựng phép so sánh ảnh hưởng nhãn yếu
  - [x] Xây dựng chức năng đánh giá theo nguồn
  - [x] Phân tích ngưỡng tin cậy 0,5
  - [x] Phân tích ngưỡng tin cậy 0,7
  - [x] Phân tích ngưỡng tin cậy 0,9
  - [x] Xây dựng chức năng xuất báo cáo JSON

- [x] Xây dựng 18 trường hợp kiểm thử
- [x] Chạy thành công chương trình đánh giá trong Docker
- [x] Đánh giá 4 mô hình trên 12 mẫu test giả lập
- [x] Thực hiện 5 phép so sánh mô hình
- [x] Kiểm tra điều kiện huấn luyện thực tế
- [x] Xác nhận 277 ứng viên nhãn yếu
- [ ] Xác nhận kết quả pytest
- [ ] Xác nhận kiểm thử End-to-End
- [ ] Kiểm thử hồi quy toàn bộ Owner Score
- [ ] Hoàn thiện tập nhãn thủ công
- [ ] Huấn luyện trên dữ liệu thật
- [ ] Đánh giá trên tập test thực tế
- [ ] Kiểm chứng hiệu quả của nhãn yếu
- [ ] Xác nhận Logistic Regression tốt hơn baseline
- [ ] Lựa chọn mô hình và ngưỡng bằng validation độc lập

- [ ] Xác nhận kiểm thử hồi quy toàn bộ module AI
- [ ] Thống nhất quy tắc gán nhãn với nhóm
- [ ] Triển khai Label Studio
- [ ] Gán nhãn thủ công 200 mẫu
- [ ] Nhập và kiểm tra dữ liệu đã gán nhãn thực tế
- [ ] Thống kê phân bố 4 lớp
- [ ] Hoàn thiện tập dữ liệu huấn luyện

- [ ] Thống nhất định nghĩa 4 nhóm người đăng
- [ ] Xử lý dữ liệu gán nhãn từ Label Studio
- [x] Xây dựng baseline Owner Score chỉ dùng từ khóa
- [x] Xây dựng đặc trưng hành vi người đăng
- [x] Xây dựng đặc trưng nội dung tin đăng
- [x] Xây dựng cơ chế khai thác company_ad làm ứng viên nhãn yếu (chưa kiểm chứng chất lượng nhãn)
- [x] Xây dựng cơ chế chia train/test theo cụm người đăng (chưa chia tập nhãn thật)
- [ ] Huấn luyện mô hình Logistic Regression
- [x] Xây dựng cách tính Owner Score theo thang điểm 0-100
- [x] Xây dựng cơ chế giải thích kết quả phân loại
- [ ] Đánh giá Precision, Recall và F1 theo từng nhóm
- [ ] So sánh Logistic Regression với baseline từ khóa
- [ ] Lưu mô hình và phiên bản mô hình

### 4.4. Tích hợp AI với hệ thống


#### Commit 21 - Xây dựng AI Service bằng FastAPI

- [x] Xây dựng api_schemas.py
  - [x] ExtractRequest
  - [x] ExtractResponse
  - [x] ScoreFeatures
  - [x] ScoreRequest
  - [x] ScoreResponse
  - [x] HealthResponse
  - [x] Kiểm tra kiểu dữ liệu nghiêm ngặt
  - [x] Hỗ trợ giá trị null
  - [x] Giới hạn số lượng tiêu đề
  - [x] Giới hạn độ dài văn bản

- [x] Xây dựng model_registry.py
  - [x] Chế độ Keyword Baseline mặc định
  - [x] Hỗ trợ tải Logistic Regression
  - [x] Hỗ trợ LR1, LR1B và LR2
  - [x] Kiểm tra metadata mô hình
  - [x] Kiểm tra phiên bản thư viện
  - [x] Kiểm tra trùng lặp nhóm train/test
  - [x] Fingerprint định danh phiên bản triển khai
  - [x] Xử lý cấu hình mô hình không hợp lệ

- [x] Xây dựng main.py
  - [x] Khởi tạo ứng dụng FastAPI
  - [x] Quản lý vòng đời ứng dụng
  - [x] GET /health
  - [x] POST /extract
  - [x] POST /score
  - [x] Swagger UI
  - [x] OpenAPI Schema

- [x] Tích hợp pipeline bóc tách thông tin
  - [x] Regex
  - [x] Underthesea
  - [x] Evidence Validation cục bộ
  - [x] Chuẩn hóa bốn trường theo hợp đồng ETL
  - [x] Kiểm tra giới hạn kiểu dữ liệu DW
  - [x] Bổ sung che số điện thoại
  - [x] Không trả thông tin cá nhân ngoài hợp đồng

- [x] Tích hợp Owner Score
  - [x] Sử dụng Keyword Baseline
  - [x] Xây dựng cơ chế tải Logistic Regression
  - [x] Trả kết quả null khi baseline thiếu căn cứ
  - [x] Trả Owner Score từ 0 đến 100
  - [x] Trả lý do dự đoán
  - [x] Trả tên và phiên bản mô hình

- [x] Xử lý lỗi HTTP 422
- [x] Xử lý lỗi HTTP 503
- [x] Không trả nội dung nhạy cảm trong thông báo lỗi
- [x] Cập nhật requirements.txt
- [x] Bổ sung httpx
- [x] Xây dựng bộ kiểm thử API
- [x] Build Docker Image htkdtm-ai-api:local
- [x] Kiểm thử API
- [x] Kiểm thử hồi quy toàn bộ AI
- [x] Xác nhận khởi động Uvicorn
- [x] Kiểm tra GET /health
- [x] Kiểm tra POST /extract
- [x] Kiểm tra POST /score
- [x] Kiểm tra Swagger UI
- [x] Cập nhật docs/api-ai.md

Các nội dung còn phụ thuộc:

- [ ] Hoàn thiện gán nhãn thủ công
- [ ] Huấn luyện Logistic Regression thực tế
- [ ] Đánh giá mô hình trên dữ liệu thật
- [ ] Lựa chọn mô hình bằng validation độc lập
- [ ] Triển khai Logistic Regression thực tế
- [x] Tích hợp Docker Compose với ETL
- [x] Kiểm thử End-to-End với PostgreSQL thử nghiệm (dữ liệu giả lập, rollback)
- [ ] Tích hợp Gemini thật nếu đủ điều kiện


#### Commit 22 - Docker Compose và tích hợp ETL

- [x] Xây dựng Dockerfile và .dockerignore cho AI Service
- [x] Đóng gói AI Service và khai báo service api trong Docker Compose
- [x] Cấu hình Healthcheck, AI_API_PORT và AI_API_URL
- [x] Tích hợp với AIClient của ETL
- [x] Xây dựng etl/ai_smoke.py
- [x] Kiểm tra bổ sung trường thiếu và bảo toàn trường đã có
- [x] Kiểm tra bỏ qua tin đủ thông tin
- [x] Kiểm tra Owner Score và trường hợp không đủ căn cứ
- [x] Kiểm tra chế độ vô hiệu hóa AI và xử lý lỗi HTTP 503
- [x] Kiểm thử HTTP Integration: 6/6 PASS (xác nhận lại tại commit 24)

#### Commit 23 - Kiểm thử End-to-End

- [x] Xây dựng etl/ai_e2e.py
- [x] Khởi tạo PostgreSQL thử nghiệm độc lập, không dùng kho chính
- [x] Tạo dữ liệu RAW giả lập, chạy ETL và gọi HTTP API thật
- [x] Kiểm tra fact_listing, dim_poster, dim_model và fact_owner_score
- [x] Kiểm tra đặc trưng hành vi, ETL Watermark và Quality Log
- [x] Kiểm tra nạp tăng dần và không sinh bản ghi trùng trong kịch bản thử nghiệm
- [x] Kiểm tra true_group không bị tự động điền
- [x] Rollback giao dịch và xác nhận bằng kết nối độc lập
- [x] Xây dựng tài liệu bàn giao ai-handover.md
- [x] Kiểm thử PostgreSQL End-to-End: PASS (xác nhận lại tại commit 24)

#### Commit 24 - Sửa lỗi tích hợp sau khi merge

- [x] Đồng bộ nhánh nhóm đến 7bbbd00
- [x] Chạy lại 05_ops.sql, 06_crm.sql và 07_bi_views.sql
- [x] Cập nhật dependency backend; pip check không phát hiện xung đột
- [x] Đồng bộ kỳ vọng metadata trong ai_smoke.py và ai_e2e.py
- [x] Giữ nguyên tên mô hình API; kiểm tra hàm dw_model() của ETL
- [x] AIClient: 5/5 PASS
- [x] HTTP Integration: 6/6 PASS
- [x] PostgreSQL End-to-End: PASS
- [x] Không phát sinh lỗi API thật trong các bài kiểm thử
- [x] Rollback thành công; không để lại bản ghi thử nghiệm
- [x] Push commit e3a5d92 lên nhánh cá nhân

#### Commit 25 - Hoàn thiện tiến độ và tài liệu

- [x] Cập nhật trạng thái tích hợp Underthesea
- [x] Cập nhật trạng thái extraction_metrics.py và evaluate_extraction.py
- [x] Cập nhật tiến độ Docker Compose và End-to-End
- [x] Giải trình Gemini và Instructor; phân biệt Mock API và dịch vụ thật
- [x] Bổ sung kết quả thực nghiệm tích hợp
- [ ] Đồng bộ ai-handover.md và api-ai.md với tiến độ mới
- [ ] Commit và push tài liệu lên nhánh cá nhân

#### Công việc còn lại của Phase 4

- [ ] Dựng Label Studio, thống nhất quy tắc với nhóm và hoàn thành gán nhãn khoảng 200 mẫu người đăng
- [ ] Hoàn thiện tập đánh giá bóc tách thông tin
- [ ] Huấn luyện Logistic Regression trên nhãn thật
- [ ] Đánh giá Precision, Recall và F1 trên nhãn thật
- [ ] So sánh Logistic Regression với Keyword Baseline và kiểm chứng hiệu quả nhãn yếu
- [ ] Lựa chọn mô hình bằng validation phù hợp, độc lập với tập test cuối
- [ ] Triển khai mô hình Logistic Regression thật và kiểm thử tích hợp sau triển khai
- [ ] Tích hợp Gemini API và Instructor nếu đáp ứng điều kiện sử dụng và bảo vệ dữ liệu

### 4.5. Kết quả thực nghiệm

#### Dữ liệu thực tế

| Chỉ tiêu | Số lượng |
|---|---:|
| Tổng số tin đăng | 9.630 |
| Tin đăng Phongtro123 | 4.999 |
| Tin đăng Chợ Tốt | 4.631 |
| Tin đăng có tiêu đề | 9.630 |
| Bản ghi người đăng | 4.675 |
| Người đăng chưa xác định nhóm | 4.675 |
| Dữ liệu RAW trên máy thực nghiệm | 0 |

#### So sánh độ bao phủ Regex giữa commit 08 và 09

| Trường thông tin | Commit 08 | Commit 09 |
|---|---:|---:|
| Giá thuê cố định | 639 (6,64%) | 2.158 (22,41%) |
| Diện tích | 1.821 (18,91%) | 1.821 (18,91%) |
| Loại bất động sản | 5.843 (60,67%) | 5.843 (60,67%) |
| Số phòng ngủ | 1.113 (11,56%) | 1.113 (11,56%) |

#### Kết quả đánh giá bóc tách giá thuê - Commit 09

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng số tin đăng thực nghiệm | 9.630 |
| Giá cố định bóc tách được | 2.158 |
| Khoảng giá bóc tách được | 88 |
| Giá cố định khớp với DW | 2.069 |
| Giá cố định không khớp với DW | 89 |
| Tỷ lệ khớp với DW | 95,88% |
| Tỷ lệ không khớp với DW | 4,12% |
| Số giá cố định bóc tách tăng thêm | 1.519 |
| Mức tăng độ bao phủ | 15,77 điểm phần trăm |
| Số lượng giá bóc tách so với commit 08 | 3,38 lần |

#### Kết quả thực nghiệm Commit 13 - Gemini Dry Run

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng số tin đăng | 9.630 |
| Số tin xử lý thành công | 9.630 |
| Số tin không còn trường cần xem xét bổ sung | 80 |
| Số tin còn trường cần xem xét bổ sung | 9.550 |
| Số tin đủ điều kiện xử lý tầng 3 | 629 |
| Số tin còn thiếu nhưng không có bằng chứng | 8.921 |
| Tỷ lệ ứng viên xử lý tầng 3 | 6,53% |
| Mức giảm lượt gọi API dự kiến | 93,47% |
| Số lượt gọi API dự kiến giảm | 9.001 |
| Thời gian xử lý | 43,91 giây |
| Tốc độ trung bình | 219,3 tin/giây |
| Số lỗi xử lý | 0 |
| Số lần gọi Gemini thực tế | 0 |
| Số yêu cầu gửi ra bên ngoài | 0 |

**Thống kê theo trường thông tin:**

| Trường thông tin | Còn thiếu đủ điều kiện xem xét | Có bằng chứng |
|---|---:|---:|
| Giá thuê | 7.384 | 512 |
| Diện tích | 7.749 | 0 |
| Loại bất động sản | 1.581 | 100 |
| Số phòng ngủ | 8.262 | 25 |
| Tổng lượt trường | 24.976 | 637 |

**Nhận xét:**

- Hoàn thành thực nghiệm Dry Run trên toàn bộ dữ liệu DW.
- Không phát sinh lỗi xử lý.
- Xây dựng schema và cơ chế kiểm thử tầng 3 bằng Mock API.
- Xây dựng cơ chế lựa chọn trường còn thiếu và kiểm tra
  bằng chứng trước khi chuẩn bị yêu cầu xử lý.
- Chỉ có 629/9.630 tin đăng đủ điều kiện xử lý tầng 3,
  tương ứng 6,53%.
- Mức giảm lượt gọi API dự kiến đạt 93,47% nếu mỗi
  tin đủ điều kiện tương ứng với một lượt gọi.
- Không gửi dữ liệu tin đăng đến dịch vụ bên ngoài.

**Hạn chế:**

- Chưa tích hợp Gemini API và Instructor trực tiếp.
- Tỷ lệ 6,53% là tỷ lệ ứng viên xử lý, không phải
  tỷ lệ gọi Gemini thực tế.
- Chưa kiểm chứng đầy đủ sự tương ứng về ngữ nghĩa
  giữa giá trị trích xuất và bằng chứng.
- Chưa đánh giá Accuracy, Precision, Recall hoặc F1.
- Dữ liệu thực nghiệm chỉ bao gồm tiêu đề tin đăng.
- Kho dữ liệu RAW chưa có bản ghi.

**Nhận xét:**

Sau khi cải tiến Regex, độ bao phủ bóc tách giá thuê
cố định tăng từ 6,64% lên 22,41%. Số lượng giá thuê
bóc tách được tăng 3,38 lần so với phiên bản trước.

Trong 2.158 giá thuê cố định được bóc tách, có 2.069
giá khớp với dữ liệu DW, đạt tỷ lệ 95,88%.

Độ bao phủ của các trường diện tích, loại hình bất
động sản và số phòng ngủ không thay đổi.

**Lưu ý:**

- Kết quả thực nghiệm hiện tại chỉ dựa trên tiêu đề
  tin đăng, chưa bao gồm toàn bộ nội dung văn bản thô.
- Độ bao phủ không đồng nghĩa với độ chính xác.
- Tỷ lệ khớp với DW là chỉ số đối chiếu tham khảo,
  không thay thế Accuracy, Precision, Recall hoặc F1
  trên tập dữ liệu gán nhãn chuẩn.
- Chưa thể sử dụng nhóm người đăng trong DW làm
  nhãn chuẩn để huấn luyện Owner Score.

---

#### Kết quả thực nghiệm Commit 16 - Owner Dataset

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng bản ghi người đăng | 4.675 |
| Bản ghi đủ điều kiện | 4.650 |
| Bản ghi không đủ điều kiện | 25 |
| Số cụm đủ điều kiện | 4.644 |
| Bản ghi đủ điều kiện từ Chợ Tốt | 1.245 |
| Bản ghi đủ điều kiện từ Phongtro123 | 3.405 |
| Số mẫu mục tiêu | 200 |
| Số mẫu xuất thành công | 200 |
| Mẫu Chợ Tốt | 100 |
| Mẫu Phongtro123 | 100 |
| Số cụm duy nhất trong tập mẫu | 200 |
| Số mẫu chưa có mã cụm | 0 |
| Nhãn thủ công | 0 |
| Random seed | 42 |

**Nhận xét:**

- Hoàn thành chương trình chuẩn bị dữ liệu Owner Score.
- Tỷ lệ bản ghi đủ điều kiện đạt 99,47%.
- Đáp ứng 100% số mẫu mục tiêu.
- Cân bằng số mẫu giữa hai nguồn.
- Không trùng cụm người đăng trong tập mẫu.
- Bảo toàn các đặc trưng hành vi phục vụ huấn luyện.
- Tương thích cấu trúc đầu vào API /score.
- Không tự động sử dụng company_ad làm nhãn chuẩn.

**Hạn chế:**

- Dữ liệu hiện tại chỉ sử dụng tiêu đề từ DW.
- Chưa hoàn thành gán nhãn thủ công.
- Chưa xác định phân bố 4 nhóm người đăng.
- Chưa kiểm chứng đầy đủ độ chính xác của mã cụm.
- Chưa đánh giá khả năng phân loại của mô hình.


#### Kết quả thực nghiệm Commit 17 - Owner Score Baseline

**Thông tin mô hình:**

- Model name: owner_score_baseline
- Model version: 0.1
- Phương pháp: Keyword-based classification
- Chỉ sử dụng đặc trưng từ khóa trong tiêu đề.

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng bản ghi người đăng | 4.675 |
| Bản ghi đủ điều kiện | 4.650 |
| Bản ghi không đủ điều kiện | 25 |
| Số cụm đủ điều kiện | 4.644 |
| Bản ghi phân loại được | 753 |
| Bản ghi chưa phân loại | 3.897 |
| Độ bao phủ phân loại | 16,19% |
| Độ bao phủ trên toàn bộ DW | 16,11% |
| Thời gian xử lý baseline | 0,25 giây |
| Số nhãn thủ công sử dụng | 0 |
| Số thao tác ghi PostgreSQL | 0 |
| Số yêu cầu API bên ngoài | 0 |

**Phân bố kết quả dự đoán:**

| Nhóm | Số lượng | Tỷ lệ |
|---|---:|---:|
| Chính chủ | 590 | 12,69% |
| Môi giới | 0 | 0% |
| Pass phòng | 163 | 3,51% |
| Vận hành chung cư mini | 0 | 0% |
| Chưa phân loại | 3.897 | 83,81% |

**Kết quả theo nguồn:**

| Nhóm | Phongtro123 | Chợ Tốt |
|---|---:|---:|
| Chính chủ | 425 | 165 |
| Môi giới | 0 | 0 |
| Pass phòng | 108 | 55 |
| Vận hành mini | 0 | 0 |
| Chưa phân loại | 2.872 | 1.025 |
| Tổng | 3.405 | 1.245 |
| Độ bao phủ | 15,65% | 17,67% |

**Nguyên nhân chưa phân loại:**

- Thiếu tín hiệu từ khóa: 3.895 bản ghi.
- Tín hiệu mâu thuẫn: 2 bản ghi.
- Tiêu đề trống sau chuẩn hóa: 0.
- Tín hiệu hỗ trợ không qua trung gian: 14 bản ghi.
- Số lượt từ khóa bị phủ định: 1.

**Thống kê Owner Score:**

- Số bản ghi được chấm điểm: 753.
- Điểm thấp nhất: 20.
- Điểm cao nhất: 90.
- Điểm trung bình: 74,85.

**Nhận xét:**

Baseline có tốc độ xử lý nhanh, cơ chế phân loại
đơn giản và có khả năng giải thích kết quả.

Tuy nhiên, độ bao phủ chỉ đạt 16,19%.
Mô hình chưa nhận diện được nhóm môi giới
và vận hành chung cư mini trên tập dữ liệu hiện tại.

Kết quả cho thấy hạn chế của việc chỉ sử dụng từ khóa
trong tiêu đề, đồng thời tạo cơ sở để nghiên cứu
đặc trưng hành vi và mô hình Logistic Regression.

**Hạn chế:**

- Chưa có dữ liệu gán nhãn thủ công để đánh giá.
- Chưa xác định Precision, Recall, F1 thực tế.
- Không coi độ bao phủ là độ chính xác.
- Chưa khai thác đặc trưng hành vi người đăng.
- Chưa khai thác company_ad làm nhãn yếu.
- Chưa sử dụng đầy đủ nội dung RAW.
- Owner Score là điểm quy tắc, không phải xác suất.
- Tại commit 17, baseline chưa tích hợp vào FastAPI và ETL (đã thực hiện ở commit 21–24).


#### Kết quả thực nghiệm Commit 18 - Feature Engineering

**Thông tin phiên bản:**

- Feature version: 1.0
- Số đặc trưng đầy đủ: 24.
- Số đặc trưng dùng nhãn yếu: 22.

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng bản ghi người đăng | 4.675 |
| Bản ghi đủ điều kiện | 4.650 |
| Số cụm đủ điều kiện | 4.644 |
| Vector hợp lệ | 4.650 |
| Vector không hợp lệ | 0 |
| Tổng giá trị đặc trưng | 111.600 |
| Thời gian xử lý | 0,6 giây |
| Mô hình đã huấn luyện | 0 |
| Thao tác ghi PostgreSQL | 0 |
| Yêu cầu API bên ngoài | 0 |

**Thống kê dữ liệu thiếu:**

| Đặc trưng | Số bản ghi thiếu | Tỷ lệ |
|---|---:|---:|
| n_listings | 0 | 0% |
| n_locations | 0 | 0% |
| n_property_types | 0 | 0% |
| source_active_ads | 4.621 | 99,38% |
| company_ad | 3.405 | 73,23% |

Đặc trưng source_active_ads_log có phương sai bằng 0
trên tập DW hiện tại.

**Thống kê đặc trưng nội dung:**

| Tín hiệu | Số bản ghi |
|---|---:|
| Chính chủ | 592 |
| Môi giới mạnh | 0 |
| Pass phòng | 165 |
| Vận hành mini mạnh | 0 |
| Không qua trung gian | 14 |
| Đề cập môi giới | 18 |
| Đề cập vận hành | 42 |
| Đề cập tìm thuê | 12 |
| Từ khóa bị phủ định | 1 |

**Thống kê tương đồng văn bản:**

- Số tiêu đề trung bình: 1,3011.
- Độ dài tiêu đề trung bình: 12,4576 token.
- Bản ghi có nhiều tiêu đề: 735 (15,81%).
- Bản ghi tính được độ tương đồng: 735.
- Bản ghi có max Jaccard >= 0,8: 60.
- Tỷ lệ tương đồng cao: 8,16% trên 735 bản ghi.

**Thống kê company_ad:**

| Nguồn | True | False | Missing |
|---|---:|---:|---:|
| Chợ Tốt | 338 | 907 | 0 |
| Phongtro123 | 0 | 0 | 3.405 |

**Kết quả chuẩn bị nhãn yếu:**

| Chỉ tiêu | Kết quả |
|---|---:|
| Cụm dành riêng cho gán nhãn thủ công | 200 |
| Ứng viên company_ad=true ban đầu | 338 |
| Loại do thuộc tập thủ công | 24 |
| Loại do mâu thuẫn từ khóa | 37 |
| Ứng viên nhãn yếu được xuất | 277 |
| Số cụm nhãn yếu duy nhất | 277 |
| Trùng cụm với tập thủ công | 0 |
| Trùng người đăng với tập thủ công | 0 |

File owner_weak.json đã được xuất thành công.

**Nhận xét:**

- Hoàn thành bộ đặc trưng hành vi và nội dung.
- Hoàn thành quy trình chuẩn bị ứng viên nhãn yếu.
- Phát hiện hạn chế về mức độ đầy đủ của dữ liệu.
- Đặc trưng tương đồng chỉ khả dụng trên một phần dữ liệu.
- Giữ riêng tập gán nhãn thủ công để hạn chế rò rỉ.

**Hạn chế:**

- Chưa kiểm chứng độ chính xác của nhãn yếu.
- Nhãn yếu chỉ thuộc một lớp môi giới.
- Chưa đủ nhãn để huấn luyện bốn lớp.
- Chưa đánh giá Precision, Recall và F1 thực tế.
- company_ad phụ thuộc nguồn dữ liệu.
- Chưa sử dụng nội dung RAW đầy đủ.


#### Kết quả thực nghiệm Commit 19 - Logistic Regression

**Môi trường thực nghiệm:**

- Docker Linux.
- Python 3.11.
- SciPy 1.16.3.
- Scikit-learn.
- Docker Image: htkdtm-owner-ml:local.

**Dữ liệu thử nghiệm:**

- 48 mẫu giả lập thuộc 4 lớp.
- 36 mẫu train.
- 12 mẫu test.
- 8 mẫu nhãn yếu giả lập bổ sung cho LR2.
- Random seed: 42.

| Chỉ tiêu | LR1 | LR1B | LR2 |
|---|---:|---:|---:|
| Đặc trưng đầu vào | 24 | 22 | 22 |
| Đặc trưng giữ lại | 11 | 10 | 10 |
| Đặc trưng bị loại | 13 | 12 | 12 |
| Mẫu train chính | 36 | 36 | 36 |
| Mẫu nhãn yếu | 0 | 0 | 8 |
| Tổng mẫu train | 36 | 36 | 44 |
| Số vòng lặp hội tụ | 12 | 11 | 12 |
| Accuracy giả lập | 100% | 100% | 100% |
| Macro F1 giả lập | 100% | 100% | 100% |

**Kiểm chứng trọng số LR2:**

- Số mẫu môi giới trong train: 17.
- Trọng số cơ sở mỗi mẫu nhãn yếu: 0,25.
- Tổng trọng số cơ sở nhãn yếu: 2,0.
- Tổng trọng số hiệu dụng của mỗi lớp: 9,0.

**Kết quả dự đoán minh họa:**

| Mô hình | Nhóm dự đoán | Owner Score |
|---|---|---:|
| LR1 | van_hanh_mini | 0,96 |
| LR1B | van_hanh_mini | 1,12 |
| LR2 | van_hanh_mini | 0,88 |

**Nhận xét:**

- Cả ba cấu hình Logistic Regression hội tụ thành công.
- VarianceThreshold loại bỏ đặc trưng không có phương sai.
- StandardScaler hoạt động trên dữ liệu huấn luyện.
- Cơ chế kiểm soát trọng số nhãn yếu hoạt động đúng.
- Chương trình trả xác suất, Owner Score và lý do dự đoán.
- Docker Linux cung cấp môi trường thực thi thay thế Windows.

**Hạn chế:**

- Kết quả chỉ được xác nhận trên dữ liệu giả lập.
- Chưa huấn luyện trên dữ liệu thật.
- Chưa chứng minh hiệu quả của nhãn yếu.
- Chưa so sánh chất lượng với Keyword Baseline.
- Chưa có file mô hình thực tế.
- Nguyên nhân lỗi import SciPy trên Windows chưa được xác định.


#### Kết quả thực nghiệm Commit 20 - Đánh giá Owner Score

**Môi trường thực nghiệm:**

- Docker Linux.
- Python 3.11.
- Docker Image: htkdtm-owner-ml:local.

**Dữ liệu thử nghiệm:**

- 48 mẫu giả lập.
- 36 mẫu train.
- 12 mẫu test.
- Mỗi lớp có 3 mẫu test.
- 8 mẫu nhãn yếu giả lập bổ sung cho LR2.
- 4 mô hình được đánh giá.
- 5 phép so sánh mô hình.
- Thời gian chạy demo: 0,0492 giây.

**Kết quả đánh giá trên dữ liệu giả lập:**

| Chỉ tiêu | Baseline | LR1 | LR1B | LR2 |
|---|---:|---:|---:|---:|
| Số mẫu test | 12 | 12 | 12 | 12 |
| Dự đoán đúng | 12 | 12 | 12 | 12 |
| Accuracy | 100% | 100% | 100% | 100% |
| Macro Precision | 100% | 100% | 100% | 100% |
| Macro Recall | 100% | 100% | 100% | 100% |
| Macro F1 | 100% | 100% | 100% | 100% |
| Coverage | 100% | 100% | 100% | 100% |

**Kết quả phân tích ngưỡng tin cậy:**

| Ngưỡng | LR1 | LR1B | LR2 |
|---|---:|---:|---:|
| 0,5 | 100% | 100% | 100% |
| 0,7 | 100% | 100% | 100% |
| 0,9 | 100% | 100% | 100% |

Các giá trị trong bảng là Classification Coverage
trên tập dữ liệu giả lập.

**Kết quả so sánh:**

- Chênh lệch Accuracy giữa các mô hình: 0 điểm phần trăm.
- Chênh lệch Macro F1: 0 điểm phần trăm.
- Chênh lệch Coverage: 0 điểm phần trăm.
- Chưa chứng minh được ưu thế của Logistic Regression.
- Chưa chứng minh được hiệu quả bổ sung nhãn yếu.

**Kiểm tra điều kiện huấn luyện thực tế:**

| Chỉ tiêu | Kết quả |
|---|---:|
| Cụm dành cho gán nhãn thủ công | 200 |
| Nhãn thủ công đã xác nhận | 0 |
| Ứng viên nhãn yếu | 277 |
| Số nhãn tối thiểu mỗi lớp để chạy pilot | 5 |
| owner_gold.json tồn tại | False |
| Đủ điều kiện huấn luyện pilot | False |
| Đủ điều kiện huấn luyện LR2 | False |
| Mô hình thực tế đã huấn luyện | 0 |

**Nhận xét:**

- Hoàn thành chương trình đánh giá và so sánh mô hình.
- Hoàn thành thực nghiệm kỹ thuật trên dữ liệu giả lập.
- Chương trình hoạt động trong môi trường Docker Linux.
- Các chỉ số đánh giá được tổng hợp theo đúng cấu trúc.
- Cơ chế kiểm tra điều kiện huấn luyện hoạt động đúng.

**Hạn chế:**

- Dữ liệu giả lập có đặc điểm phân lớp rõ ràng.
- Chưa có tập nhãn thủ công thực tế.
- Chưa đánh giá được chất lượng mô hình trên dữ liệu thật.
- Chưa kiểm chứng hiệu quả của nhãn yếu.
- Chưa lựa chọn được ngưỡng tin cậy triển khai.
- Không sử dụng mô hình demo cho dữ liệu thực tế.


#### Kết quả thực nghiệm Commit 21 - FastAPI AI Service

**Môi trường thực nghiệm:**

- Docker Linux.
- Python 3.11.
- FastAPI.
- Uvicorn.
- Pydantic.
- Docker Image: htkdtm-ai-api:local.
- API Version: 0.1.0.
- Địa chỉ phát triển: http://127.0.0.1:8001.

**Kết quả kiểm thử:**

| Hạng mục | Kết quả |
|---|---|
| Build Docker Image | PASS |
| Khởi động AI Service | PASS |
| GET /health | PASS |
| POST /extract | PASS |
| POST /score | PASS |
| Phân loại bốn nhóm người đăng | PASS |
| Từ chối phân loại khi thiếu căn cứ | PASS |
| Kiểm tra dữ liệu đầu vào | PASS |
| Xử lý lỗi API | PASS |
| Swagger UI | PASS |
| Kiểm thử tự động | PASS |
| Kiểm thử hồi quy | PASS |

**Cấu hình mô hình hiện tại:**

| Thông số | Giá trị |
|---|---|
| Service | htkdtm-ai |
| API Version | 0.1.0 |
| Extraction Mode | M3_verified_local |
| Score Mode | baseline |
| Model Name | owner_score_baseline |
| Model Version | 0.1 |
| Trained Model Loaded | False |
| Gemini Enabled | False |

**Kết quả đạt được:**

- Hoàn thành đóng gói các module AI thành HTTP API.
- Đảm bảo cấu trúc phản hồi tương thích hợp đồng ETL.
- Hỗ trợ bóc tách bốn trường thông tin tin đăng.
- Hỗ trợ phân loại bốn nhóm người đăng.
- Hỗ trợ tính Owner Score và giải thích kết quả.
- Không ép phân loại khi baseline thiếu căn cứ.
- Xây dựng cơ chế quản lý và tải mô hình Logistic Regression.
- Đảm bảo kiểm tra kiểu dữ liệu đầu vào.
- Hạn chế lộ thông tin cá nhân trong phản hồi và lỗi API.
- Xây dựng tài liệu API tự động bằng Swagger.
- Khắc phục trở ngại thực thi Machine Learning trên Windows
  bằng môi trường Docker Linux.

**Hạn chế:**

- Chưa có mô hình Logistic Regression huấn luyện thực tế.
- Chưa tích hợp Gemini API thật.
- Tại commit 21, chưa kiểm thử tích hợp trực tiếp với ETL hoặc ghi Owner Score vào PostgreSQL; đã kiểm chứng trên môi trường thử nghiệm ở commit 24 (xem kết quả bên dưới).
- Chưa đánh giá hiệu năng API dưới tải lớn.

#### Kết quả thực nghiệm tích hợp - Commit 22, 23 và 24

**Môi trường:** Windows host; Python 3.11.9; pytest 8.3.4; AI Service trong Docker Linux, FastAPI/Uvicorn; PostgreSQL PostGIS 16-3.4. API version 0.1.0; host API tại 127.0.0.1:8001. PostgreSQL thử nghiệm riêng trên cổng 55432. Kết quả ghi nhận từ log kiểm thử commit 24 sau khi đồng bộ bản sửa lỗi của nhóm trưởng ngày 14/12/2026.

**Cập nhật cơ sở dữ liệu chính:**

| Chỉ tiêu | Kết quả |
|---|---|
| 05_ops.sql | Thành công |
| 06_crm.sql | Thành công |
| 07_bi_views.sql | Thành công |
| Số view trong schema ops | 1 |
| Số view trong schema dw | 12 |
| Số tin đăng trong DW | 9.630 |
| Số bản ghi RAW | 0 |
| pip check | No broken requirements found |

Không chạy ETL --full vì kho chính trên máy kiểm thử đang sử dụng DW snapshot, không có dữ liệu RAW.

**Kết quả kiểm thử:**

| Hạng mục | Kết quả | Thời gian |
|---|---|---:|
| AIClient Unit Test | 5/5 PASS | 0,72 giây |
| HTTP Integration Smoke Test | 6/6 PASS | 0,2848 giây |
| PostgreSQL End-to-End | PASS | 0,4659 giây |

Số lỗi API thật trong smoke test và E2E bằng 0. Ba cảnh báo HTTP 503 ở smoke test là lỗi giả lập chủ động để kiểm tra khả năng xử lý lỗi. Smoke test sử dụng HTTP thật nhưng mô phỏng SQL; E2E thực thi SQL trên PostgreSQL thử nghiệm thật, thay thế ngữ cảnh kết nối để kiểm soát giao dịch và rollback.

**Kết quả hai lượt ETL:**

| Chỉ tiêu | Lượt 1 | Lượt 2 |
|---|---:|---:|
| Tin được nạp | 2 | 0 |
| Tin bị loại | 0 | 0 |
| Tin được AI bổ sung | 2 | 0 |
| Cập nhật hoạt động | 2 | 0 |
| Gộp người đăng | 2 | 0 |
| Cập nhật đặc trưng hành vi | 2 | 0 |
| Người đăng được chấm điểm | 1 | 0 |
| Lỗi AI | 0 | 0 |

Watermark bằng 2, khớp raw_id lớn nhất. Quality Log ghi nhận 2 tin có giá, 0 tin thiếu giá. Lượt thứ hai không nạp lại dữ liệu cũ trong kịch bản này.

**Kết quả bóc tách và Owner Score:**

| Trường | Tin giả lập 1 | Tin giả lập 2 |
|---|---|---|
| Giá thuê (VNĐ/tháng) | 3.500.000 | 3.500.000 |
| Diện tích (m2) | 25 | 25 |
| property_type_key | 4 (phòng trọ) | 4 (phòng trọ) |
| Số phòng ngủ | 1 | 1 |
| Giá trên m2 (VNĐ) | 140.000 | 140.000 |
| Nhóm trong DW | chinh_chu | chua_xac_dinh |
| Owner Score | 90 | Không ghi điểm |

Phân loại 1/2 người đăng, từ chối phân loại 1/2. true_group của bản ghi điểm vẫn là null. Không biến dự đoán thành nhãn thủ công.

**Metadata mô hình theo đề cương:**

| Tên API | Tên DW | Phiên bản DW |
|---|---|---|
| owner_score_baseline | keyword_baseline | owner_score_baseline@0.1 |
| owner_score_logistic | owner_score | `owner_score_logistic@<model_version>` |

Quy ước Baseline đã được xác nhận bằng smoke test và E2E. Quy ước Logistic Regression được xây dựng trong ETL nhưng chưa được kiểm chứng với mô hình huấn luyện trên nhãn thật. Hàm dw_model() chịu trách nhiệm ánh xạ, không đổi tên mô hình ở API. ops.v_lead_candidates ưu tiên owner_score và dùng keyword_baseline khi chưa có điểm từ mô hình chính.

**Kiểm chứng rollback:**

| Bảng | Trước test | Trong test | Sau rollback |
|---|---:|---:|---:|
| raw.listing_raw | 0 | 2 | 0 |
| raw.listing_seen | 0 | 2 | 0 |
| dw.dim_poster | 0 | 2 | 0 |
| dw.dim_model | 0 | 1 | 0 |
| dw.fact_listing | 0 | 2 | 0 |
| dw.fact_owner_score | 0 | 1 | 0 |
| dw.dim_location | 0 | 1 | 0 |
| dw.dim_time | 730 | 730 | 730 |
| ops.etl_watermark | 0 | 2 | 0 |
| ops.quality_log | 0 | 12 | 0 |
| ops.contact | 0 | 0 | 0 |

- rollback_verified: true.
- persistent_test_rows: 0.
- Container PostgreSQL thử nghiệm đã được dừng; không sử dụng kho chính trong E2E.

**Kết luận:** Kiểm thử xác nhận tính tương thích kỹ thuật của AI Service, ETL và PostgreSQL trên các kịch bản giả lập đã xây dựng. Không khẳng định độ chính xác trên dữ liệu thật, khả năng chịu tải hoặc hành vi commit giao dịch mặc định từ kết quả E2E này. AI Service vẫn chạy M3_verified_local và Keyword Baseline 0.1, chưa tải Logistic Regression thật và chưa gọi Gemini.

### Commit 26 – Owner Score Labeling

- [x] Triển khai Label Studio bằng Docker.
- [x] Import 200 mẫu dữ liệu thực tế.
- [x] Gán nhãn có AI hỗ trợ.
- [x] Submit và export 200 mẫu.
- [x] Kiểm tra tính hợp lệ của annotation.
- [x] Tạo tập owner_gold.json.
- [x] Kiểm tra training readiness.
- [ ] Bổ sung Gold Label cho lớp môi giới.
- [ ] Bổ sung Gold Label cho lớp vận hành mini.
- [ ] Kiểm chứng độc lập tập kiểm thử.
- [ ] Huấn luyện Logistic Regression trên dữ liệu thực tế.

**Kết quả:** 34 Gold Label hợp lệ, 166 mẫu không đủ căn cứ, 277 ứng viên Weak Label. Chưa huấn luyện mô hình thực tế do chưa đáp ứng điều kiện phân bố lớp.

### Commit 27 – Targeted Owner Sampling

- [x] Xây dựng công cụ lấy mẫu bổ sung.
- [x] Loại trừ 200 nhóm người đăng đã lấy mẫu.
- [x] Lấy 74 ứng viên bổ sung từ DW.
- [x] Gán nhãn và export bằng Label Studio.
- [x] Hợp nhất 274 annotation.
- [x] Tạo Gold Dataset V3.
- [x] Tạo lại Weak Label Dataset.
- [x] Kiểm tra trùng lặp giữa Gold và Weak.
- [x] Kiểm tra training readiness.
- [x] Kiểm thử công cụ lấy mẫu: 10/10 PASS.
- [ ] Bổ sung Gold Label cho lớp môi giới.
- [ ] Kiểm chứng độc lập tập kiểm thử.
- [ ] Huấn luyện Logistic Regression thực tế.

Kết quả: 40 Gold Label hợp lệ, gồm 25 chính chủ, 9 pass phòng và 6 vận hành mini; 234 mẫu không đủ căn cứ; 240 ứng viên Weak Label.

Chưa đủ điều kiện huấn luyện do thiếu lớp môi giới.

### Commit 28 – Owner Evidence Audit

- [x] Kiểm tra schema RAW và DW.
- [x] Kiểm tra cấu trúc dữ liệu crawler.
- [x] Xây dựng audit_owner_evidence.py.
- [x] Kiểm tra số lượng bản ghi RAW và DW.
- [x] Kiểm tra độ phủ nội dung mô tả.
- [x] Xác định nguyên nhân thiếu bằng chứng cho lớp môi giới.
- [ ] Bổ sung dữ liệu RAW có nội dung mô tả.
- [ ] Bổ sung Gold Label lớp môi giới.
- [ ] Kiểm chứng độc lập tập kiểm thử.
- [ ] Huấn luyện Logistic Regression thực tế.

Trạng thái: BLOCKED BY DATA AVAILABILITY.

Hệ thống tiếp tục sử dụng Keyword Baseline. Pipeline huấn luyện chưa được thực thi trên dữ liệu thực tế do chưa đáp ứng điều kiện tối thiểu của bốn lớp.

### Commit 29 – Baseline Reference Audit

- [x] Xây dựng evaluate_owner_review.py.
- [x] Đánh giá Keyword Baseline trên 40 nhãn Gold.
- [x] Đánh giá toàn bộ 274 mẫu tham chiếu.
- [x] Phân tích Precision, Recall và F1-score theo lớp.
- [x] Phân tích Confusion Matrix.
- [x] Đánh giá khả năng từ chối phân loại.
- [x] Phân tích kết quả theo nguồn dữ liệu.
- [x] Unit test: 8/8 PASS.
- [x] Regression test: 27/27 PASS.
- [ ] Bổ sung Gold Label lớp môi giới.
- [ ] Kiểm chứng độc lập tập kiểm thử.
- [ ] Huấn luyện và đánh giá Logistic Regression thực tế.

Kết quả: mức độ đồng thuận toàn tập đạt 96,35%, độ phủ phân loại 10,95%, mức độ đồng thuận trên Gold đạt 75%.

Các chỉ số mang tính chẩn đoán trên tập tham chiếu có AI hỗ trợ, không đại diện cho hiệu năng tổng quát của mô hình.

### Commit 30 – Final AI Integration and Handover

- [x] Build lại Docker AI Service.
- [x] Health API PASS.
- [x] AI Unit Test: 389/389 PASS.
- [x] Dependencies Check PASS.
- [x] Kiểm tra Gold Dataset V3.
- [x] Tái lập kết quả Baseline trong Docker.
- [x] AIClient Unit Test: 5/5 PASS.
- [x] HTTP Smoke Test: 6/6 PASS.
- [x] PostgreSQL End-to-End PASS.
- [x] Rollback Verified.
- [x] Persistent Test Rows: 0.
- [x] Dọn dẹp môi trường kiểm thử.
- [x] Hoàn thiện báo cáo tổng kết AI.

Tổng cộng: 400 Unit Test và HTTP Smoke Test PASS, cùng một bài kiểm thử End-to-End thành công.

Các nhiệm vụ chưa hoàn thành do giới hạn dữ liệu và điều kiện triển khai:

- [ ] Gold Label lớp môi giới.
- [ ] Huấn luyện Logistic Regression thực tế.
- [ ] Đánh giá trên tập kiểm thử độc lập.
- [ ] Triển khai Logistic Regression vào API.
- [ ] Gemini và Instructor thực tế.

Báo cáo tổng kết: docs/ai-final-report.md.

### Commit 31 – Kiểm tra tập Gold Owner Score V4

- [x] Nhập lại 200 mẫu từ bản xuất Label Studio của Hiếu và đối chiếu với tập Gold đã lưu.
- [x] Xác nhận 180 nhãn hợp lệ, 20 mẫu không đủ căn cứ và 0 nhãn xung đột.
- [x] Kiểm tra ngưỡng 20 nhãn mỗi nhóm. Có 58 chính chủ, 50 môi giới, 23 pass phòng và 49 vận hành mini.
- [x] Đồng bộ ví dụ `POST /score` với Keyword Baseline 0.1.
- [ ] Huấn luyện Logistic Regression và so sánh với baseline trên cùng tập kiểm thử V4.

Chi tiết và hạn chế của cách lấy mẫu nằm trong [báo cáo AI, mục 3.1](ai-final-report.md).

### Commit 32 – Đặc trưng và nhãn yếu V4

- [x] Dùng mô tả cho từ khóa ở bước huấn luyện, đánh giá và API. Giữ riêng thống kê tiêu đề. Phiên bản đặc trưng 1.1.
- [x] Tạo 262 nhãn yếu môi giới từ company_ad. Không trùng poster_key hoặc split_group với 200 mẫu dành cho gán tay. LR1B và LR2 bỏ cả cờ company_ad và cờ thiếu tương ứng.
- [x] 411 kiểm thử AI và 7 kiểm thử AIClient đạt. Dữ liệu đặt ngoài Git.
- Kho cục bộ thiếu RAW nên các mẫu yếu chỉ có tiêu đề và đặc trưng hành vi. Kiểm tra ID không loại trừ được khả năng cùng người dùng nhiều tài khoản ở hai bản dữ liệu.

### Commit 33 – Huấn luyện và đánh giá Logistic Regression

- [x] Chia 143/37 theo nhóm, seed 42. Huấn luyện LR1, LR1B, LR2. Không có nhãn yếu trong tập test.
- [x] Báo cáo P/R/F1 và ma trận nhầm lẫn ở mục 9 của báo cáo AI. Macro F1 trên test đạt 40% với baseline, 59,02% với LR1, 57,27% với LR1B và 56,31% với LR2.
- [x] Chọn LR2 theo kiểm tra chéo 5 phần trên tập train. 39 kiểm thử mô hình và đánh giá đạt.

### Commit 34 – Triển khai LR2 và tích hợp ETL

- [x] Gắn thư mục mô hình chỉ đọc. FastAPI trả owner_score phiên bản 0.1-LR2-4a5132a7d99a. Cả 41 kiểm thử API đạt.
- [x] ETL chạy trên PostgreSQL cô lập với hai tin giả lập. Xác nhận một dim_model, hai fact_owner_score, không ghi true_group, không phát sinh thêm điểm khi chạy lại và không còn dữ liệu thử sau rollback.
- Chưa chấm lại toàn kho. Cấu hình triển khai và cách quay về baseline nằm trong [hợp đồng API](api-ai.md).

### Commit 35 – Owner Score và Lead EspoCRM

- [x] LR2 chấm hai mẫu giả lập. Chính chủ đạt 80,59 điểm, môi giới 24,02 điểm. Chỉ một Lead được tạo khi có liên hệ hợp lệ và tin còn hoạt động. Không tạo nếu thiếu liên hệ, có yêu cầu xóa hoặc không còn tin hoạt động.
- [x] Chạy lại không nhân đôi Lead. Khi mất ánh xạ, job nối lại bằng phoneHash. Khi cập nhật, trạng thái đang liên hệ được giữ nguyên.
- [x] Mô phỏng điểm mới đổi nhóm sang môi giới. Người đăng rời danh sách ứng viên, Lead cũ được giữ để bảo toàn lịch sử CRM.
- [x] Mô phỏng API từ chối phân loại có và không có lịch sử. ETL bỏ qua phản hồi, không ghi điểm mới. Kết quả hợp lệ trước đó vẫn còn hiệu lực. LR2 hiện chọn lớp có xác suất lớn nhất, chưa có ngưỡng từ chối.
- [x] 15 kiểm thử đạt, gồm kịch bản tích hợp trên EspoCRM 9.0 riêng, 7 kiểm thử CRM/BI với kho thử và 7 kiểm thử AIClient. Lead thử đã được dọn và giao dịch PostgreSQL đã rollback.

### Commit 36 – Đánh giá bóc tách và bàn giao

- [x] Chuẩn bị 100 đoạn mô tả trích từ RAW V4, 50 mỗi nguồn, lưu riêng ngoài Git. Đã đo độ phủ Regex và Underthesea.
- [x] Kiểm tra bằng chứng trên 100 đoạn. Bộ kiểm chứng cục bộ loại 322/330 cụm ứng viên. 31 đoạn đủ điều kiện xem xét Gemini.
- [x] Phân nhóm 89 chênh lệch giá. Sau sửa có 2.081/2.135 giá khớp và 54 giá lệch.
- [x] Hồi quy đạt 426 kiểm thử AI, 125 backend, 6 HTTP cho mỗi chế độ và ETL PostgreSQL. Xem [báo cáo](ai-final-report.md) và [bàn giao](ai-handover.md).
- [ ] Gán tay và rà soát các trường của 100 mẫu. Chưa có nhãn bóc tách để tính P/R/F1.
- [ ] Đo Gemini thật trên cùng bộ nhãn khi có khóa API. Cần RAW đầy đủ để đánh giá trên tin nguyên vẹn.

### Commit 37 – Chạy ETL trên RAW thật và kiểm tra ứng viên Lead

- [x] Lấy 123 tin mới, nạp 122 tin và chấm đủ 91/91 người đăng hiện có tin. Chạy lại tăng dần không tạo thêm điểm.
- [x] Loại 5 ứng viên không còn tin gắn với danh tính. Kiểm tra 19 cụm trong truy vấn CRM, không trùng owner_key. Không đẩy liên hệ thật.
- [x] Nạp 100 mẫu độc lập vào Label Studio, đối chiếu nội dung và đo độ phủ. 438 kiểm thử AI và 7 kiểm thử AIClient đạt.
- [ ] Chờ nhãn thủ công và khóa Gemini để đo chất lượng bóc tách. Chi tiết ở [báo cáo mục 13](ai-final-report.md).

### Sửa quyền quyết định Owner Score (Thịnh, 16/12)
- [x] Baseline từ khóa không còn quyết định lead. Trước đó baseline xếp 571 người là chính chủ chỉ vì có chữ
  "chính chủ", kể cả người đăng 309 tin. Gemini xem thêm hành vi đăng tin đã đổi 51 người trong số đó (9%) sang
  môi giới (25) và vận hành mini (26).
- [x] Thứ tự quyền: Logistic Regression > Gemini > baseline (`etl/owner_decision.py`). Mô hình thấp hơn chấm
  sau không đè nhóm của mô hình cao hơn. Trước đó mỗi lượt ETL baseline chấm lại và đè kết quả Gemini.
- [x] Gemini hỏi mọi người đăng chưa có kết quả AI, kể cả người baseline đã xếp; người baseline xếp chính chủ
  được hỏi trước. Kho thật: chấm lại 728 người, 42 lượt gọi.
- [x] Chặn theo hành vi trong view lead: từ 10 tin hoặc ở từ 4 phường thì không thành lead chính chủ. Trên kho
  thật Gemini chưa từng xếp chính chủ cho ai vượt ngưỡng này.
- [x] Cổng quản trị tự áp lại `05_ops.sql` khi khởi động: database cũ nhận view mới, không cần xóa volume.
- [x] Công cụ đo trên Gold V4 theo mục tiêu đề tài (precision chính chủ > 80%): `python -m etl.owner_gemini_eval`
  so sánh API hiện tại (baseline hoặc LR), Gemini và Gemini + chặn hành vi trên cùng mẫu test của Hiếu.
- [x] Trang Phân tích AI (cổng 8090) chấm Owner Score theo cùng thứ tự: API đã nạp LR thì dùng API, chưa có thì
  Gemini (cùng prompt pipeline chấm lead), kèm ghi chú khi người đăng bị chặn hành vi. Trước đây trang này
  gọi thẳng API AI nên trên máy chưa có LR chỉ trả baseline từ khóa (90/20).
- [x] Dashboard 1 thêm "Số tin thu thập theo nguồn và cách lấy dữ liệu" và bảng "Tỉ lệ bóc tách theo nguồn":
  cột mới `dw.fact_listing.extract_method` (cho_san / tu_khoa / ai) do ETL ghi, tầng 3 đánh dấu `ai`; tin cũ ghi bù
  bằng `python -m etl.extract_method`. Tỉ lệ bóc tách thành công 7.759/9.700 = 80,0%. Đổi tên "Số tin mới" thành
  "Số tin đã thu thập", "Số tin mới theo ngày" thành "Số tin theo ngày đăng (90 ngày gần nhất)" cho đúng nghĩa.
- [ ] Chạy công cụ đo khi có `owner_gold.json` và `owner_model_v4` của Hiếu; triển khai LR2 trên máy chạy thật.
- [x] Dashboard 4 đổi chỉ số: **Owner Score** = tỉ lệ người đăng AI dự đoán chính chủ (70,3%); **Độ chính xác
  Owner Score** = trong số người từ khóa gán chính chủ, tỉ lệ AI cũng cho là chính chủ (90,9% = 519/571); thêm
  biểu đồ "Từ khóa xếp → AI xếp". View `dw.v_owner_ai_vs_keyword`; cổng quản trị tự áp lại `07_bi_views.sql`.
- [x] Báo cáo kết quả đối chiếu kết quả dự kiến, số liệu lấy theo dashboard: `docs/bao-cao-ket-qua.md`.

### Commit 39 – Phân tích lỗi và đặc trưng V5

- LR2 V4 sai 16/37 mẫu. Trong 10 môi giới, 4 bị xếp sang vận hành mini, 3 sang pass phòng. Có 3/12 chính chủ bị xếp sang vận hành mini.
- Thêm tỷ lệ tin theo khu vực, mức phân tán loại hình, quy mô và số tin hoạt động khác, cùng TF-IDF từ và ký tự tiếng Việt. Chỉ fit từ điển và bộ chuẩn hóa trên từng phần train. Hai kiểm thử đạt.
- Quy tắc thử nghiệm trước khi so sánh: chọn theo macro F1 kiểm tra chéo trên train. Chỉ triển khai thử khi vượt LR2 về macro F1 cả trên kiểm tra chéo lẫn test, đồng thời accuracy và precision chính chủ trên test không giảm. Tập test đã xem từ V4, cần tập độc lập mới để xác nhận.

### Commit 40 – Tối ưu hồi quy logistic V5

- Thử 18 tổ hợp C (0,1 / 1 / 10), hệ số TF-IDF (1 / 4 / 12) và trọng số lớp (đều / cân bằng). Chia StratifiedGroupKFold 5 phần, seed 42, 43, 44, tính macro F1 ngoài phần huấn luyện cho từng seed rồi lấy trung bình.
- Chọn hệ số văn bản 4, C=10, balanced. Kết quả lần lượt 57,20%, 54,02%, 53,62%, trung bình 54,95%. LR2 cùng các phần chia đạt 49,91%, 47,15%, 48,67%, trung bình 48,58%.
- V5 dùng 143 nhãn thủ công. 262 mẫu yếu chỉ có vector V4 nên chỉ dùng cho LR2. Chưa thể quy chênh lệch cho riêng TF-IDF. Tệp V5 lưu ngoài Git, tách khỏi V4.

### Commit 41 – Đánh giá V5 trên phân hoạch V4

- V5 đạt 22/37, accuracy 59,46%, macro F1 63,56%. Precision chính chủ 80% thấp hơn 88,89% của LR2. Giữ LR2 trên API. Xem mục 14 của báo cáo AI.
- Sáu kiểm thử kiểm tra điều kiện triển khai đạt. Báo cáo so sánh lưu riêng trong owner_model_v5/comparison.json.

### Commit 42 – Hồi quy hệ thống và nghiệm thu thử

- [x] 451 kiểm thử AI, 139 kiểm thử backend, HTTP 6/6 ở mỗi chế độ. Kiểm tra PostgreSQL, EspoCRM riêng và truy vấn 29 biểu đồ.
- [x] Chạy ETL trên bản sao RAW thật. Chấm 91 người đăng, không trùng cụm trong hàng đợi. V5 chạy ngoại tuyến, trùng dự đoán với V4 ở 51/91 người.
- [x] Xem mục 14–15 của [báo cáo AI](ai-final-report.md). Tiếp tục dùng LR2 vì precision chính chủ của V5 giảm. Chưa có nhãn mới để đánh giá độc lập.

## Phase 5 – CRM EspoCRM (Lộc)
- [x] Cấu hình trường lead và 6 trạng thái
- [x] Phân quyền 3 vai trò, tạo tài khoản mẫu
- [x] Đẩy lead từ `ops.v_lead_candidates` qua REST API, không trùng khi chạy lại
- [x] Ẩn SĐT, chỉ hiện khi bấm "Liên hệ", ghi `ops.phone_view_log`
- [x] Đồng bộ trạng thái lead về `dw.fact_lead_activity`, `dim_broker`
- [x] Ghi nhóm thật khi xác minh vào `fact_owner_score.true_group`

## Phase 6 – Dashboard và khuyến nghị (Lộc)
- [x] Kết nối Superset tới schema `dw`
- [x] Dataset SQL cho 7 KPI
- [x] Dashboard 1: Tổng quan thị trường
- [x] Dashboard 2: Nguồn cung theo khu vực (bản đồ, drill-down)
- [x] Dashboard 3: Giá thuê
- [x] Dashboard 4: Lead và hiệu suất
- [x] Bộ lọc dùng chung
- [x] Nhúng dashboard vào EspoCRM
- [x] Sinh khuyến nghị hằng tuần (4 loại)
- [x] Viết 3–5 insight có số liệu (`docs/insights.md`, 4 insight thị trường + 1 giả lập; còn thiếu 5 ảnh `docs/img/insights/*.png`)

## Phase 7 – Tự động hóa và bảo vệ dữ liệu (Thịnh, Lộc)
- [x] `scheduler.py`: crawl → ETL → chấm điểm → tạo lead vài lần/ngày (APScheduler, lỗi thì gửi email)
- [x] Job đồng bộ lead hằng ngày (scheduler gọi `crm sync` lúc 23:30)
- [x] Job xóa lead quá 90 ngày và xóa theo yêu cầu (`jobs/retention.py`, có lệnh `purge-all` cho cuối đồ án)
- [x] Email cảnh báo nguồn bị chặn / ETL lỗi (Lộc)
- [x] Email khuyến nghị hằng tuần (Lộc)
- [ ] Hỏi giảng viên trước khi bật chạy định kỳ
- [x] Bật lịch chạy tự động trên cổng 8090 (16/12/2026 11:13, admin): thu thập 6h/12h/18h, cảnh báo 15 phút,
  đồng bộ lead 23:30, xóa quá hạn 02:00, khuyến nghị thứ Hai 07:00
- [x] 16/12 21:12: chạy lại "Khởi tạo hệ thống" trên máy chạy thật. Volume EspoCRM và Superset bị tạo mới lúc
  11:08 nên mất API user, tài khoản demo và dashboard; lượt pipeline 12h và 18h lỗi ở bước tạo lead. Sau khi
  khởi tạo: 30 lead, 4 dashboard, API key lưu mã hóa trong `ops.app_setting` cho các lượt sau.
- [x] Đóng gói scheduler vào Docker Compose (profile `scheduler`, chỉ chạy khi bật)
- [x] Cổng quản trị web (`src/frontend` + `src/backend/admin`, cổng 8090): khởi tạo hệ thống, chạy mọi job, xem log,
  nhật ký thu thập / chất lượng, yêu cầu xóa, bật/tắt lịch, không cần dòng lệnh (đề cương 12.2, mục 16)
- [x] Gộp thành một website: EspoCRM chạy trong cổng ở `/crm` (đăng nhập một lần), 4 dashboard Superset nhúng
  theo vai trò bằng guest token (môi giới không cần tài khoản Superset), trang Phân tích AI
- [x] Superset lên 6.1.0: bản đồ nhiệt dùng nền OpenStreetMap (`DECKGL_BASE_MAP`), không cần key Mapbox
- [x] Gemini phân loại người đăng baseline từ khóa chưa xếp được (84% tin ở nhóm "Chưa xác định"):
  `etl/owner_gemini.py`, mô hình `gemini_owner` trong `dim_model`, chạy trong job ETL; chỉ gửi đặc trưng
  hành vi + tiêu đề đã che SĐT
- [ ] Chạy thử 24 giờ liên tục

## Phase 8 – Kiểm thử, báo cáo, demo (cả nhóm)
- [x] Kiểm thử end-to-end trên máy sạch (Playwright 15/12: 35/40 bước đạt, lỗi còn lại ghi trong `kiem-tra-tich-hop.md`)
- [x] Kiểm thử phân quyền 3 vai trò (EspoCRM: Quản trị, Trưởng nhóm, Môi giới; Superset: MoiGioi, TruongNhom)
- [x] Kiểm tra không có SĐT rõ trong `dw` (ETL che số trong tiêu đề và URL; đã kiểm: 0 số rõ)
- [ ] Cập nhật `danhsachnhom.md` (nhiệm vụ, tỷ lệ đóng góp, email, hướng dẫn chạy)
- [ ] Báo cáo cuối kỳ
- [ ] Slide
- [ ] Video demo
- [ ] Mở Pull Request nộp bài
- [ ] Xóa dữ liệu thật sau khi kết thúc đồ án

## Phase 9 – Mở rộng (tùy chọn)
- [ ] Nguồn Phongtro.vn
- [ ] Nguồn Alonhadat
- [ ] Facebook qua extension send-to-webhook
- [ ] Node-RED
- [ ] PhoBERT tinh chỉnh
- [ ] Chống trùng nâng cao (Splink, datasketch, imagehash)
- [ ] Vòng phản hồi huấn luyện lại Owner Score
- [ ] Chatbot hỏi đáp trên kho
