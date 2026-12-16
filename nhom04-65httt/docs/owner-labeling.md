
# Owner Score - Quy trình chuẩn bị và gán nhãn

## 1. Mục tiêu

Chuẩn bị dữ liệu phục vụ mô hình phân loại người đăng
bất động sản thành bốn nhóm theo yêu cầu Phase 4.

- Chính chủ
- Môi giới
- Pass phòng hoặc ở ghép
- Vận hành chung cư mini

Mục tiêu lấy mẫu: tối đa 200 người đăng đại diện
cho các cụm khác nhau, tối đa 100 mẫu mỗi nguồn.

Dữ liệu hiện tại lấy từ tiêu đề DW do chưa có RAW.

## 2. Quy tắc gán nhãn

| Nhãn | Định nghĩa |
|---|---|
| chinh_chu | Chủ tài sản trực tiếp cho thuê |
| moi_gioi | Người trung gian, môi giới hoặc nhận ký gửi |
| pass_phong | Người thuê nhượng phòng hoặc tìm người ở ghép |
| van_hanh_mini | Đơn vị quản lý, vận hành nhà hoặc căn hộ cho thuê |
| khong_du_can_cu | Không đủ thông tin để xác định vai trò |

Không suy diễn vai trò chỉ dựa trên số lượng tin,
nguồn đăng hoặc một từ khóa đơn lẻ.

Không tự động coi company_ad là nhãn môi giới.

khong_du_can_cu là lựa chọn bỏ qua khi gán nhãn,
không phải lớp phân loại thứ năm.

## 3. Đặc trưng đầu vào

- n_listings
- n_locations
- n_property_types
- source_active_ads
- is_company_ad
- Tối đa 5 tiêu đề tin đăng mỗi người đăng

## 4. Quy trình chuẩn bị dữ liệu

1. Đọc dữ liệu từ DW.
2. Tổng hợp tiêu đề theo người đăng.
3. Xác định split_group.
4. Lọc chuỗi giống SĐT, email và URL.
5. Lấy mẫu theo nguồn với seed cố định.
6. Loại bỏ cụm người đăng trùng lặp.
7. Xuất dữ liệu Label Studio.
8. Gán nhãn thủ công.
9. Kiểm tra và chuẩn hóa nhãn.

## 5. Các file dữ liệu

- tasks.json
- label_config.xml
- manifest.json
- annotations.json
- owner_gold.json

Tất cả dữ liệu thực tế được lưu ngoài repository.

## 6. Hướng dẫn xuất dữ liệu

Chạy từ thư mục src/ai:

```powershell
$ownerDir = "$env:LOCALAPPDATA\htkdtm-ai\owner_score_v1"
.\venv\Scripts\python.exe owner_dataset.py export --out "$ownerDir" --per-source 100 --seed 42
```

Nhập tasks.json vào Label Studio và sử dụng
label_config.xml để cấu hình giao diện.

Sau khi gán nhãn, xuất JSON đầy đủ thành annotations.json.

## 7. Nhập dữ liệu đã gán nhãn

```powershell
.\venv\Scripts\python.exe owner_dataset.py import --manifest "$ownerDir\manifest.json" --input "$ownerDir\annotations.json" --output "$ownerDir\owner_gold.json"
```

Chỉ sử dụng các nhãn thủ công hợp lệ,
không mâu thuẫn trong tập huấn luyện.

## 8. Bảo vệ dữ liệu và hạn chế

- Không thay đổi PostgreSQL.
- Không đưa dữ liệu gán nhãn thực tế lên GitHub.
- Không xuất tên hiển thị, số điện thoại băm hoặc URL gốc.
- Bộ lọc văn bản không bảo đảm ẩn danh hoàn toàn.
- Chỉ sử dụng dữ liệu đã được phép xử lý.
- Không tìm kiếm thêm thông tin cá nhân.
- Chia train/test theo split_group.
- Không sử dụng poster_key hoặc split_group làm đặc trưng.
- Không coi nhãn hiện tại của DW là nhãn chuẩn.
- Không coi nhãn yếu company_ad là nhãn kiểm thử.
- Chưa huấn luyện mô hình trong commit 16.
- Chưa có dữ liệu gán nhãn thì chưa đánh giá F1.
- Dữ liệu tiêu đề chưa phản ánh toàn bộ nội dung RAW.
- Mã cụm chưa bảo đảm nhận diện mọi tài khoản
  thuộc cùng một người đăng.

