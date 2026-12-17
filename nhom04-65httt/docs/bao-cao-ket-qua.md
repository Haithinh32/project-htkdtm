# Báo cáo kết quả – Nhóm 4 (65HTTT)

**Đề tài:** Hệ thống thông minh thu thập dữ liệu đa nguồn và tự động hóa CRM quản lý chủ nhà cho thuê.
**Thành viên:**
- Ngô Hải Thịnh, nhóm trưởng: thu thập, ETL, kho, tự động hóa, tích hợp.
- Nguyễn Văn Hiếu: mô hình AI.
- Đặng Thành Lộc: CRM, dashboard, khuyến nghị.

**Số liệu chốt:** 16/12/2026, máy chạy thật. Dữ liệu thu thập từ 06/12 đến 16/12/2026.

> **Quy ước số liệu.** Mọi con số về thị trường và lead đều lấy theo đúng định nghĩa chart trên dashboard
> Superset, ở chế độ mặc định (bộ lọc Thời gian = "No filter", tức toàn kho). Chỗ nào cần lọc thì ghi rõ bộ lọc
> để người đọc mở dashboard và thấy đúng số đó. Ngày 16/12, Playwright đã đọc các ô KPI trên website và đối chiếu:
> 9.700 tin, 35,9% chính chủ, 4.000.000 đ, 140.000 đ/m², 30 lead, Owner Score 70,3%, độ chính xác Owner Score
> 90,9%, đều khớp.
> Số liệu **GIẢ LẬP** được ghi rõ.

---

## 1. Đối chiếu với kết quả dự kiến

### 1.1. Kết quả mong đợi trong đề cương (mục 16)

| # | Kết quả mong đợi | Trạng thái | Đã làm được | Còn thiếu |
|---|---|---|---|---|
| 1 | Kho Star Schema chứa tin cho thuê Hà Nội từ Phongtro123 và Chợ Tốt đã làm sạch, cập nhật tự động theo lịch | **Hoàn thành** | Kho `dw` có 3 bảng fact, 8 bảng dim; 9.700 tin (Phongtro123 5.020, Chợ Tốt 4.680); 100% tin có giá, loại hình, phường; lịch thu thập 6h, 12h, 18h bật từ 16/12 | Lượt tự động 12h và 18h ngày 16/12 lỗi ở bước tạo lead (EspoCRM bị tạo lại, đã khắc phục lúc 21:12). Lượt chạy trọn vẹn đầu tiên dự kiến 06:00 ngày 17/12 |
| 2a | Mô hình bóc tách thông tin có chỉ số đánh giá rõ ràng | **Hoàn thành** | 3 tầng (regex, underthesea, kiểm chứng + Gemini), API `/extract` và `/extract/llm`, ghi vào kho. **Tỉ lệ bóc tách thành công 7.759/9.700 = 80,0%** (Phongtro123 99,8%, Chợ Tốt 58,7%); nguồn dữ liệu: cho sẵn 7.624, từ khóa 2.045, AI 31 tin (mục 4.1); giá bóc từ tiêu đề khớp giá trong kho 97,47% | Chưa có điểm đúng/sai theo từng trường trên tập 100 tin gán đáp án tay (Hiếu đang gán) |
| 2b | Owner Score có chỉ số đánh giá, tốt hơn lọc từ khóa | **Hoàn thành** | Dashboard 4: Owner Score 70,3%, độ chính xác (AI / từ khóa) 90,9%. Trên 37 mẫu nhãn tay: LR2 có macro F1 56,3%, từ khóa 40,0%, **LR tốt hơn từ khóa** | LR2 chưa triển khai trên máy thật (máy thật dùng Gemini) |
| 3 | EspoCRM tự nhận lead chủ nhà đã gộp trùng, có đăng nhập và phân quyền 3 vai trò | **Hoàn thành** | 2.373 ứng viên lead, 30 lead đã đẩy (chỉ tin mới đăng); 7.795 danh tính người đăng được gộp thành 4.690 cụm chủ nhà; 3 vai trò (quản trị, trưởng nhóm, môi giới); SĐT ẩn đến khi bấm "Liên hệ" | Chưa có lead nào được chăm sóc thật (giao, liên hệ, ký gửi) |
| 4 | 4 dashboard Superset có bộ lọc và drill-down, nhúng trong EspoCRM | **Hoàn thành** (khác thiết kế) | 4 dashboard; dashboard 1–3 dùng chung bộ lọc thời gian, phường, loại hình, nguồn, nhóm người đăng; dashboard 4 lọc theo thời gian, môi giới, nhóm, phường, drill-down quận cũ → phường mới. Nhúng trong **website tích hợp** (cổng 8090), nơi CRM và dashboard nằm chung một trang | 2 chart chưa có số: tỉ lệ chuyển đổi (chưa môi giới nào liên hệ hay ký gửi lead) và số ngày hiển thị (chưa tin nào bị gỡ khỏi trang nguồn) |
| 5 | Khuyến nghị hằng tuần và email cảnh báo tự động | **Hoàn thành** | 4 loại khuyến nghị; cảnh báo chạy 15 phút/lần; khuyến nghị thứ Hai 07:00 | Máy thật chưa cấu hình tài khoản gửi mail (SMTP), nên email chưa gửi ra ngoài |
| 6 | SĐT mã hóa, dữ liệu tự xóa theo hạn | **Hoàn thành** | SĐT băm và mã hóa; xóa lead không chuyển đổi quá 90 ngày, chạy lúc 02:00; xóa ngay khi chủ nhà yêu cầu; lệnh xóa toàn bộ cuối đồ án | — |
| 7 | Mã nguồn GitHub, chạy bằng một lệnh Docker Compose; báo cáo, slide, video demo | **Hoàn thành** | Mã nguồn trên GitHub; `docker compose up -d`, sau đó bấm "Khởi tạo hệ thống" trên website; báo cáo cuối kỳ (`BaoCao_CuoiKy_Nhom4_65HTTT.docx`) | Slide, video demo (nếu chưa xong) |

