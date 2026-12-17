# Báo cáo kết quả – Nhóm 4 (65HTTT)

**Đề tài:** Xây dựng hệ thống thông minh thu thập, bóc tách dữ liệu và tự động hóa CRM quản lý chủ nhà cho thuê từ đa
nguồn, ứng dụng AI nhận diện tin chính chủ.

**Thành viên:**
- Ngô Hải Thịnh, nhóm trưởng: thu thập, ETL, kho, tự động hóa, tích hợp.
- Nguyễn Văn Hiếu: mô hình AI.
- Đặng Thành Lộc: CRM, dashboard, khuyến nghị.

**Số liệu chốt:** 17/12/2026, trên hệ thống dựng lại từ đầu theo README (`docker compose up`, rồi "Khởi tạo hệ thống").
Lần khởi tạo thu thập **toàn bộ tin còn hiệu lực** của hai nguồn: Chợ Tốt có tin đăng từ 25/10/2026, Phongtro123 có tin
cập nhật trong 60 ngày gần nhất.

> **Quy ước số liệu.**
> - Số thị trường (dashboard 1–3) chỉ tính **tin còn hạn**: tin còn hiển thị trên nguồn, chưa quá "Ngày hết hạn".
>   Danh mục Phongtro123 vẫn liệt kê tin hết hạn từ nhiều năm trước, có tin từ 2019. Các tin này được giữ trong kho làm
>   lịch sử, nhưng không tính vào thị trường và không tạo lead.
> - Riêng 2 biểu đồ về quá trình thu thập (số tin theo cách lấy dữ liệu, tỉ lệ bóc tách) tính trên mọi tin đã thu thập.
> - Mọi con số lấy theo đúng định nghĩa biểu đồ trên dashboard, bộ lọc Thời gian để "No filter".
> - Ảnh chụp màn hình nằm trong [anh-ket-qua/](anh-ket-qua/). Trên ảnh, tên chủ nhà và số điện thoại đã được che.
> - Số liệu **GIẢ LẬP** được ghi rõ.

---

## 1. Đối chiếu với kết quả dự kiến

### 1.1. Kết quả mong đợi trong đề cương (mục 16)