## 9. Tài liệu tham khảo

- docs/phases/phase-4-mo-hinh-ai.md
- docs/api-ai.md
- https://labelstud.io/guide/install
- https://labelstud.io/guide/export

## Kết quả gán nhãn thực tế – Commit 26

Ngày thực hiện: 15/12/2026.

### Phương pháp thực hiện

- Triển khai Label Studio bằng Docker trên môi trường local.
- Import 200 mẫu người đăng, gồm 100 mẫu từ Chợ Tốt và 100 mẫu từ Phongtro123.
- Áp dụng phương pháp AI-assisted annotation: AI đề xuất nhãn, người dùng thực hiện xác nhận trên Label Studio.
- Export dữ liệu JSON và đối chiếu với manifest thông qua owner_dataset.py.
- Kiểm tra điều kiện huấn luyện bằng train_owner_model.py check trong Docker.

### Kết quả

| Chỉ tiêu | Số lượng |
|---|---:|
| Tổng số mẫu | 200 |
| Mẫu đã Submit | 200 |
| Nhãn hợp lệ | 34 |
| Chính chủ | 25 |
| Môi giới | 0 |
| Pass phòng | 9 |
| Vận hành mini | 0 |
| Không đủ căn cứ | 166 |
| Chưa gán nhãn | 0 |
| Nhãn mâu thuẫn | 0 |
| Nhãn không hợp lệ | 0 |
| Ứng viên Weak Label | 277 |

### Đánh giá

Tỷ lệ nhãn hợp lệ đạt 17%. Tỷ lệ không đủ căn cứ chiếm 83%, phản ánh hạn chế của dữ liệu đầu vào chủ yếu là tiêu đề tin đăng.

Quy trình nhập nhãn và kiểm tra dữ liệu hoạt động thành công. Tuy nhiên, tập Gold chưa đáp ứng điều kiện huấn luyện Logistic Regression 4 lớp do thiếu nhãn môi giới và vận hành mini.

Các nhãn được tạo với sự hỗ trợ của AI, chưa được xác nhận bởi người đánh giá độc lập. Cần bổ sung bước kiểm chứng độc lập cho tập kiểm thử.

### Hướng phát triển

- Bổ sung mẫu có mục tiêu cho hai lớp còn thiếu.
- Kiểm tra trùng lặp giữa Gold và Weak Label.
- Huấn luyện LR1, LR1B và LR2 sau khi đáp ứng điều kiện dữ liệu.
- Không sử dụng nhãn suy đoán để cân bằng lớp.
- Không đưa dữ liệu gán nhãn thực tế lên GitHub.

## Commit 27 – Targeted Sampling

### Mục tiêu

Bổ sung dữ liệu gán nhãn cho hai lớp còn thiếu là moi_gioi và van_hanh_mini, đồng thời bảo toàn dữ liệu Gold đã xây dựng tại Commit 26.

### Phương pháp

- Xây dựng supplement_owner_dataset.py.
- Lấy mẫu có mục tiêu dựa trên tín hiệu nội dung và ứng viên Weak Label.
- Loại trừ toàn bộ nhóm người đăng đã xuất hiện trong manifest cũ.
- Sử dụng seed 42 để bảo đảm khả năng tái lập quá trình lấy mẫu trên cùng dữ liệu đầu vào.
- Không tự động chuyển ứng viên thành Gold Label.
- Gán nhãn có AI hỗ trợ và người dùng xác nhận trên Label Studio.
- Hợp nhất annotation cũ và mới.
- Tạo lại Weak Label để loại bỏ nguy cơ trùng lặp.

### Kết quả thực nghiệm

| Chỉ tiêu | V2 | V3 |
|---|---:|---:|
| Tổng số mẫu gán nhãn | 200 | 274 |
| Gold Label hợp lệ | 34 | 40 |
| Chính chủ | 25 | 25 |
| Môi giới | 0 | 0 |
| Pass phòng | 9 | 9 |
| Vận hành mini | 0 | 6 |
| Không đủ căn cứ | 166 | 234 |
| Weak Label | 277 | 240 |
| Nhãn không hợp lệ | 0 | 0 |
| Nhãn mâu thuẫn | 0 | 0 |

### Kiểm thử

- 10/10 unit test PASS trong 0,06 giây.
- 4.650/4.650 vector đặc trưng hợp lệ.
- Manual group overlap: 0.
- Manual poster overlap: 0.
- Database writes: 0.
- External requests: 0.