### 1.2. Câu hỏi nghiệp vụ trong đề cương (mục 3.3)

| Câu hỏi | Trả lời được ở | Trạng thái |
|---|---|---|
| Khu vực nào nhiều nhà chính chủ nhất? | Dashboard 2: bản đồ nhiệt, cây quận cũ → phường, bảng nguồn cung theo phường | Có số (mục 3.2) |
| Giá trung vị theo phường, loại hình thay đổi thế nào? | Dashboard 3: bảng phường × loại hình, giá theo tuần | Có số; xu hướng theo tuần chưa có ý nghĩa vì dữ liệu mới 10 ngày |
| Tỉ lệ chính chủ / môi giới trên từng nguồn? | Dashboard 1: tỉ lệ chính chủ theo nguồn, cơ cấu người đăng | Có số (mục 3.1) |
| Lead nào nên liên hệ trước? | Khuyến nghị "Lead nên gọi trước", điểm Owner Score trên từng lead | Có |
| Môi giới nào chuyển đổi tốt, lead nghẽn ở đâu? | Dashboard 4: chuyển đổi theo môi giới, số giờ ở mỗi trạng thái | Chưa có số (chưa có lead được chăm sóc thật) |
| Tin nào giá thấp bất thường? | Dashboard 3: bảng tin giá thấp bất thường | Có số: 486 tin |

---

## 2. Thu thập và kho dữ liệu

| Nguồn | Cách lấy | Bản ghi thô | Tin trong kho |
|---|---|---:|---:|
| Phongtro123 | Scrapy, đọc JSON-LD trang danh mục và trang chi tiết | 10.073 | 5.020 |
| Chợ Tốt | API JSON công khai, khoảng 1 request/giây | 4.720 | 4.680 |

- **Thu thập có kiểm soát:** tuân thủ robots.txt, giãn cách trung bình 4 giây (ngẫu nhiên 2–6 giây) giữa các request Phongtro123, dừng khi gặp 403,
  429 hoặc captcha, không mở SĐT bị che.
- **Lưu bản thô trước:** raw lưu mọi phiên bản của tin, nên số bản ghi thô lớn hơn số tin.

| Độ đầy đủ sau ETL | Phongtro123 | Chợ Tốt |
|---|---:|---:|
| Giá | 100% | 100% |
| Diện tích | 99,8% | 61,7% |
| Loại hình | 100% | 100% |
| Phường (đã đổi địa chỉ cũ sang phường mới) | 100% | 100% |
| Số phòng ngủ | 6,6% (phần lớn là phòng trọ, không có phòng ngủ) | 59,7% |