| # | Kết quả mong đợi | Trạng thái | Đã làm được | Còn thiếu | Ảnh minh họa |
|---|---|---|---|---|---|
| 1 | Kho Star Schema chứa tin cho thuê Hà Nội từ Phongtro123 và Chợ Tốt đã làm sạch, cập nhật tự động theo lịch | **Hoàn thành** | Kho `dw`: 3 bảng fact, 8 bảng dim. **4.841 tin còn hạn** (Chợ Tốt 4.747, Phongtro123 94), 100% có giá và phường. Khởi tạo tự thu thập toàn bộ dữ liệu thô; mất mạng hoặc nguồn lỗi thì dùng kho ẩn danh dự phòng. Lịch chạy 6h, 12h, 18h | Trên máy chốt số liệu, lịch tự động đang **tắt**, chờ hỏi giảng viên trước khi bật (đề cương mục 17) | [kq1-01](anh-ket-qua/kq1-01-tong-quan-dich-vu-va-kho.png), [kq1-02](anh-ket-qua/kq1-02-nhat-ky-thu-thap.png), [kq1-03](anh-ket-qua/kq1-03-chat-luong-du-lieu.png), [kq1-04](anh-ket-qua/kq1-04-lich-chay-tu-dong.png), [kq1-05](anh-ket-qua/kq1-05-van-hanh-cac-job.png), [kq1-06](anh-ket-qua/kq1-06-log-khoi-tao-thu-thap-toan-bo.png) |
| 2a | Mô hình bóc tách thông tin có chỉ số đánh giá rõ ràng | **Hoàn thành** | 3 tầng: regex; underthesea; kiểm chứng + Gemini. API `/extract` và `/extract/llm`, kết quả ghi vào kho. **Tỉ lệ bóc tách thành công trên tin còn hạn 3.120/4.841 = 64,4%** (mục 4.1). Gemini chỉ nhận cụm bằng chứng ngắn | Chưa có điểm đúng/sai theo từng trường trên tập 100 tin gán đáp án tay (Hiếu đang gán) | [kq2-01](anh-ket-qua/kq2-01-phan-tich-ai-boc-tach-va-owner-score.png), [kq4-01](anh-ket-qua/kq4-01-dashboard-1-tong-quan-thi-truong.png) |
| 2b | Owner Score có chỉ số đánh giá, tốt hơn lọc từ khóa | **Hoàn thành** | Dashboard 4: Owner Score 63,9%, độ chính xác (AI / từ khóa) 80,3%. Trên 37 mẫu nhãn tay: LR2 có macro F1 56,3%, từ khóa 40,0%, **LR tốt hơn từ khóa** | LR2 chưa triển khai trên máy thật (đang dùng Gemini). Gemini mới chấm 1.800 người đăng, mỗi lượt tối đa 600 người, ưu tiên người sắp thành lead | [kq2-01](anh-ket-qua/kq2-01-phan-tich-ai-boc-tach-va-owner-score.png), [kq4-04](anh-ket-qua/kq4-04-dashboard-4-lead-va-owner-score.png) |
| 3 | EspoCRM tự nhận lead chủ nhà đã gộp trùng, có đăng nhập và phân quyền 3 vai trò | **Hoàn thành** | **45 lead** tự tạo từ 515 ứng viên. 4.677 danh tính người đăng gộp thành 4.666 cụm chủ nhà. Một lần đăng nhập dùng cho cả CRM và dashboard. 3 vai trò. Lead tách link thành "Tin còn hạn" và "Tin hết hạn". SĐT ẩn với mọi vai trò, kể cả quản trị, đến khi bấm "Liên hệ" | Mới 1 lead được giao và liên hệ (giả lập khi kiểm thử); chưa có lead ký gửi thật | [kq3-01](anh-ket-qua/kq3-01-dang-nhap-mot-lan.png), [kq3-02](anh-ket-qua/kq3-02-crm-danh-sach-lead.png), [kq3-03](anh-ket-qua/kq3-03-crm-chi-tiet-lead-gop-tin-an-sdt.png), [kq3-04](anh-ket-qua/kq3-04-moi-gioi-khong-co-menu-quan-tri.png), [kq3-05](anh-ket-qua/kq3-05-moi-gioi-chi-thay-3-dashboard.png) |
| 4 | 4 dashboard Superset có bộ lọc và drill-down, nhúng trong EspoCRM | **Hoàn thành** | 4 dashboard. Dashboard 1–3 dùng chung bộ lọc thời gian, phường, loại hình, nguồn, nhóm người đăng. Dashboard 4 lọc theo thời gian, môi giới, nhóm, phường. Drill-down quận cũ → phường mới. Dashboard nhúng trong website tích hợp (cổng 8090) và trên trang chủ EspoCRM | 2 biểu đồ chưa có số: tỉ lệ chuyển đổi (chưa có lead ký gửi) và số ngày hiển thị (chưa có tin nào được thấy ít nhất 2 ngày rồi biến mất) | [kq4-01](anh-ket-qua/kq4-01-dashboard-1-tong-quan-thi-truong.png), [kq4-02](anh-ket-qua/kq4-02-dashboard-2-nguon-cung-khu-vuc.png), [kq4-03](anh-ket-qua/kq4-03-dashboard-3-gia-thue.png), [kq4-04](anh-ket-qua/kq4-04-dashboard-4-lead-va-owner-score.png), [kq4-05](anh-ket-qua/kq4-05-dashboard-nhung-trong-espocrm.png) |
| 5 | Khuyến nghị hằng tuần và email cảnh báo tự động | **Hoàn thành** | 4 loại khuyến nghị, ghi lên lead và gửi email. Cảnh báo chạy 15 phút/lần, khuyến nghị chạy thứ Hai 07:00. Đã cấu hình SMTP, email cảnh báo và tổng hợp tuần gửi thật tới trưởng nhóm | — | [kq5-01](anh-ket-qua/kq5-01-email-khuyen-nghi-tuan.png), [kq3-03](anh-ket-qua/kq3-03-crm-chi-tiet-lead-gop-tin-an-sdt.png) |
| 6 | SĐT mã hóa, dữ liệu tự xóa theo hạn | **Hoàn thành** | 4.137 SĐT mã hóa (pgcrypto); kho `dw` chỉ lưu bản băm. Xóa lead không chuyển đổi quá 90 ngày, chạy lúc 02:00. Xóa ngay khi chủ nhà yêu cầu. Có lệnh xóa toàn bộ cuối đồ án. Mỗi lần xem SĐT đều ghi log | — | [kq6-01](anh-ket-qua/kq6-01-bao-ve-du-lieu-ca-nhan.png), [kq6-02](anh-ket-qua/kq6-02-nut-lien-he-hien-sdt-co-ghi-log.png) |
| 7 | Mã nguồn GitHub, chạy bằng một lệnh Docker Compose; báo cáo, slide, video demo | **Một phần** | Mã nguồn trên GitHub. `docker compose up -d --build`, rồi bấm "Khởi tạo hệ thống" (khoảng 15–20 phút, đã thử trên máy trắng ngày 17/12). Báo cáo kết quả này và ảnh minh họa | Slide, video demo | [kq1-01](anh-ket-qua/kq1-01-tong-quan-dich-vu-va-kho.png), [kq1-06](anh-ket-qua/kq1-06-log-khoi-tao-thu-thap-toan-bo.png) |

