# Insight thị trường cho thuê Hà Nội (Phase 6, tiêu chí e)

Người viết: Lộc. Số liệu lấy từ kho thật `src/database/06_dw_snapshot.sql.gz` (bản ngày 15/12/2026), gồm 9.630 tin
từ Phongtro123.com và Chợ Tốt. Truy vấn nằm trong [src/backend/recommend/insights.sql](../src/backend/recommend/insights.sql).

**Cách tính:**

- "Gần đây" tính theo ngày có dữ liệu mới nhất trong kho (`dw.v_kpi_config.ref_date` = 15/12/2026), không theo ngày chạy.
  "4 tuần" là từ 18/11 đến 15/12/2026; "90 ngày" là từ 17/09 đến 15/12/2026.
- Nhóm người đăng (Chính chủ / Môi giới / Vận hành CC mini / Pass phòng, ở ghép) do **baseline từ khóa và Gemini** xếp.
  Mô hình Logistic Regression chưa được train. Khi có LR thì chạy lại `insights.sql` và cập nhật số liệu.
  Trên toàn kho chỉ còn 1,2% tin (119/9.630) "Chưa xác định".
- Giá trung vị không tính các tin có giá thấp bất thường (dưới 40% trung vị cùng phường và loại hình).
- Insight 1–4 là số liệu thật, không lấy từ dữ liệu giả của stack kiểm thử. Insight 5 dùng bước xác minh
  **giả lập** (L3), đã ghi rõ ở phần đó.

Tổng quan kho: 4.138 tin chính chủ (43,0%), 3.672 tin môi giới (38,1%), 1.293 tin vận hành CC mini (13,4%),
408 tin pass phòng / ở ghép (4,2%).

---

## Insight 1. Nguồn chính chủ tập trung ở vài phường, nhưng phường nhiều tin chưa chắc nhiều chính chủ

**Phát hiện** (truy vấn I1, 4 tuần gần nhất):

Trong 4 tuần có 3.306 tin mới, trong đó 695 tin chính chủ (21,0%), nằm ở 62 phường. 5 phường dẫn đầu
chiếm 136 tin, tức **19,6% nguồn chính chủ của toàn thành phố**:

| Phường | Quận cũ | Tin mới | Tin chính chủ | % chính chủ | % nguồn chính chủ toàn TP |
|---|---|---:|---:|---:|---:|
| Phường Bạch Mai | Hai Bà Trưng | 56 | 29 | **51,8%** | 4,2% |
| Phường Tây Mỗ | Nam Từ Liêm | 191 | 28 | 14,7% | 4,0% |
| Phường Từ Liêm | Nam Từ Liêm | 250 | 27 | 10,8% | 3,9% |
| Phường Ngọc Hà | Ba Đình | 111 | 27 | 24,3% | 3,9% |
| Phường Khương Đình | Thanh Xuân | 153 | 25 | 16,3% | 3,6% |

Có hai kiểu phường khác nhau:

- **Bạch Mai và Ngọc Hà:** ít tin nhưng tỉ lệ chính chủ cao (51,8% và 24,3%, so với 21,0% toàn thành phố).
- **Từ Liêm và Tây Mỗ:** nhiều tin nhất (250 và 191 tin) nhưng chủ yếu do môi giới đăng.
  Ở Phường Từ Liêm, chỉ khoảng 1 trong 9 tin là chính chủ.

**Biểu đồ minh họa:** dashboard **2. Nguồn cung theo khu vực**, gồm chart "Bản đồ nhiệt tin chính chủ theo phường"
và bảng "Nguồn cung theo phường" (sắp theo cột "Tin chính chủ").

![Bản đồ nhiệt tin chính chủ theo phường](img/insights/i1-ban-do-nhiet.png)

**Đề xuất cho môi giới:**

- Ưu tiên khai thác nguồn ký gửi ở **Bạch Mai** và **Ngọc Hà**: cứ 2–4 tin thì có 1 chủ nhà đăng trực tiếp,
  nên ít tốn công lọc nhất.
- Ở **Từ Liêm** và **Tây Mỗ**, dùng Owner Score để lọc trước khi gọi, đừng gọi lần lượt theo danh sách,
  vì phần lớn số máy là môi giới khác.