**Star schema** (`docs/star-schema.md`):
- Fact: `fact_listing`, `fact_owner_score`, `fact_lead_activity`.
- Dim: `dim_time`, `dim_location`, `dim_source`, `dim_property_type`, `dim_poster`, `dim_model`,
  `dim_lead_status`, `dim_broker`.

---

## 3. Số liệu trên dashboard

### 3.1. Dashboard 1 – Tổng quan thị trường cho thuê

| KPI | Giá trị |
|---|---:|
| Số tin đã thu thập | 9.700 |
| Tỉ lệ chính chủ (theo số tin) | 35,9% |
| Giá thuê trung vị | 4.000.000 đ |
| Giá/m² trung vị | 140.000 đ |

**Cơ cấu người đăng** (theo số tin):

| Nhóm | Số tin | Tỉ lệ |
|---|---:|---:|
| Môi giới | 4.251 | 43,8% |
| Chính chủ | 3.484 | 35,9% |
| Vận hành CC mini | 1.438 | 14,8% |
| Pass phòng/ở ghép | 401 | 4,1% |
| Chưa xác định | 126 | 1,3% |

**Tỉ lệ chính chủ theo nguồn:**

| Nguồn | Số tin | Tin chính chủ | Tỉ lệ |
|---|---:|---:|---:|
| Phongtro123.com | 5.020 | 2.701 | 53,8% |
| Chợ Tốt | 4.680 | 783 | 16,7% |

**Bảng "Tỉ lệ bóc tách theo nguồn"** (hàng cuối dashboard 1, cùng số với mục 4.1):

| Nguồn | Số tin | Trang nguồn cho sẵn | Từ khóa, regex | AI | Lấy đủ dữ liệu | Không lấy đủ | Tỉ lệ thành công |
|---|---:|---:|---:|---:|---:|---:|---:|
| Phongtro123.com | 5.020 | 3.731 | 1.289 | 0 | 5.011 | 9 | 99,8% |
| Chợ Tốt | 4.680 | 3.893 | 756 | 31 | 2.748 | 1.932 | 58,7% |
| **Tổng** | **9.700** | **7.624** | **2.045** | **31** | **7.759** | **1.941** | **80,0%** |

Biểu đồ "Số tin thu thập theo nguồn và cách lấy dữ liệu" vẽ cùng số này dạng cột chồng.

### 3.2. Dashboard 2 – Nguồn cung theo khu vực

**Tin chính chủ theo quận cũ** (6 quận đầu):

| Quận cũ | Tin chính chủ | Tổng tin |
|---|---:|---:|
| Cầu Giấy | 418 | 1.070 |
| Hoàng Mai | 404 | 952 |
| Nam Từ Liêm | 372 | 1.442 |
| Đống Đa | 362 | 772 |
| Thanh Xuân | 334 | 853 |
| Hai Bà Trưng | 281 | 544 |

**Bảng "Nguồn cung theo phường"** (sắp theo số tin chính chủ, 6 dòng đầu). Bảng nhóm theo cặp quận cũ × phường
mới, nên một phường mới trải trên nhiều quận cũ có nhiều dòng (ví dụ cả phường Nghĩa Đô có 393 tin, 40,2% chính chủ;
dòng dưới chỉ là phần thuộc quận Cầu Giấy cũ):

| Quận cũ | Phường | Tổng tin | Tin chính chủ | Tỉ lệ chính chủ | Giá trung vị |
|---|---|---:|---:|---:|---:|
| Nam Từ Liêm | Phường Từ Liêm | 696 | 177 | 25,4% | 4.200.000 |
| Thanh Xuân | Phường Khương Đình | 440 | 165 | 37,5% | 4.000.000 |
| Hà Đông | Phường Hà Đông | 400 | 148 | 37,0% | 3.500.000 |
| Hai Bà Trưng | Phường Bạch Mai | 246 | 146 | 59,3% | 3.000.000 |
| Cầu Giấy | Phường Cầu Giấy | 436 | 141 | 32,3% | 4.000.000 |
| Cầu Giấy | Phường Nghĩa Đô | 281 | 138 | 49,1% | 3.800.000 |

"Số ngày hiển thị trung vị" chưa có số: chưa có tin nào biến mất khỏi nguồn trong 10 ngày thu thập.

### 3.3. Dashboard 3 – Giá thuê

Đọc bằng ô KPI của dashboard 1 khi lọc **Loại hình**. Cột chính chủ / môi giới thêm bộ lọc **Nhóm người đăng**.