### 1.2. Câu hỏi nghiệp vụ trong đề cương (mục 3.3)

| Câu hỏi | Trả lời được ở | Trạng thái |
|---|---|---|
| Khu vực nào nhiều nhà chính chủ nhất? | Dashboard 2: bản đồ nhiệt, cây quận cũ → phường, bảng nguồn cung theo phường | Có số (mục 3.2) |
| Giá trung vị theo phường, loại hình thay đổi thế nào? | Dashboard 3: bảng phường × loại hình, giá theo tuần | Có số. Xu hướng theo tuần mới có ý nghĩa khi lịch thu thập chạy đều nhiều tuần |
| Tỉ lệ chính chủ / môi giới trên từng nguồn? | Dashboard 1: tỉ lệ chính chủ theo nguồn, cơ cấu người đăng | Có số (mục 3.1) |
| Lead nào nên liên hệ trước? | Khuyến nghị "Lead nên gọi trước", điểm Owner Score và "Thứ tự nên gọi" trên từng lead | Có |
| Môi giới nào chuyển đổi tốt, lead nghẽn ở đâu? | Dashboard 4: chuyển đổi theo môi giới, số giờ ở mỗi trạng thái | Chưa có số (chưa có lead ký gửi thật) |
| Tin nào giá thấp bất thường? | Dashboard 3: bảng tin giá thấp bất thường | Có số: 194 tin |

---

## 2. Thu thập và kho dữ liệu

| Nguồn | Cách lấy | Bản ghi thô | Tin trong kho | Tin còn hạn |
|---|---|---:|---:|---:|
| Phongtro123 | Scrapy: JSON-LD và thời gian đăng trên trang danh mục; ngày đăng, ngày hết hạn, người đăng ở trang chi tiết | 5.270 | 5.016 | 94 |
| Chợ Tốt | API JSON công khai, khoảng 1 request/giây | 4.749 | 4.747 | 4.747 |

- **Thu thập có kiểm soát:** tuân thủ robots.txt, giãn cách khoảng 4 giây giữa các request Phongtro123, dừng khi gặp
  403, 429 hoặc captcha, không mở SĐT bị che. Lần khởi tạo thu thập toàn bộ không bị nguồn nào chặn.
- **Dữ liệu thô là nguồn chính, kho ẩn danh chỉ để dự phòng:**
  - Nguồn nào mất mạng hoặc lỗi thì nạp bản lưu dữ liệu thô.
  - Không có bản lưu thì nạp phần của nguồn đó từ kho ẩn danh `src/database/fallback/dw_snapshot.sql.gz`.
  - Có mạng lại thì dữ liệu dự phòng được thay bằng dữ liệu thật.
  - Đã kiểm tra đủ 4 tình huống: mất mạng hoàn toàn, chỉ một nguồn lỗi, lỗi lặp lại, có mạng lại.