- Trưởng nhóm phân vùng theo 5 phường này. Mỗi môi giới phụ trách 1–2 phường để quen chủ nhà trong khu vực.

---

## Insight 2. Phongtro123 cho 80% nguồn chính chủ, còn Chợ Tốt chủ yếu là môi giới

**Phát hiện** (truy vấn I2, toàn kho):

| Nguồn | Số tin | Chính chủ | Môi giới | Vận hành CC mini | Pass phòng / ở ghép |
|---|---:|---:|---:|---:|---:|
| Phongtro123.com | 4.999 | **66,0%** (3.300) | 8,5% | 17,8% | 6,2% |
| Chợ Tốt | 4.631 | 18,1% (838) | **70,1%** | 8,7% | 2,1% |

Số tin của hai nguồn gần bằng nhau. Tuy vậy, **3.300 / 4.138 tin chính chủ (79,7%) đến từ Phongtro123**.
Trên Chợ Tốt, cứ 10 tin thì 7 tin do môi giới đăng.

**Biểu đồ minh họa:** dashboard **1. Tổng quan thị trường cho thuê**, gồm chart "Tỉ lệ chính chủ theo nguồn"
và "Cơ cấu người đăng".

![Tỉ lệ chính chủ theo nguồn](img/insights/i2-ti-le-theo-nguon.png)

**Đề xuất cho môi giới:**

- Tìm chủ nhà ký gửi thì **ưu tiên Phongtro123**: tỉ lệ gọi trúng chủ nhà cao gấp khoảng 3,6 lần Chợ Tốt.
- Chợ Tốt hợp để **theo dõi giá và đối thủ**: biết môi giới khác đang chào giá bao nhiêu và ở khu nào.
- Với nhóm phát triển: khi tăng tần suất thu thập, ưu tiên Phongtro123. Nguồn mới thêm sau này cũng nên được đánh giá
  bằng tỉ lệ chính chủ như bảng trên.

---

## Insight 3. Tin chính chủ rẻ hơn tin môi giới 14–23% ở cùng loại hình

**Phát hiện** (90 ngày gần nhất, giá trung vị, đã bỏ tin giá bất thường):

| Loại hình | Giá trung vị chính chủ | Giá trung vị môi giới | Chênh lệch | Giá/m² chính chủ | Giá/m² môi giới |
|---|---:|---:|---:|---:|---:|
| Phòng trọ | 3,0 triệu (425 tin) | 3,9 triệu (586 tin) | **-23,1%** | 125 nghìn | 133 nghìn |
| Nhà nguyên căn | 10,5 triệu (214 tin) | 12,5 triệu (960 tin) | **-16,0%** | 267 nghìn | 300 nghìn |
| Căn hộ mini / dịch vụ | 4,75 triệu (76 tin) | 5,55 triệu (330 tin) | **-14,4%** | 153 nghìn | 171 nghìn |
| Chung cư | 10,0 triệu (192 tin) | 9,0 triệu (1.293 tin) | +11,1% | 145 nghìn | 160 nghìn |

- Với phòng trọ, nhà nguyên căn và căn hộ mini, tin chính chủ rẻ hơn rõ rệt.
- Chung cư chính chủ có giá trung vị cao hơn, nhưng **tính theo m² vẫn rẻ hơn 9,8%**.
  Lý do là chủ nhà chung cư thường cho thuê căn diện tích lớn hơn.
- Mặt bằng chung trong 90 ngày (mọi người đăng): phòng trọ 3,5 triệu (25 m²), căn hộ mini 5,0 triệu (30 m²),
  chung cư 9,0 triệu (68 m²), nhà nguyên căn 12,0 triệu (45 m²).

**Biểu đồ minh họa:** dashboard **3. Giá thuê**, gồm chart "Giá thuê trung vị: phường × loại hình"
và "Phân bố giá thuê". Lọc "Nhóm người đăng" lần lượt là Chính chủ và Môi giới để so sánh.

![Giá thuê trung vị theo loại hình](img/insights/i3-gia-theo-loai-hinh.png)

**Đề xuất cho môi giới:**