| Loại hình | Số tin | Giá trung vị | Giá/m² trung vị | Trung vị chính chủ | Trung vị môi giới |
|---|---:|---:|---:|---:|---:|
| Phòng trọ | 5.126 | 3.000.000 | 126.087 | 3.000.000 | 3.500.000 |
| Căn hộ mini/dịch vụ | 1.648 | 4.000.000 | 144.000 | 3.800.000 | 4.600.000 |
| Chung cư | 1.639 | 9.000.000 | 157.576 | 9.500.000 | 9.000.000 |
| Nhà nguyên căn | 1.287 | 12.000.000 | 288.889 | 9.000.000 | 12.500.000 |

**Tin giá thấp bất thường** (thấp hơn 40% trung vị cùng phường × loại hình): 486 tin. Trung bình các tin này chỉ
bằng 31% giá trung vị.

| Nhóm người đăng | Tin bất thường | Tổng tin của nhóm | Tỉ lệ |
|---|---:|---:|---:|
| Pass phòng/ở ghép | 85 | 401 | 21,2% |
| Vận hành CC mini | 77 | 1.438 | 5,4% |
| Chính chủ | 202 | 3.484 | 5,8% |
| Môi giới | 110 | 4.251 | 2,6% |
| Chưa xác định | 12 | 126 | 9,5% |

### 3.4. Dashboard 4 – Lead và hiệu suất môi giới

| KPI | Định nghĩa | Giá trị |
|---|---|---:|
| Số lead | Lead trong EspoCRM | 30 (đều ở trạng thái Mới) |
| Tỉ lệ chuyển đổi | Lead Đã ký gửi / lead đã liên hệ | Chưa có số (chưa có lead được liên hệ) |
| **Owner Score** | Tỉ lệ người đăng AI dự đoán là chính chủ | **70,3%** (3.090 / 4.394) |
| **Độ chính xác Owner Score (AI / từ khóa)** | Trong số người từ khóa gán chính chủ, tỉ lệ AI cũng cho là chính chủ | **90,9%** (519 / 571) |
| Lead Mới quá 3 ngày | | 0 |

**Biểu đồ "Từ khóa xếp → AI xếp" (số người đăng):**

| Từ khóa xếp | AI xếp chính chủ | AI xếp vận hành CC mini | AI xếp môi giới | AI xếp pass phòng | AI chưa xác định | Tổng |
|---|---:|---:|---:|---:|---:|---:|
| Chính chủ | **519** | 26 | 25 | 0 | 1 | 571 |
| Pass phòng/ở ghép | 0 | 0 | 1 | 157 | 0 | 158 |
| Từ khóa không xếp | 2.571 | 513 | 326 | 137 | 118 | 3.665 |

- Với 571 người tự ghi "chính chủ", AI đồng ý 90,9%. 9,1% còn lại AI phát hiện là môi giới hoặc vận hành
  chung cư mini nhờ xét hành vi đăng tin, việc mà từ khóa không làm được.
- Từ khóa chỉ xếp được 729/4.394 người (16,6%). **AI xếp thêm 3.547 người**, trong đó có 2.571 chính chủ mà
  tin không ghi chữ "chính chủ", và 326 môi giới mà từ khóa không bao giờ nhận ra.

Lộc đã viết công cụ giả lập xác minh (`crm.simulate_l3`). Công cụ **không chạy trên máy thật**, để số giả lập
không lẫn vào dashboard thật. Kết quả đánh giá từ cùng bộ nhãn đó nằm ở mục 4.2.

---

## 4. Mô hình AI

### 4.1. Bóc tách thông tin

**Các trường cần lấy cho mỗi tin:** giá, diện tích, loại hình; thêm số phòng ngủ với nhà nguyên căn và chung cư.

**Tin lấy dữ liệu bằng cách nào** (mỗi tin xếp vào cách cao nhất đã dùng):

| Cách lấy | Phongtro123 | Chợ Tốt | Tổng | Tỉ lệ |
|---|---:|---:|---:|---:|
| Trang nguồn cho sẵn (trường có cấu trúc, không cần bóc tách) | 3.731 | 3.893 | 7.624 | 78,6% |
| Từ khóa, regex trên tiêu đề và mô tả (tầng 1) | 1.289 | 756 | 2.045 | 21,1% |
| AI: API `/extract` (regex + underthesea) và tầng 3 (kiểm chứng, Gemini) | 0 | 31 | 31 | 0,3% |
| **Tổng** | **5.020** | **4.680** | **9.700** | **100%** |