- **Loại tin hết hạn:**
  - Danh mục Phongtro123 vẫn liệt kê tin hết hạn; trang 300 còn tin năm 2019.
  - Crawler đọc thời gian đăng của từng tin và dừng ở trang toàn tin cũ hơn 60 ngày.
  - Tin quá "Ngày hết hạn", hoặc không rõ ngày đăng / cập nhật trong 30 ngày, không được tính là đang hiển thị.
  - Có 4.922 tin Phongtro123 đã thu thập trước khi có bước lọc này. Chúng được giữ làm lịch sử và không tính vào thị trường.

| Độ đầy đủ sau ETL (tin còn hạn) | Phongtro123 | Chợ Tốt |
|---|---:|---:|
| Giá | 100% | 100% |
| Diện tích | 61,7% | 67,7% |
| Loại hình | 98,9% | 100% |
| Phường (đã đổi địa chỉ cũ sang phường mới) | 100% | 100% |
| Số phòng ngủ | 3,2% (phần lớn là phòng trọ, không có phòng ngủ) | 63,3% |

**Star schema** (`docs/star-schema.md`):
- Fact: `fact_listing`, `fact_owner_score`, `fact_lead_activity`.
- Dim: `dim_time`, `dim_location`, `dim_source`, `dim_property_type`, `dim_poster`, `dim_model`,
  `dim_lead_status`, `dim_broker`.

---

## 3. Số liệu trên dashboard

### 3.1. Dashboard 1 – Tổng quan thị trường cho thuê

Ảnh: [kq4-01-dashboard-1-tong-quan-thi-truong.png](anh-ket-qua/kq4-01-dashboard-1-tong-quan-thi-truong.png)

| KPI | Giá trị |
|---|---:|
| Số tin đang cho thuê (còn hạn) | 4.841 |
| Tỉ lệ chính chủ (theo số tin) | 15,6% |
| Giá thuê trung vị | 7.500.000 đ |
| Giá/m² trung vị | 166.667 đ |

**Cơ cấu người đăng** (theo số tin):

| Nhóm | Số tin | Tỉ lệ |
|---|---:|---:|
| Môi giới | 3.350 | 69,2% |
| Chính chủ | 756 | 15,6% |
| Vận hành CC mini | 536 | 11,1% |
| Chưa xác định | 111 | 2,3% |
| Pass phòng/ở ghép | 88 | 1,8% |

**Tỉ lệ chính chủ theo nguồn:**

| Nguồn | Số tin | Tin chính chủ | Tỉ lệ |
|---|---:|---:|---:|
| Chợ Tốt | 4.747 | 700 | 14,7% |
| Phongtro123.com | 94 | 56 | 59,6% |

**Bảng "Tỉ lệ bóc tách theo nguồn"** (hàng cuối dashboard 1, tính trên **mọi tin đã thu thập**):

| Nguồn | Số tin | Trang nguồn cho sẵn | Từ khóa, regex | AI | Lấy đủ dữ liệu | Không lấy đủ | Tỉ lệ thành công |
|---|---:|---:|---:|---:|---:|---:|---:|
| Phongtro123.com | 5.016 | 1.875 | 2.970 | 171 | 1.755 | 3.261 | 35,0% |
| Chợ Tốt | 4.747 | 3.898 | 822 | 27 | 3.062 | 1.685 | 64,5% |
| **Tổng** | **9.763** | **5.773** | **3.792** | **198** | **4.817** | **4.946** | **49,3%** |

Tỉ lệ của Phongtro123 thấp vì khoảng 4.900 tin hết hạn chỉ có dữ liệu trang danh mục, thường thiếu diện tích. Trên tin còn
hạn, tỉ lệ là 61,7% với Phongtro123 và 64,4% cho cả hai nguồn (mục 4.1).

### 3.2. Dashboard 2 – Nguồn cung theo khu vực

Ảnh: [kq4-02-dashboard-2-nguon-cung-khu-vuc.png](anh-ket-qua/kq4-02-dashboard-2-nguon-cung-khu-vuc.png)