- Khi nhận ký gửi từ chủ nhà phòng trọ, căn hộ mini hoặc nhà nguyên căn, có **khoảng 14–23% để định giá chào thuê**
  mà vẫn ngang mặt bằng tin môi giới. Đây là cơ sở để thương lượng phí môi giới với chủ nhà.
- Với khách thuê nhạy cảm về giá (sinh viên, người đi làm thuê phòng trọ), giới thiệu nguồn chính chủ là lợi thế cạnh tranh.
  Phòng trọ chính chủ trung vị 3,0 triệu, rẻ hơn tin môi giới 900 nghìn/tháng.
- Chung cư thì so sánh theo **giá/m²**, không so theo giá cả căn, để không định giá sai.

---

## Insight 4. Tin giá thấp bất thường phần lớn là tin pass phòng / ở ghép, không phải tin mồi của môi giới

**Phát hiện** (truy vấn I7 và `dw.v_price_anomaly`): có 491 tin giá thấp hơn 40% trung vị cùng phường và loại hình
(Phongtro123: 318 tin, Chợ Tốt: 173 tin). Trung bình các tin này chỉ bằng khoảng 30% giá trung vị.

| Nhóm người đăng | Tin giá bất thường | Tổng tin của nhóm | Tỉ lệ bất thường |
|---|---:|---:|---:|
| Pass phòng / ở ghép | 87 | 408 | **21,3%** |
| Vận hành CC mini | 79 | 1.293 | 6,1% |
| Chính chủ | 215 | 4.138 | 5,2% |
| Môi giới | 98 | 3.672 | **2,7%** |

- Tỉ lệ tin giá bất thường của **pass phòng / ở ghép cao gấp khoảng 8 lần môi giới**.
  Lý do thường là giá ghi theo một người hoặc một giường, không phải cả phòng.
- Tin môi giới hiếm khi có giá bất thường (2,7%), nên giả thuyết "môi giới đăng giá thấp để câu khách"
  **không được dữ liệu ủng hộ**.
- Theo loại hình, phòng trọ có nhiều tin bất thường nhất (225 tin), sau đó là căn hộ mini (147 tin).

**Biểu đồ minh họa:** dashboard **3. Giá thuê**, bảng "Tin giá thấp bất thường (< 40% trung vị cùng phường × loại hình)".

![Tin giá thấp bất thường](img/insights/i4-tin-gia-bat-thuong.png)

**Đề xuất cho môi giới:**

- Khi tư vấn giá cho khách hoặc chủ nhà, **bỏ qua tin giá thấp bất thường** và dùng giá trung vị trên dashboard
  (đã loại các tin này). Nếu không, giá tham khảo sẽ bị kéo xuống.
- Gặp tin rẻ bất thường thì kiểm tra trước tin đó có phải ở ghép, pass lại hay giá theo người không,
  rồi mới tính là nguồn hàng.
- Với nhóm phát triển: có thể bổ sung luật tách tin ở ghép (giá theo người) trước khi tính trung vị.
  Việc này giúp các tin bị đánh dấu bất thường là những tin thật sự đáng ngờ.

---

## Insight 5 (GIẢ LẬP). Khoảng 30% lead "chính chủ" thực ra là môi giới hoặc đơn vị vận hành

> **Số liệu giả lập (L3).** Nhóm không gọi điện được cho người đăng để xác minh, nên bước xác minh được **giả lập**:
> người đóng vai môi giới đọc tiêu đề tin và hành vi đăng (số tin, số khu vực) của 80 lead, rồi chọn nhóm thật
> theo quy tắc gán nhãn H1. Không đủ căn cứ thì bỏ qua. Quyết định và lý do từng lead nằm trong
> [docs/l3-gia-lap.csv](l3-gia-lap.csv); dữ liệu được ghi vào kho bằng `python -m crm.simulate_l3` (mã lead `SIM-…`).
> Đây **không phải** xác minh bằng cuộc gọi, và kho hiện chỉ có tiêu đề tin, không có mô tả đầy đủ.

**Phát hiện** (truy vấn I5 và `dw.v_owner_score_eval`):

Trong 80 lead mẫu (mô hình đều đoán là chính chủ), 61 lead được xác minh và 19 lead không đủ căn cứ:

| Nhóm thật sau xác minh | Số lead | Tỉ lệ |
|---|---:|---:|
| Chính chủ (đoán đúng) | 43 | **70,5%** |
| Vận hành chung cư mini | 9 | 14,8% |
| Môi giới | 9 | 14,8% |

Chia theo cách chấm đã đưa người đăng thành lead (mô hình LR `owner_score` chưa train nên chưa có trong bảng):

| Cách chấm | Lead đã xác minh | Đúng | Độ chính xác | Lỗi hay gặp |
|---|---:|---:|---:|---|
| Gemini (phân loại người đăng baseline chưa xếp được) | 52 | 36 | 69,2% | 9 đơn vị vận hành CC mini, 7 môi giới |
| Baseline từ khóa ("chính chủ"…) | 9 | 7 | 77,8% | 2 môi giới tự ghi "chính chủ" |

- Lỗi lớn nhất của Gemini là **nhầm đơn vị vận hành chung cư mini thành chủ nhà**: các tin "Cho thuê CCMN…",
  "phòng từ 18m2 đến 20m2", "giá từ 2,5tr" là nhiều phòng trong một tòa do bên vận hành cho thuê.
- Baseline từ khóa bị lừa bởi môi giới tự ghi "chính chủ" trong tiêu đề, ví dụ "Chính Chủ – Còn Duy Nhất 2 Phòng…
  Giá Chuẩn 3tr1" hay "Chính chủ… giá từ 9,2 triệu, MPDV 3 năm". Mẫu của baseline chỉ có 9 lead nên
  chưa đủ để so sánh chắc chắn với Gemini.

**Biểu đồ minh họa:** dashboard **4. Lead và hiệu suất môi giới**, chart "Độ chính xác Owner Score theo tuần
(so với baseline từ khóa)" và các KPI "Độ chính xác Owner Score", "Độ chính xác baseline từ khóa".

![Độ chính xác Owner Score (giả lập)](img/insights/i5-do-chinh-xac-gia-lap.png)

**Đề xuất:**

- Với môi giới: trước khi gọi, đọc lại tiêu đề. Có "CCMN", "giá từ…", "phòng từ … m2 đến … m2" thì nhiều khả năng
  là đơn vị vận hành chứ không phải chủ nhà. Họ vẫn là nguồn hàng, nhưng cách tiếp cận và mức phí khác.
- Không tin chữ "chính chủ" trong tiêu đề nếu đi kèm văn phong rao bán ("còn duy nhất", "giá chuẩn",
  khuyến mãi phí dịch vụ).
- Với nhóm AI: thêm dấu hiệu "CCMN / giá từ / nhiều diện tích" làm đặc trưng tách nhóm vận hành CC mini
  khi train LR. Sau khi có LR thì chạy lại `insights.sql`.

### Về I6 (chỗ nghẽn trong quy trình)

Panel "Số giờ ở mỗi trạng thái" có số, nhưng **không rút ra kết luận được**. Thời gian giữa các bước trong dữ liệu
giả lập là số ngẫu nhiên do script tự đặt khoảng (ví dụ Mới → Đang liên hệ từ 2 đến 48 giờ), không phải hành vi
của môi giới thật. Số liệu chuyển đổi theo môi giới (4 môi giới "giả lập") cũng vậy.
Chỉ dùng phần này để minh họa dashboard hoạt động, không đưa vào phần insight của báo cáo.

## Chưa viết được (chờ dữ liệu)

| Truy vấn | Nội dung | Đang chờ |
|---|---|---|
| I4 | Số ngày hiển thị trung vị theo loại hình (tốc độ cho thuê) | Lịch chạy thu thập nhiều ngày để có tin biến mất (L2). Hiện `dw.v_days_on_market` chưa có dòng nào |
| I6 | Trạng thái lead bị giữ lâu nhất (chỗ nghẽn) | Lead được chăm sóc thật trong EspoCRM; dữ liệu giả lập không dùng được (xem trên) |

## Chạy lại số liệu

```powershell
docker compose exec -T postgres psql -U htkdtm -d htkdtm < src/backend/recommend/insights.sql
```