### Hạn chế

Tập Gold còn thiếu nhãn lớp môi giới. Chưa đủ điều kiện huấn luyện Logistic Regression bốn lớp.

Các nhãn hiện tại được xây dựng theo phương pháp AI-assisted annotation. Chưa có tập kiểm thử được xác nhận độc lập.

Dữ liệu DW chỉ lưu tiêu đề tin đăng, làm hạn chế khả năng xác định chính xác vai trò người đăng. Cần kiểm tra khả năng khai thác nội dung payload tại RAW.

Hệ thống tiếp tục sử dụng Keyword Baseline cho đến khi dữ liệu đáp ứng điều kiện huấn luyện và đánh giá.

## Commit 28 – Owner Evidence Audit

### Mục tiêu

Kiểm tra khả năng khai thác nội dung mô tả tin đăng từ RAW nhằm bổ sung bằng chứng phân loại người đăng, đặc biệt đối với lớp môi giới đang thiếu Gold Label.

### Kết quả thực nghiệm

| Chỉ tiêu | Kết quả |
|---|---:|
| DW listing | 9.630 |
| DW poster | 4.675 |
| RAW listing | 0 |
| RAW poster | 0 |
| Reserved manual groups | 274 |
| Accepted Gold Label | 40 |
| Weak candidates | 240 |
| Matched posters with description | 0 |
| Automatic labels created | 0 |
| Database writes | 0 |
| External requests | 0 |
| Models trained | 0 |

### Kết luận

Công cụ audit_owner_evidence.py hoạt động thành công và trả về trạng thái raw_empty.

Cấu trúc hệ thống hiện có hỗ trợ lưu mô tả tin đăng tại payload.body của Chợ Tốt và payload.detail.description của Phongtro123. Tuy nhiên, hai bảng RAW hiện không có bản ghi nên chưa thể khai thác thêm bằng chứng.

Tập Gold Dataset V3 vẫn thiếu lớp môi giới. Không chuyển đổi Weak Label thành Gold Label khi chưa có xác minh.

Cần phối hợp với thành viên phụ trách Data Engineering để bổ sung dữ liệu RAW và tiếp tục kiểm chứng nhãn. Tập kiểm thử cần được đánh giá độc lập với quá trình gán nhãn có AI hỗ trợ.

## Commit 29 – Baseline Reference Audit

### Mục tiêu

Đánh giá mức độ đồng thuận của Keyword Baseline phiên bản 0.1 trên toàn bộ 274 mẫu đã được gán nhãn có AI hỗ trợ, bao gồm 40 nhãn hợp lệ và 234 mẫu không đủ căn cứ.

### Kết quả thực nghiệm

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng số mẫu tham chiếu | 274 |
| Nhãn hợp lệ | 40 |
| Mẫu không đủ căn cứ | 234 |
| Mẫu được Baseline phân loại | 30 |
| Mẫu Baseline từ chối phân loại | 244 |
| Mẫu đồng thuận với nhãn tham chiếu | 264 |
| Mức độ đồng thuận toàn tập | 96,35% |
| Độ phủ phân loại toàn tập | 10,95% |
| Mức độ đồng thuận trên Gold | 75% |
| Mức độ đồng thuận trong các mẫu Gold được phân loại | 100% |
| Macro F1-score | N/A |

### Kết quả theo từng lớp

| Nhóm | Support | Precision | Recall | F1-score |
|---|---:|---:|---:|---:|
| Chính chủ | 25 | 100% | 96% | 97,96% |
| Môi giới | 0 | N/A | N/A | N/A |
| Pass phòng | 9 | 100% | 66,67% | 80% |
| Vận hành mini | 6 | N/A | 0% | 0% |

### Phân tích

Keyword Baseline có khả năng từ chối phân loại khi thiếu bằng chứng. Tuy nhiên, độ phủ phân loại còn thấp và chưa nhận diện được sáu mẫu vận hành mini trong tập tham chiếu.

Mức độ đồng thuận 96,35% không được diễn giải thành độ chính xác tổng quát của hệ thống, do tập dữ liệu chứa tỷ lệ lớn mẫu không đủ căn cứ và được xây dựng bằng phương pháp AI-assisted annotation.

Tập dữ liệu chưa được đánh giá độc lập và có thiên lệch do targeted sampling.

Chưa tính Macro F1-score đầy đủ do thiếu lớp môi giới.

### Kiểm thử