**Tin chính chủ theo quận cũ** (6 quận đầu):

| Quận cũ | Tin chính chủ | Tổng tin |
|---|---:|---:|
| Hoàng Mai | 89 | 428 |
| Nam Từ Liêm | 82 | 877 |
| Cầu Giấy | 73 | 481 |
| Hai Bà Trưng | 70 | 214 |
| Đống Đa | 68 | 319 |
| Thanh Xuân | 68 | 364 |

**Bảng "Nguồn cung theo phường"** (sắp theo số tin chính chủ, 6 dòng đầu). Bảng nhóm theo cặp quận cũ × phường mới:

| Quận cũ | Phường | Tổng tin | Tin chính chủ | Tỉ lệ chính chủ | Giá trung vị |
|---|---|---:|---:|---:|---:|
| Thanh Xuân | Phường Khương Đình | 229 | 36 | 15,7% | 4.600.000 |
| Cầu Giấy | Phường Nghĩa Đô | 111 | 35 | 31,5% | 6.300.000 |
| Nam Từ Liêm | Phường Từ Liêm | 377 | 33 | 8,8% | 7.500.000 |
| Hai Bà Trưng | Phường Bạch Mai | 70 | 28 | 40,0% | 6.390.000 |
| Hà Đông | Phường Hà Đông | 132 | 26 | 19,7% | 5.950.000 |
| Hoàng Mai | Phường Tương Mai | 75 | 26 | 34,7% | 5.700.000 |

"Số ngày hiển thị trung vị" chưa có số. Biểu đồ chỉ tính tin đã được thấy ít nhất 2 ngày rồi mới biến mất khỏi nguồn,
và số liệu được chốt ngay sau lần khởi tạo.

### 3.3. Dashboard 3 – Giá thuê

Ảnh: [kq4-03-dashboard-3-gia-thue.png](anh-ket-qua/kq4-03-dashboard-3-gia-thue.png). Cột chính chủ / môi giới đọc bằng
bộ lọc **Nhóm người đăng**.

| Loại hình | Số tin | Giá trung vị | Giá/m² trung vị | Trung vị chính chủ | Trung vị môi giới |
|---|---:|---:|---:|---:|---:|
| Chung cư | 1.921 | 9.500.000 | 156.250 | 10.000.000 | 9.500.000 |
| Nhà nguyên căn | 1.180 | 12.000.000 | 283.333 | 9.000.000 | 13.000.000 |
| Phòng trọ | 1.057 | 3.500.000 | 133.333 | 3.000.000 | 3.700.000 |
| Căn hộ mini/dịch vụ | 682 | 5.000.000 | 165.549 | 4.800.000 | 5.550.000 |

**Tin giá thấp bất thường** (thấp hơn 40% trung vị cùng phường × loại hình): 194 tin. Trung bình các tin này chỉ bằng
30% giá trung vị.

| Nhóm người đăng | Tin bất thường | Tổng tin của nhóm | Tỉ lệ |
|---|---:|---:|---:|
| Chưa xác định | 11 | 111 | 9,9% |
| Pass phòng/ở ghép | 7 | 88 | 8,0% |
| Chính chủ | 56 | 756 | 7,4% |
| Vận hành CC mini | 24 | 536 | 4,5% |
| Môi giới | 96 | 3.350 | 2,9% |

### 3.4. Dashboard 4 – Lead và hiệu suất môi giới

Ảnh: [kq4-04-dashboard-4-lead-va-owner-score.png](anh-ket-qua/kq4-04-dashboard-4-lead-va-owner-score.png)

| KPI | Định nghĩa | Giá trị |
|---|---|---:|
| Số lead | Lead trong EspoCRM | 45 (44 Mới, 1 Đang liên hệ) |
| Tỉ lệ chuyển đổi | Lead Đã ký gửi / lead đã liên hệ | 0% (chưa có lead ký gửi) |
| **Owner Score** | Tỉ lệ người đăng AI dự đoán là chính chủ | **63,9%** (1.150 / 1.800) |
| **Độ chính xác Owner Score (AI / từ khóa)** | Trong số người từ khóa gán chính chủ, tỉ lệ AI cũng cho là chính chủ | **80,3%** (746 / 929) |
| Lead Mới quá 3 ngày | | 0 |