**Tỉ lệ bóc tách thành công** (tin lấy đủ các trường cần, bằng bất kỳ cách nào ở trên, kể cả trang nguồn cho sẵn):

| | Phongtro123 | Chợ Tốt | Tổng |
|---|---:|---:|---:|
| Lấy được đủ dữ liệu | 5.011 | 2.748 | **7.759** |
| Không lấy được đủ dữ liệu | 9 | 1.932 | **1.941** |
| **Tỉ lệ thành công** | **99,8%** | **58,7%** | **80,0%** |

Theo cách lấy: cho sẵn 6.070/7.624 tin đủ dữ liệu, từ khóa 1.676/2.045, AI 13/31. 1.941 tin không lấy được đủ
dữ liệu đều là tin **không ghi thông tin đó** trong tiêu đề và mô tả (chủ yếu Chợ Tốt thiếu diện tích hoặc số phòng
ngủ), nên không cách nào bóc được. Số liệu đếm ngày 16/12 bằng cách chạy lại bước transform và `/extract` trên toàn
bộ bản thô ở chế độ chỉ đọc, rồi đối chiếu với kho.

Gemini chỉ nhận cụm bằng chứng ngắn (ví dụ `"9tr"`, `"8tr"`), không nhận nguyên văn tin, tên hay SĐT. Câu trả lời
phải qua bộ kiểm chứng: giá trị phải có trong văn bản gốc và đúng ngữ cảnh (không phải tiền cọc, không phải
khoảng giá).

| Tin thiếu trường sau regex + underthesea | Số tin |
|---|---:|
| Văn bản không có bằng chứng (tin không ghi thông tin đó) | 1.941 |
| Điền được bằng kiểm chứng cục bộ | 12 |
| Gửi Gemini và điền được | 1 |

Tổng 1.954/9.700 tin đi qua tầng 3; chỉ 1 tin cần Gemini. Phần lớn tin thiếu trường là do người đăng không ghi
thông tin đó.

### 4.2. Owner Score – phân loại người đăng

**Tập nhãn tay Gold V4** (Hiếu gán, không dùng AI gợi ý):
- 180 nhãn hợp lệ: chính chủ 58, môi giới 50, vận hành mini 49, pass phòng 23.
- Chia train/test theo người đăng: 143 / 37 mẫu.

**So sánh trên cùng 37 mẫu test:**

| Mô hình | Độ phủ | Accuracy | Macro F1 | Precision chính chủ |
|---|---:|---:|---:|---:|
| Baseline từ khóa | 35,1% | 32,4% | 40,0% | 100% (chỉ đoán 13/37 mẫu) |
| LR1 | 100% | 54,1% | **59,0%** | 80,0% |
| LR2 (chọn triển khai, theo kiểm tra chéo) | 100% | 56,8% | 56,3% | **88,9%** (8/9) |

**Gemini (đang chạy trên hệ thống) so với nhãn tay**, đo bằng `python -m etl.owner_gemini_eval` trên cả 180 nhãn
(Gemini không học từ tập này nên dùng được toàn bộ):

| Mô hình | Độ phủ | Macro F1 | Precision chính chủ | Recall chính chủ |
|---|---:|---:|---:|---:|
| Baseline từ khóa (API `/score`) | 33% | 33,9% | **80,6%** (36 lần đoán) | 50,0% |
| Gemini | 100% | 54,4–56,7% | 49,2–53,1% (63–64 lần đoán) | 53,4–58,6% |
| Gemini + luật chặn hành vi | 100% | như Gemini | như Gemini | như Gemini |

- Hai lần chạy cho kết quả hơi khác nhau vì Gemini không cố định đầu ra; bảng ghi khoảng.
- Gemini phân loại được mọi người đăng và cân bằng hơn giữa 4 nhóm (macro F1 cao hơn từ khóa), nhưng khi đoán
  "chính chủ" thì chỉ đúng khoảng một nửa. Từ khóa đúng hơn khi đã đoán nhưng bỏ sót 2/3 số người.
- Luật chặn (từ 10 tin hoặc 4 phường) không đổi kết quả trên tập này vì gần như không có mẫu nào vượt ngưỡng.
- Nhãn tay cũng có sai sót (ví dụ một người 2.612 tin được gán chính chủ vì mô tả ghi "chính chủ"), nên các số trên
  là cận dưới; cần rà lại khoảng 10 mẫu nghi sai.