- Unit test Commit 29: 8/8 PASS trong 0,05 giây.
- Regression test Commit 27–29: 27/27 PASS trong 0,06 giây.
- Database writes: 0.
- External requests: 0.
- Models trained: 0.
## V4 – Gán nhãn độc lập từ nội dung tin công khai (Thịnh, 16/12/2026)

### Vì sao làm lại

- V1–V3 chỉ có tiêu đề DW (RAW rỗng trên máy Hiếu), nên 83–85% mẫu bị gán `khong_du_can_cu`, và tập vẫn **0 mẫu môi giới**.
- Nhãn V1–V3 do AI đề xuất rồi người xác nhận, nên không dùng được làm tập kiểm thử độc lập.
- Hiện RAW đã có mô tả tin: Phongtro123 trong `payload.detail.description`, Chợ Tốt trong `payload.body`.
- Mỗi người đăng đã có nhóm dự đoán (Gemini hoặc baseline). Nhóm này chỉ dùng để **chọn mẫu** cho đủ lớp hiếm; người gán nhãn **không thấy** nó.

### Nguyên tắc: không gọi điện, không tra cứu

Nhóm không thể (và không được) gọi cho người đăng để hỏi họ là ai. Vì vậy nhãn là **vai trò thể hiện trong nội dung tin công khai**, không phải "sự thật đã xác minh". Báo cáo phải ghi rõ điều này.

- Chỉ đọc những gì hiện trên Label Studio. Không tìm tên hay số điện thoại trên Google/Zalo/Facebook, không mở tin gốc.
- Không chắc thì chọn `khong_du_can_cu`. Đừng đoán: một nhãn sai làm hại mô hình hơn một mẫu bị bỏ.
- Không nhìn số tin để kết luận ngay. Đăng nhiều tin chỉ là gợi ý, không phải bằng chứng; cần thêm dấu hiệu trong lời văn.
- Gán độc lập, không bàn với người cùng phần trước khi Submit. Hai người khác nhãn thì họp gỡ sau.

### Dấu hiệu theo nhóm

| Nhãn | Dấu hiệu mạnh trong tiêu đề / mô tả | Dễ nhầm |
|---|---|---|
| `chinh_chu` | "chính chủ", "nhà tôi/nhà mình cho thuê", "không qua môi giới / miễn trung gian", "chủ nhà ở tầng 1", nói về một căn/một nhà cụ thể, giá điện nước "theo giá dân" | Môi giới cũng hay ghi "chính chủ": nếu cùng lúc có nhiều nhà ở nhiều quận hoặc "phí môi giới" thì không chọn nhãn này |
| `moi_gioi` | "nhận ký gửi", "phí dịch vụ / hoa hồng / phí môi giới", "em có nhiều phòng các quận", "liên hệ xem thêm căn khác", "hỗ trợ tìm phòng miễn phí", giới thiệu danh sách nhiều địa chỉ, văn phong rao hàng, xưng "em/bên em" chung chung | Vận hành mini cũng có nhiều phòng, nhưng thường là **cùng một tòa / chuỗi tòa của họ** |
| `van_hanh_mini` | "CCMN / chung cư mini / căn hộ dịch vụ", tên hệ thống hay thương hiệu tòa nhà, "quản lý 24/7, bảo vệ, thang máy, dọn vệ sinh", nhiều loại phòng giá khác nhau trong cùng một tòa, "phòng mới xây toà X" | Chủ nhà tự có một tòa mini và tự đăng: nếu ghi rõ "nhà tôi" và chỉ một tòa thì vẫn tính `van_hanh_mini` khi văn phong là cho thuê kinh doanh nhiều phòng |
| `pass_phong` | "pass phòng", "nhượng lại phòng", "mình chuyển đi nên để lại", "tìm người ở ghép / tìm bạn ở cùng", "còn hợp đồng đến tháng…", "để lại đồ" | Không nhầm với chủ nhà tìm khách thuê bình thường |
| `khong_du_can_cu` | Chỉ có mô tả phòng (diện tích, nội thất, giá) mà không có lời nào cho biết vai trò, hoặc các dấu hiệu mâu thuẫn nhau | Đây không phải lớp thứ 5; mẫu này bị loại khỏi tập huấn luyện |

Ví dụ: "Phòng trọ mới, sạch sẽ, gần chợ…, phòng tầng 3 30m2 có nhà vệ sinh riêng" là `khong_du_can_cu`, vì không có lời nào nói ai đang cho thuê.