**Biểu đồ "Từ khóa xếp → AI xếp" (số người đăng):**

| Từ khóa xếp | AI xếp chính chủ | AI xếp vận hành CC mini | AI xếp môi giới | AI xếp pass phòng | AI chưa xác định | Tổng |
|---|---:|---:|---:|---:|---:|---:|
| Chính chủ | **746** | 70 | 49 | 3 | 61 | 929 |
| Pass phòng/ở ghép | 3 | 0 | 0 | 39 | 1 | 43 |
| Từ khóa không xếp | 401 | 148 | 211 | 40 | 28 | 828 |

- Với 929 người tự ghi "chính chủ", AI đồng ý 80,3%. Phần còn lại AI phát hiện là vận hành chung cư mini (70),
  môi giới (49) hoặc chưa đủ căn cứ (61), nhờ xét hành vi đăng tin, việc mà từ khóa không làm được.
- Trong 828 người từ khóa không xếp được, **AI xếp thêm 401 chính chủ** (tin không ghi chữ "chính chủ") và 211 môi giới.

**Lead khác "chính chủ" ở đâu.** "Chính chủ" là nhóm AI xếp cho một người đăng; dashboard 1 đếm theo **tin**. "Lead" là
chủ nhà chính chủ mà môi giới **gọi được ngay**, nên phải qua thêm các điều kiện sau:

| Bước | Số lượng |
|---|---:|
| Người đăng AI xếp chính chủ | 1.150 người |
| … có SĐT (Chợ Tốt che số; chỉ có số qua Phongtro123 hoặc khi gộp được với Phongtro123) và không có dấu hiệu môi giới (dưới 10 tin, dưới 4 phường) | 515 ứng viên |
| … có tin còn hạn đăng trong 14 ngày; mỗi chủ nhà gộp thành 1 lead | **45 lead** |

Lộc đã viết công cụ giả lập xác minh (`crm.simulate_l3`). Công cụ **không chạy trên máy thật**, để số giả lập không
lẫn vào dashboard thật.

---

## 4. Mô hình AI

### 4.1. Bóc tách thông tin

Ảnh: [kq2-01-phan-tich-ai-boc-tach-va-owner-score.png](anh-ket-qua/kq2-01-phan-tich-ai-boc-tach-va-owner-score.png)

**Các trường cần lấy cho mỗi tin:** giá, diện tích, loại hình; thêm số phòng ngủ với nhà nguyên căn và chung cư.

**Tin còn hạn lấy dữ liệu bằng cách nào** (mỗi tin xếp vào cách cao nhất đã dùng):

| Cách lấy | Phongtro123 | Chợ Tốt | Tổng | Tỉ lệ |
|---|---:|---:|---:|---:|
| Trang nguồn cho sẵn (trường có cấu trúc, không cần bóc tách) | 59 | 3.898 | 3.957 | 81,7% |
| Từ khóa, regex trên tiêu đề và mô tả (tầng 1) | 35 | 822 | 857 | 17,7% |
| AI: API `/extract` (regex + underthesea) và tầng 3 (kiểm chứng, Gemini) | 0 | 27 | 27 | 0,6% |
| **Tổng** | **94** | **4.747** | **4.841** | **100%** |

**Tỉ lệ bóc tách thành công trên tin còn hạn:**

| | Phongtro123 | Chợ Tốt | Tổng |
|---|---:|---:|---:|
| Lấy được đủ dữ liệu | 58 | 3.062 | **3.120** |
| Không lấy được đủ dữ liệu | 36 | 1.685 | **1.721** |
| **Tỉ lệ thành công** | **61,7%** | **64,5%** | **64,4%** |

