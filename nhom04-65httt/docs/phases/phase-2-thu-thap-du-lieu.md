# Phase 2 – Thu thập dữ liệu

| | |
|---|---|
| **Phụ trách** | Ngô Hải Thịnh (cả nhóm cùng gán nhãn) |
| **Thời gian** | Tuần 1 |
| **Phụ thuộc** | Phase 1 (bảng `raw.*`, `ops.crawl_run`) |
| **Mục trong đề cương** | 5 (nguồn dữ liệu và phương pháp thu thập) |

## Mục tiêu
Lấy tin cho thuê Hà Nội từ hai nguồn chính, lưu nguyên trạng vào schema `raw`, và có tập khoảng 200 tin đã gán nhãn cho phase AI.

## Nguồn

| Nguồn | Cách lấy | Dữ liệu đáng chú ý | Vai trò |
|---|---|---|---|
| Phongtro123 | Scrapy đọc JSON-LD trang danh mục (20 tin/trang), mở trang chi tiết cho một phần tin | SĐT đầy đủ; tên, ID, số tin của người đăng | Nguồn tạo lead |
| Chợ Tốt | httpx gọi API JSON công khai `gateway.chotot.com`, khoảng 1 request/giây | ID người đăng, số tin đang đăng, cờ `company_ad`, tọa độ; SĐT bị che | Tín hiệu Owner Score, dữ liệu giá |

## Công việc
- Crawler Phongtro123: trang danh mục Hà Nội sắp theo mới nhất, dừng khi gặp mã tin đã có (nạp tăng dần).
- Crawler Chợ Tốt: API danh sách tin cho thuê Hà Nội theo trang, lấy thêm thông tin người đăng.
- Ghi vào `raw.listing_raw`, `raw.poster_raw`. Chỉ lưu phiên bản mới khi nội dung đổi (`payload_hash`).
- Cập nhật `raw.listing_seen` (lần đầu/lần cuối thấy tin).
- Mỗi lượt chạy ghi một dòng `ops.crawl_run`: số tin, số tin mới, lỗi HTTP, trạng thái.
- Chạy đợt thu thập đầu tiên, xuất mẫu khoảng 200 tin sang Label Studio.

## Nguyên tắc bắt buộc
- Tôn trọng robots.txt; User-Agent ghi rõ bot học thuật; giãn 3–5 giây với trang HTML.
- Gặp 403, 429, captcha hoặc Cloudflare: **dừng nguồn đó**, ghi `status = 'blocked'`. Không vượt chặn, không đăng nhập, không giải mã số bị che (Nghị định 363/2026/NĐ-CP).
- Chỉ lưu trường cần cho phân tích và liên hệ.
- API Chợ Tốt là API không chính thức, có thể đổi bất kỳ lúc nào, nên luôn lưu bản thô trước khi xử lý.

## Sản phẩm bàn giao
- `src/backend/crawler/phongtro123.py` (Scrapy), `src/backend/crawler/chotot.py` (httpx)
- `src/backend/crawler/storage.py`: ghi `raw.*`, `ops.crawl_run`, phát hiện bị chặn
- `src/backend/crawler/export_label_studio.py`: xuất mẫu gán nhãn (đã che SĐT) ra `data/label_studio/`
- Dữ liệu thô trong `raw.listing_raw`
- Tập ~200 tin đã gán nhãn (chính chủ, môi giới, pass phòng/ở ghép, vận hành chung cư mini)

## Tiêu chí hoàn thành
- Mỗi crawler chạy 1–2 trang không lỗi, có bản ghi trong `raw.listing_raw`.
- Chạy lại lần hai không sinh bản ghi trùng.
- Có dòng tương ứng trong `ops.crawl_run` cho mỗi lượt.

## Cách chạy
```powershell
cd src/backend
python -m venv .venv; .venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m crawler.phongtro123 --max-pages 2 --detail-limit 40
.venv\Scripts\python -m crawler.chotot --max-pages 2
.venv\Scripts\python -m crawler.export_label_studio --n 200
.venv\Scripts\python -m pytest
```
Label Studio: tạo project → Settings → Labeling Interface → dán `label_config.xml`; Import → `tasks.json`.

### Quét toàn bộ và bổ sung trang chi tiết
```powershell
.venv\Scripts\python -m crawler.chotot --all                                 # ~5.000 tin, ~5 phút
.venv\Scripts\python -m crawler.phongtro123 --all --detail-limit 0           # mọi trang danh mục, ~25 phút
.venv\Scripts\python -m crawler.phongtro123 --details-only --detail-limit 500 # chạy nhiều lần đến khi đủ
```
Trang chi tiết Phongtro123 phải giãn 3–5 giây/lần, nên lấy hết vài nghìn tin mất nhiều giờ:
chạy `--details-only` theo đợt, mỗi đợt tiếp tục từ tin còn thiếu.

### Bản lưu dự phòng (khi mất mạng hoặc nguồn chặn)
```powershell
.venv\Scripts\python -m crawler.snapshot export      # raw.* -> src/database/data/ (sau mỗi đợt thu thập)
.venv\Scripts\python -m crawler.snapshot import      # nạp lại vào CSDL (máy mới, sau `docker compose down -v`)
.venv\Scripts\python -m crawler.run_all --etl        # crawl; nguồn nào lỗi/0 tin thì tự nạp bản lưu, rồi chạy ETL
.venv\Scripts\python -m crawler.run_all --offline --etl   # không crawl, chỉ dùng bản lưu
```
Bản lưu là dữ liệu **thật**, có SĐT và tên người đăng: `.gitignore` đã chặn thư mục
`src/database/data/`; chia sẻ trong nhóm qua kênh riêng (không đưa lên GitHub) và xóa khi kết thúc đồ án.

## Rủi ro (mục 17 đề cương)
| Rủi ro | Mức | Phương án dự phòng |
|---|---|---|
| Nguồn chặn truy cập hoặc đổi giao diện | Trung bình | Dừng nguồn khi gặp 403/429; dữ liệu `raw` đã lưu vẫn dùng được; thêm Phongtro.vn nếu cần |