### Chia việc: mỗi mẫu 2 người gán

> **Cập nhật 16/12/2026:** nhóm trưởng chốt để **Hiếu gán toàn bộ 200 mẫu** (`setup` không dùng `--member`).
> Phương án chia 3 phần dưới đây giữ lại làm tùy chọn, nếu cần tính độ đồng thuận (kappa) trên một phần mẫu.
> Xem [viec-con-lai-hieu-loc.md](viec-con-lai-hieu-loc.md).

200 mẫu được chia đều thành 3 phần (cột `phan` trong Label Studio, mỗi phần khoảng 67 mẫu):

| Người | Phần | Số mẫu |
|---|---|---:|
| 1 – Thịnh | 1, 2 | ~133 |
| 2 – Hiếu | 2, 3 | ~133 |
| 3 – Lộc | 3, 1 | ~134 |

Mỗi người mất khoảng 1–1,5 giờ (20–40 giây/mẫu). Chỉ những mẫu mà **2 người chọn cùng một nhóm** mới thành Gold. Mẫu hai người chọn khác nhau sẽ nằm trong `review_queue`; cả nhóm họp gỡ, xóa annotation sai trên Label Studio rồi xuất lại.

### Các bước

Dữ liệu (`tasks.json`, `manifest.json`, `label_config.xml`) **không nằm trong repo**. Nhóm trưởng gửi riêng cả thư mục `owner_score_v4`, mỗi người đặt vào `%LOCALAPPDATA%\htkdtm-ai\owner_score_v4`.

```powershell
# 1. Thêm vào .env (tự đặt, không đưa lên GitHub):
#    LABEL_STUDIO_PASSWORD=...  LABEL_STUDIO_TOKEN=<chuỗi hex 40 ký tự>
docker compose --profile labeling up -d label-studio      # http://localhost:8091

# 2. Tạo project, chỉ nạp 2 phần của mình (người 1/2/3)
$dir = "$env:LOCALAPPDATA\htkdtm-ai\owner_score_v4"
python src\ai\label_studio_setup.py setup --dir $dir --member 2

# 3. Gán nhãn trên http://localhost:8091 (phím 1-5 chọn nhãn, Ctrl+Enter để Submit)

# 4. Xuất và gửi riêng cho nhóm trưởng (không commit)
python src\ai\label_studio_setup.py export --dir $dir --out "$dir\annotations_nguoi2.json"
```

Nhóm trưởng gộp, kiểm tra độ đồng thuận rồi nhập Gold:

```powershell
python src\ai\label_studio_setup.py merge --dir $dir --inputs "$dir\annotations_nguoi1.json" "$dir\annotations_nguoi2.json" "$dir\annotations_nguoi3.json"
python src\ai\owner_dataset.py import --manifest "$dir\manifest.json" --input "$dir\annotations.json" --output "$dir\owner_gold.json"
```

`merge` in ra tỷ lệ đồng thuận và **Cohen's kappa** giữa các cặp người gán. Kappa ≥ 0,6 là chấp nhận được. Nếu thấp hơn, cần họp thống nhất lại quy tắc trước khi train.

### Xuất lại tập V4 (nếu cần)

```powershell
cd src\backend
.\.venv\Scripts\python.exe ..\ai\owner_dataset.py export --out "$env:LOCALAPPDATA\htkdtm-ai\owner_score_v4" --by-group "moi_gioi=60,chinh_chu=60,van_hanh_mini=40,pass_phong=40" --seed 42
```

Kết quả lần xuất 16/12/2026:
- 4.349 người đăng đủ điều kiện, 200 mẫu (100 Chợ Tốt, 100 Phongtro123).
- 200/200 mẫu có đoạn mô tả, 0 chuỗi giống số điện thoại còn sót, không lộ nhóm dự đoán hay `company_ad`.

### Hạn chế cần ghi trong báo cáo

- Nhãn là vai trò **thể hiện trong tin**, không xác minh bằng cuộc gọi. Một số môi giới tự xưng chính chủ mà lời văn không để lộ thì nhãn vẫn sai.
- Lấy mẫu theo nhóm dự đoán làm lệch phân bố lớp so với thực tế, và có thể ưu tiên những mẫu "dễ" mà Gemini đã nhận ra. Vì vậy chỉ số trên tập này **không phải** độ chính xác toàn hệ thống. Khi báo cáo nên kèm phân bố thật (chính chủ ~43%, môi giới ~38% theo số tin).