Tin không lấy đủ dữ liệu chủ yếu là tin **không ghi thông tin đó** trong tiêu đề và mô tả (thường thiếu diện tích hoặc
số phòng ngủ). Phongtro123 thấp hơn kỳ trước (99,8% ngày 16/12): kỳ trước mọi tin đã được mở trang chi tiết (có diện
tích), còn lần thu thập này mỗi lượt chỉ mở 40 trang chi tiết; tin còn lại chỉ có JSON-LD trang danh mục.

Gemini chỉ nhận cụm bằng chứng ngắn (ví dụ `"9tr"`, `"8tr"`), không nhận nguyên văn tin, tên hay SĐT. Câu trả lời
phải qua bộ kiểm chứng: giá trị phải có trong văn bản gốc và đúng ngữ cảnh (không phải tiền cọc, không phải
khoảng giá).

| Tầng 3 (tin còn thiếu trường sau regex + underthesea) | Số tin |
|---|---:|
| Văn bản không có bằng chứng (tin không ghi thông tin đó), không gọi Gemini | 1.195 |
| Gửi Gemini nhưng giá trị không khớp văn bản gốc, bị loại | 4 |
| Gửi Gemini và điền được | 1 |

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
- Owner Score 63,9%; độ chính xác so với từ khóa 80,3% (mục 3.4).
- Gemini đã chấm 1.800 người đăng. Mỗi lượt chấm tối đa 600 người, **ưu tiên người có SĐT và tin còn hạn đăng gần đây**
  (sắp thành lead), rồi đến người còn tin hiển thị. Gemini đọc tiêu đề đã che SĐT và hành vi đăng: số tin, số phường,
  số loại hình, tin công ty.
- Baseline từ khóa không được quyết định lead.
- Người đăng từ 10 tin hoặc ở từ 4 phường không thành lead.

**Đo trên lead xác minh** (đo ngày 16/12 trên bộ dữ liệu kỳ trước: 80 lead do Lộc đóng vai môi giới đọc tin; 61 lead đủ
căn cứ, 19 lead không đủ căn cứ):

| Nhóm thật | Số lead | Hệ thống xếp |
|---|---:|---|
| Chính chủ | 43 (70,5%) | Chính chủ: đúng |
| Vận hành CC mini | 9 | Chính chủ: sai |
| Môi giới | 9 | Chính chủ: sai |

→ Theo nhãn xác minh: **precision chính chủ 70,5%.** Số này khắt khe hơn chỉ số so với từ khóa, vì nhãn xác minh bắt
được cả các ca AI và từ khóa cùng sai. Lỗi chính là nhầm đơn vị vận hành chung cư mini ("CCMN", "giá từ …", nhiều phòng
cùng tòa) và môi giới tự ghi "chính chủ".

**Hướng nâng precision:**
1. Triển khai LR2: precision 88,9% trên tập test.
2. Đã đo Gemini và Gemini + luật chặn trên toàn bộ nhãn tay (bảng trên); Gemini thấp hơn LR2 ở precision chính chủ.
   Còn đo trên đúng 37 mẫu test khi có `split.json` của LR2.
3. Thêm dấu hiệu nhận diện vận hành chung cư mini.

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

---

## 5. Insight cho môi giới

Mọi số dưới đây lấy từ dashboard như ở mục 3, chỉ tính tin còn hạn.

1. **Chợ Tốt có nhiều tin chính chủ nhất về số lượng, Phongtro123 có tỉ lệ cao nhất.** 59,6% tin Phongtro123 là chính
   chủ, Chợ Tốt chỉ 14,7%. Nhưng Phongtro123 chỉ còn 94 tin hiệu lực, nên Chợ Tốt vẫn chiếm 700/756 tin chính chủ (92,6%).
   → Tin Phongtro123 có SĐT nên thành lead ngay, cần gọi sớm vì tin hết hạn sau vài tuần. Chợ Tốt che số, nên môi giới
   liên hệ qua kênh chat của Chợ Tốt, và ưu tiên người đăng ít tin.
2. **Phường nhiều tin chưa chắc nhiều chính chủ.** Phường Từ Liêm (quận Nam Từ Liêm cũ) nhiều tin nhất (377) nhưng chỉ
   8,8% là chính chủ. Bạch Mai (40,0%), Tương Mai (34,7%) và Nghĩa Đô phần thuộc Cầu Giấy cũ (31,5%) ít tin hơn nhưng
   tỉ lệ chính chủ cao gấp 3,5–4,5 lần.
   → Ưu tiên phường có tỉ lệ chính chủ cao, không chỉ nhìn tổng số tin.
