# Việc còn lại so với đề cương – Hiếu và Lộc

Thịnh đối chiếu đề cương với code ngày 16/12/2026.

- **Đã đạt:** thu thập, ETL, kho dữ liệu, CRM, 4 dashboard, khuyến nghị và phân quyền.
- **Còn thiếu:** những mục dưới đây. Đây là các mục đề cương ghi **bắt buộc**, thiếu là mất điểm tiêu chí d (mô hình) và e (khuyến nghị).

Làm xong mục nào thì tích vào `docs/tien-do.md`, commit lên nhánh cá nhân rồi báo Thịnh.

---

## HIẾU – AI (đề cương mục 9)

### H1. Gán nhãn 200 người đăng (bộ V4) – Hiếu làm toàn bộ

**Vì sao làm lại:** bộ V1–V3 chỉ có tiêu đề, nên 83% mẫu bị gán `khong_du_can_cu` và không có mẫu môi giới nào. Nhãn cũ lại do AI gợi ý, nên không dùng làm tập test được. Bộ V4 có thêm đoạn mô tả lấy từ RAW và đã chọn đủ cả 4 nhóm.

**Dữ liệu:** Thịnh gửi riêng thư mục `owner_score_v4` (gồm `tasks.json`, `manifest.json`, `label_config.xml`). Đặt vào `%LOCALAPPDATA%\htkdtm-ai\owner_score_v4`. **Không commit, không gửi lên nhóm chat công khai.**

```powershell
# 1. Thêm vào .env (tự đặt): LABEL_STUDIO_PASSWORD=...   LABEL_STUDIO_TOKEN=<chuỗi hex 40 ký tự>
docker compose --profile labeling up -d label-studio          # http://localhost:8091

# 2. Tạo project và nạp cả 200 mẫu (không dùng --member, vì Hiếu gán hết)
$dir = "$env:LOCALAPPDATA\htkdtm-ai\owner_score_v4"
python src\ai\label_studio_setup.py setup --dir $dir

# 3. Gán nhãn trên http://localhost:8091: phím 1-5 chọn nhãn, Ctrl+Enter để Submit
```

**Quy tắc** (đọc kỹ bảng dấu hiệu ở `docs/owner-labeling.md`, mục V4):

- **Tự gán bằng tay, không dùng AI gợi ý.** Bản V1–V3 không dùng làm tập test được chính vì lý do này.
- Chỉ đọc nội dung hiện trên Label Studio. Không gọi điện, không tra tên hay số điện thoại trên mạng.
- Không chắc thì chọn `khong_du_can_cu`.
- Thời gian ước tính khoảng 2–3 giờ (30–40 giây/mẫu). Không cần làm một lần; Label Studio lưu lại tiến độ.

Gán xong thì xuất kết quả và nhập thành tập Gold:

```powershell
python src\ai\label_studio_setup.py export --dir $dir
python src\ai\owner_dataset.py import --manifest "$dir\manifest.json" --input "$dir\annotations.json" --output "$dir\owner_gold.json"
```

**Đạt khi:** mỗi nhóm trong 4 nhóm có ít nhất 20 nhãn hợp lệ. Xem `class_counts` trong kết quả import.

- Nếu nhóm nào dưới 20: báo Thịnh để xuất thêm mẫu cho nhóm đó, bằng `owner_dataset.py export --by-group "moi_gioi=40"` với seed khác.
- Không tự chuyển nhãn yếu thành Gold.

### H2. Huấn luyện và đánh giá Logistic Regression

Đề cương mục 9.2 yêu cầu: Logistic Regression, so sánh với baseline từ khóa, P/R/F1 theo từng nhóm, và chia train/test theo người đăng.

```powershell
python src\ai\train_owner_model.py check --manifest "$dir\manifest.json" --gold "$dir\owner_gold.json"
python src\ai\train_owner_model.py train --manifest "$dir\manifest.json" --gold "$dir\owner_gold.json" --out "$env:LOCALAPPDATA\htkdtm-ai\owner_model_v4"
```

Cần ghi vào `docs/ai-final-report.md`:

| Nội dung | Yêu cầu |
|---|---|
| Bảng P/R/F1 từng nhóm | Cả LR và baseline từ khóa, trên **cùng một tập test** |
| Chia tập | Theo `split_group` (một người đăng không nằm ở cả train lẫn test) |
| Nhãn yếu `company_ad` | Có thì F1 thay đổi thế nào (đề cương mục 9.2) |
| Kết luận | LR có tốt hơn baseline không. Nếu không tốt hơn thì ghi thật, đừng làm đẹp số |

- **Gợi ý:** bộ V4 có thêm trường `description` trong manifest. Nên thử đưa mô tả vào đặc trưng từ khóa, vì hiện tại có thể chỉ dùng tiêu đề.
- **Lưu ý:** tập V4 chọn mẫu theo nhóm dự đoán sẵn, nên phân bố lớp không giống thực tế. Phải ghi điều này vào phần hạn chế.

### H3. Triển khai LR vào hệ thống

1. Mount thư mục mô hình vào service `api` trong `docker-compose.yml`, rồi đặt `AI_OWNER_MODEL_DIR` và `AI_OWNER_MODEL_CONFIG`. Hiện hai biến này đang để rỗng.
2. Chạy `docker compose up -d api`, rồi chạy job ETL trên website 8090 (**Vận hành → ETL**).
3. Kiểm tra `dw.dim_model` có `owner_score` và `fact_owner_score` có điểm của mô hình này.
4. Thêm test xác nhận `/score` trả về `model_name = owner_score`.