**Hệ thống đang chạy:**
- Owner Score 70,3%; độ chính xác so với từ khóa 90,9% (mục 3.4).
- Gemini phân loại 4.394 người đăng còn tin. Gemini đọc tiêu đề đã che SĐT và hành vi đăng: số tin, số phường,
  số loại hình, tin công ty.
- Baseline từ khóa không được quyết định lead. Baseline từng xếp 571 người là chính chủ, có người đăng 309 tin.
  Gemini chấm lại và đổi 51 người (9%) sang môi giới hoặc vận hành mini.
- Người đăng từ 10 tin hoặc ở từ 4 phường không thành lead.

**Đo trên lead xác minh** (80 lead do Lộc đóng vai môi giới đọc tin; 61 lead đủ căn cứ, 19 lead không đủ căn cứ):

| Nhóm thật | Số lead | Hệ thống hiện tại xếp |
|---|---:|---|
| Chính chủ | 43 (70,5%) | Chính chủ: đúng |
| Vận hành CC mini | 9 | Chính chủ: sai |
| Môi giới | 9 | Chính chủ: sai |

→ Theo nhãn xác minh: **precision chính chủ 70,5%.** Số này khắt khe hơn chỉ số so với
từ khóa (90,9%), vì nhãn xác minh bắt được cả các ca AI và từ khóa cùng sai. Lỗi chính là nhầm đơn vị vận hành chung cư mini ("CCMN",
"giá từ …", nhiều phòng cùng tòa) và môi giới tự ghi "chính chủ".

**Hướng nâng precision:**
1. Triển khai LR2: precision 88,9% trên tập test.
2. Đã đo Gemini và Gemini + luật chặn trên toàn bộ nhãn tay (bảng trên); Gemini thấp hơn LR2 ở precision chính chủ.
   Còn đo trên đúng 37 mẫu test khi có `split.json` của LR2.
3. Thêm dấu hiệu nhận diện vận hành chung cư mini.

---

### 4.3. AI dựa vào tiêu chí nào để đoán một người là chính chủ

**Gemini (đang chạy trên máy thật)** nhận cho mỗi người đăng:

| Nhóm dấu hiệu | Dữ liệu gửi | Hướng đoán |
|---|---|---|
| Số tin trong kho (`n_listings`) | Con số | 1–2 tin → nghiêng chính chủ; từ 5 tin ở nhiều phường → nghiêng môi giới |
| Số phường khác nhau (`n_locations`) | Con số | Chủ nhà thường chỉ có nhà ở 1 khu vực |
| Số loại hình (`n_property_types`) | Con số | Môi giới đăng nhiều loại hình (phòng trọ, chung cư, nhà nguyên căn…) |
| Số tin đang hiển thị trên nguồn (`source_active_ads`, Chợ Tốt) | Con số | Tài khoản có hàng chục tin đang chạy là môi giới |
| Tin công ty (`is_company_ad`, Chợ Tốt) | Có / không | Tin dạng công ty → môi giới |
| Tối đa 5 tiêu đề tin (đã che SĐT) | Văn bản | "nhà tôi", "chính chủ", "không qua môi giới" → chính chủ; "hoa hồng", văn phong quảng cáo → môi giới; "pass phòng", "ở ghép", "tìm bạn" → pass phòng; nhiều phòng cùng tòa, "CCMN", "giá từ …" → vận hành mini |

Gemini **không** nhận tên, SĐT, mô tả đầy đủ hay đường dẫn tin.

**Luật chặn sau AI:** người đăng từ 10 tin hoặc ở từ 4 phường không thành lead chính chủ, dù AI xếp thế nào.

**Logistic Regression (Hiếu, chưa triển khai trên máy thật)** học trọng số cho 4 nhóm đặc trưng:

| Nhóm | Đặc trưng |
|---|---|
| Hành vi | Số tin, số phường, số loại hình, số tin đang hiển thị; cờ tin công ty chỉ có ở LR1 (LR2 bỏ đặc trưng này) |
| Nội dung | Có từ khóa chính chủ, từ khóa bị phủ định ("không chính chủ"), nhắc môi giới, nhắc đơn vị vận hành, nhắc tìm người ở ghép |
| Văn bản | Số tiêu đề, độ dài trung bình, mức giống nhau giữa các tiêu đề (môi giới hay đăng tiêu đề gần giống nhau) |
| Dữ liệu thiếu | Cờ cho biết trường hành vi bị thiếu |