3. **Tin chính chủ rẻ hơn tin môi giới:**
   - Nhà nguyên căn: 9,0 so với 13,0 triệu (-31%).
   - Phòng trọ: 3,0 so với 3,7 triệu (-19%).
   - Căn hộ mini: 4,8 so với 5,55 triệu (-14%).
   - Chung cư chính chủ có giá trung vị cao hơn (10,0 so với 9,5 triệu), nhưng giá/m² thấp hơn (145 nghìn so với
     157 nghìn).
   → Dùng mức chênh này khi thương lượng ký gửi.
4. **Tin giá thấp bất thường phần lớn không phải tin mồi của môi giới.** Tỉ lệ bất thường của môi giới chỉ 2,9%, thấp hơn
   pass phòng / ở ghép (8,0%) và chính chủ (7,4%). Lý do thường là giá ghi theo người, theo giường, hoặc chủ nhà để giá
   thấp khi đăng.
   → Đọc kỹ tin giá rẻ trước khi coi là cơ hội.

---

## 6. Tự động hóa, bảo vệ dữ liệu, kiểm thử

**Lịch tự động** (cấu hình sẵn; trên máy chốt số liệu đang tắt, chờ hỏi giảng viên):

| Việc | Thời điểm |
|---|---|
| Thu thập → ETL → AI → tạo lead → cảnh báo | 6h, 12h, 18h |
| Cảnh báo | Mỗi 15 phút |
| Đồng bộ lead | 23:30 |
| Xóa dữ liệu quá hạn | 02:00 |
| Khuyến nghị | Thứ Hai 07:00 |

**Bảo vệ dữ liệu cá nhân** (ảnh [kq6-01](anh-ket-qua/kq6-01-bao-ve-du-lieu-ca-nhan.png),
[kq6-02](anh-ket-qua/kq6-02-nut-lien-he-hien-sdt-co-ghi-log.png)):
- SĐT mã hóa bằng pgcrypto; kho `dw` và kho ẩn danh dự phòng chỉ có bản băm.
- SĐT ẩn với mọi vai trò, kể cả quản trị; chỉ xem qua nút "Liên hệ", mỗi lần xem ghi log.
- Xóa theo yêu cầu chủ nhà, xóa lead không chuyển đổi quá 90 ngày, xóa toàn bộ dữ liệu thật cuối đồ án (gõ `XOA-HET`).

**Kiểm thử:**

| Loại | Kết quả |
|---|---|
| Unit test backend | 131 đạt, 8 bỏ qua (cần EspoCRM riêng) |
| Unit test AI | 441/441 (đo ngày 16/12) |
| Playwright: website tích hợp, 3 vai trò, trên dữ liệu thu thập ngày 17/12 | 31/31 |
| Dự phòng khi mất mạng / nguồn lỗi (CSDL thử riêng) | 4/4 tình huống |
| Kịch bản quyền quyết định Owner Score trên PostgreSQL | 8/8 (đo ngày 16/12) |

---

## 7. Việc còn lại để hoàn thành kết quả dự kiến

| Việc | Giúp đạt mục | Người làm |
|---|---|---|
| Triển khai LR2 trên máy thật, đo trên tập test | 1.1 #2b | Hiếu gửi mô hình, Thịnh triển khai |
| Gán nhãn 100 tin, tính F1 bóc tách | 1.1 #2a | Hiếu |
| Hỏi giảng viên rồi bật lịch tự động, để có xu hướng giá theo tuần và số ngày hiển thị | 1.1 #1, #4 | Thịnh |
| Chăm sóc và xác minh lead thật trên CRM để dashboard 4 có số chuyển đổi | 1.1 #3, #4 | Lộc và nhóm |
| Slide, video demo (ảnh minh họa trong `docs/anh-ket-qua/`) | 1.1 #7 | Cả nhóm |