Hiện tại người đăng mà baseline chưa xếp được đang do **Gemini** (`gemini_owner`) phân loại tạm. Sau khi LR chạy, LR là mô hình chính; Gemini chỉ để so sánh trong báo cáo. Thịnh sẽ sửa thứ tự ưu tiên trong ETL khi Hiếu báo xong.

### H4. Mô hình bóc tách (đề cương mục 9.1)

| Việc | Cách làm |
|---|---|
| Tập đánh giá khoảng 100 tin gán tay | `python src\ai\evaluate_extraction.py export --output <ngoài repo> --per-source 50`. Gán giá, diện tích, loại hình, số phòng, địa chỉ bằng tay, rồi chạy `evaluate --input ...` để có **F1 từng trường**. Dùng dữ liệu RAW (đã có mô tả), không dùng tin giả lập |
| Tầng 3 Gemini thật | Thay mock bằng gọi thật. Có thể dùng lại cách gọi trong `src/backend/etl/owner_gemini.py`: key gửi qua header, `responseSchema`, model dự phòng khi gặp 503, che SĐT/tên trước khi gửi. Nếu dùng `instructor` thì thêm vào `src/ai/requirements.txt`; nếu không dùng thì ghi rõ lý do trong báo cáo |
| Tỉ lệ tin phải gọi Gemini | Đếm trên tập RAW: số tin regex + underthesea còn thiếu trường / tổng số tin |
| Kiểm tra giá trị có trong văn bản gốc | Đã có `evidence_validator.py`. Chạy trên tập 100 tin, ghi số giá trị bị loại, rồi tích mục này trong `tien-do.md` |
| 89 tin giá không khớp với kho | Phân loại nguyên nhân (giá theo ngày/năm, giá cả căn hay giá một phòng, lỗi regex…) và sửa những gì sửa được |

---

## LỘC – BI và khuyến nghị (đề cương mục 10, 11)

### L1. Viết 3–5 insight có số liệu (bắt buộc, tiêu chí e)

Dùng truy vấn có sẵn trong `src/backend/recommend/insights.sql` (I1–I6), chạy trên kho thật. Kho thật đã được Gemini phân loại người đăng: chỉ còn 1,2% tin "chưa xác định".

Mỗi insight gồm 3 phần:

1. **Phát hiện kèm số liệu.** Ví dụ: "Phường X có 120 tin chính chủ trong 4 tuần, chiếm 18% toàn thành phố."
2. **Biểu đồ minh họa:** ảnh chụp từ dashboard.
3. **Đề xuất hành động cụ thể cho môi giới.**

**Lưu ý khi viết:**

- Không dùng số từ dữ liệu giả của stack kiểm thử (lead và độ chính xác trên `htkdtm-check`).
- Insight về lead (I5, I6) chỉ viết khi đã có dữ liệu L3. Nếu chưa có thì chọn insight thị trường: phường nhiều nguồn chính chủ, chênh lệch giá theo loại hình, tỉ lệ chính chủ theo nguồn, tin giá thấp bất thường.
- Ghi chú rằng nhóm người đăng do baseline + Gemini xếp, LR chưa được train. Khi có LR thì cập nhật lại số.

Viết vào `docs/insights.md`; Thịnh sẽ đưa vào báo cáo.

### L2. KPI "Số ngày hiển thị" đang trống

KPI này cần tin **đã biến mất** khỏi nguồn. Hiện mới thu thập trong 1 ngày nên chưa có tin nào biến mất. Không cần sửa code, chỉ cần dữ liệu từ nhiều ngày:

- Thịnh sẽ hỏi giảng viên rồi bật lịch chạy, có chạy thử 24 giờ liên tục.
- Sau khoảng 3–5 ngày, Lộc mở dashboard **Giá thuê / Thị trường** kiểm tra chart "Số ngày hiển thị trung vị" đã có số chưa. Nếu sau một tuần vẫn trống thì kiểm tra view `dw.v_days_on_market`.

### L3. Độ chính xác Owner Score theo tuần trên kho thật

Chart này chỉ có số khi môi giới **xác minh** lead (`xac_minh_chinh_chu` hoặc `loai_moi_gioi`). Hiện kho thật gần như chưa có lead nào được xác minh. Đề cương cho phép "thành viên nhóm đóng vai môi giới".

1. Đăng nhập website 8090 bằng tài khoản `moigioi1`…`moigioi4` (trưởng nhóm giao lead trước).
2. Với mỗi lead, đọc tin đã gộp, rồi chuyển trạng thái **Xác minh chính chủ** hoặc **Loại (môi giới)** theo nội dung tin. Áp dụng cùng quy tắc gán nhãn ở H1: không gọi điện, không chắc thì để nguyên trạng thái.
3. Làm khoảng 40–60 lead, rải trong vài ngày để chart theo tuần có nhiều điểm.
4. Chạy job **Đồng bộ CRM** trên trang Vận hành, rồi xem chart "Độ chính xác Owner Score" trong dashboard **Lead và hiệu suất**.

Trong báo cáo phải ghi rõ: đây là xác minh **theo nội dung tin**, do nhóm đóng vai môi giới, không phải xác minh bằng cuộc gọi.

---

## Thứ tự và phụ thuộc

```
Hiếu: H1 gán nhãn ──> H2 train + đánh giá ──> H3 triển khai ──> báo Thịnh
      H4 bóc tách (làm song song với H1)
Lộc:  L1 insight thị trường (làm ngay) ──> L3 xác minh lead ──> bổ sung insight về lead
      L2 chỉ cần kiểm tra sau khi lịch chạy được bật
```

**Không đưa lên GitHub:** `tasks.json`, `manifest.json`, `annotations.json`, `owner_gold.json`, thư mục mô hình có dữ liệu thật, ảnh chụp màn hình có tên hoặc SĐT, file `.env`.