**Từ khóa (baseline, chỉ dùng để so sánh):** chỉ dò cụm như "chính chủ", "nhà mình cho thuê", "pass phòng".
Không xét số tin hay số khu vực, nên môi giới tự ghi "chính chủ" vẫn bị xếp là chính chủ.

## 5. Insight cho môi giới

Mọi số dưới đây lấy từ dashboard như ở mục 3.

1. **Phongtro123 là nguồn chính chủ chính.** 53,8% tin Phongtro123 là chính chủ, Chợ Tốt chỉ 16,7%. Phongtro123
   chiếm 2.701/3.484 tin chính chủ (77,5%).
   → Môi giới nên tìm nguồn trên Phongtro123; trên Chợ Tốt phần lớn là tin môi giới khác.
2. **Phường nhiều tin chưa chắc nhiều chính chủ.** Phường Từ Liêm (quận Nam Từ Liêm cũ) nhiều tin
   nhất (696) nhưng chỉ 25,4% là chính chủ. Bạch Mai (59,3%) và Nghĩa Đô phần thuộc Cầu Giấy cũ (49,1%) ít tin hơn
   nhưng tỉ lệ chính chủ cao gần gấp đôi đến hơn gấp đôi.
   → Ưu tiên phường có tỉ lệ chính chủ cao, không chỉ nhìn tổng số tin.
3. **Tin chính chủ rẻ hơn tin môi giới:**
   - Nhà nguyên căn: 9,0 so với 12,5 triệu (-28%).
   - Căn hộ mini: 3,8 so với 4,6 triệu (-17%).
   - Phòng trọ: 3,0 so với 3,5 triệu (-14%).
   - Chung cư chính chủ có giá trung vị cao hơn (9,5 so với 9,0 triệu), nhưng giá/m² thấp hơn (146 nghìn so với
     160 nghìn).
   → Dùng mức chênh này khi thương lượng ký gửi.
4. **Tin giá thấp bất thường phần lớn không phải tin mồi của môi giới.** Tỉ lệ bất thường của pass phòng / ở ghép
   là 21,2%, gấp 8 lần môi giới (2,6%). Lý do thường là giá ghi theo người hoặc theo giường.
   → Đọc kỹ tin giá rẻ trước khi coi là cơ hội.

---

## 6. Tự động hóa, bảo vệ dữ liệu, kiểm thử

**Lịch tự động** (bật 16/12/2026):

| Việc | Thời điểm |
|---|---|
| Thu thập → ETL → AI → tạo lead → cảnh báo | 6h, 12h, 18h |
| Cảnh báo | Mỗi 15 phút |
| Đồng bộ lead | 23:30 |
| Xóa dữ liệu quá hạn | 02:00 |
| Khuyến nghị | Thứ Hai 07:00 |

**Kiểm thử:**

| Loại | Kết quả |
|---|---|
| Unit test AI | 441/441 |
| Unit test backend | 129 đạt, 8 bỏ qua (cần EspoCRM riêng) |
| Playwright: website tích hợp (3 vai trò) | 26/26 |
| Playwright: trang quản trị | 20/20 |
| Playwright: tầng 3 Gemini + tin chỉ thiếu số phòng ngủ | 11/11 |
| Playwright: website thật sau khởi tạo lại | 7/8 (môi giới chưa được giao lead nên thấy 0 lead, đúng phân quyền) |
| Kịch bản quyền quyết định Owner Score trên PostgreSQL | 8/8 |

---

## 7. Việc còn lại để hoàn thành kết quả dự kiến

| Việc | Giúp đạt mục | Người làm |
|---|---|---|
| Triển khai LR2 trên máy thật, đo trên tập test | 1.1 #2b | Hiếu gửi mô hình, Thịnh triển khai |
| Gán nhãn 100 tin, tính F1 bóc tách | 1.1 #2a | Hiếu |
| Chăm sóc và xác minh lead thật trên CRM để dashboard 4 có số | 1.1 #3, #4 | Lộc và nhóm |
| Cấu hình SMTP để email gửi thật | 1.1 #5 | Thịnh |
| Báo cáo, slide, video demo | 1.1 #7 | Cả nhóm |
