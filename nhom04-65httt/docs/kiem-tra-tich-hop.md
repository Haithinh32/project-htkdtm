# Kiểm tra tích hợp các phase – lỗi và thiếu sót

- **Đợt 2 (15/12/2026):** kiểm thử như người dùng thật bằng Playwright trên máy sạch, kết quả ở ngay dưới.
- **Đợt 1 (14/12/2026):** kiểm tra nối các phase. Mọi lỗi đợt 1 đã được sửa (Hiếu, Lộc, Thịnh), xem phần cuối.

## Đợt 2 – kiểm thử như người dùng (Playwright, 15/12/2026)

Cách làm: dựng lại toàn bộ hệ thống trên volume mới từ code mới nhất (đã gồm bản sửa của Hiếu và Lộc), làm đúng
các bước trong README như người mới cài, rồi dùng trình duyệt tự động (Playwright) đăng nhập và thao tác như từng vai trò.

### Kết quả: 35/40 bước đạt; 5 bước chưa đạt là lỗi thật, đều thuộc phần CRM/BI

| Luồng | Kết quả |
|---|---|
| Cài máy sạch theo README (rebuild EspoCRM, ETL + AI, `crm setup`, `push-leads`, `bootstrap`) | Đạt: 425 lead, 0 lỗi, tự tạo role Superset |
| Trưởng nhóm xem lead, số điện thoại bị ẩn, giao lead cho môi giới qua giao diện | Đạt |
| Môi giới chỉ thấy lead được giao; số điện thoại ẩn cả trên giao diện lẫn API | Đạt |
| Bấm "Liên hệ" → hiện số, ghi nhật ký, trạng thái tự sang "Đang liên hệ" | Đạt |
| Môi giới đổi trạng thái "Xác minh chính chủ", ghi nhóm thật | Đạt |
| Môi giới mở lead / lấy số / xem nhật ký của lead không được giao → bị chặn 403 | Đạt |
| Môi giới khác không thấy lead của người khác; Quản trị xem được nhật ký xem SĐT | Đạt |
| `crm sync` về kho: 429 lần đổi trạng thái, 3 lần xem SĐT, 1 nhóm thật; phễu và độ chính xác baseline có số | Đạt |
| `recommend`: khuyến nghị + email xem trước | Đạt |
| 4 dashboard Superset (54 chart): mở được, 0 chart lỗi, có bộ lọc dùng chung | Đạt |
| Phân quyền dashboard: user role MoiGioi thấy 3 dashboard, bị chặn `lead-hieu-suat`; TruongNhom thấy đủ 4 | Đạt |
| Iframe Superset trong EspoCRM khi đã đăng nhập Superset | Đạt (không bị chặn khung, cookie hoạt động) |
| AI: `/docs` mở được; `/extract` bóc đúng giá, diện tích, loại hình, số phòng ngủ | Đạt |
| Chủ nhà yêu cầu xóa (`jobs.retention request-delete`) → lead biến mất khỏi màn hình môi giới, không tạo lại | Đạt |

Ảnh chụp màn hình các bước nằm trên máy của Thịnh (không đưa lên git vì có tên/địa chỉ chủ nhà).

### Lỗi tìm được ở đợt 2

| # | Lỗi | Người | Cách sửa |
|---|---|---|---|
| A | Menu và tiêu đề trang lead hiện **"Trưởng nhóm"**, nút "Tạo chỉ dẫn", luồng hoạt động ghi "tạo chỉ dẫn". Bản dịch vi_VN của EspoCRM dịch "Lead" thành "Trưởng nhóm"/"chỉ dẫn", trùng tên vai trò nên rất dễ nhầm | Lộc | Trong `crm/espocrm/custom/Espo/Custom/Resources/i18n/vi_VN/Global.json` thêm `"Lead": "Lead chủ nhà"` vào `scopeNames` và `scopeNamesPlural`; trong `i18n/vi_VN/Lead.json` thêm `"labels": {"Create Lead": "Tạo lead"}`. Chạy `rebuild` rồi xóa cache trình duyệt |
| B | **Môi giới và trưởng nhóm không có tài khoản Superset**, nên dashlet nhúng hiện trang đăng nhập Superset thay vì dashboard | Lộc | Cách đơn giản cho demo: `crm setup --demo-users` (hoặc `superset/bootstrap.py`) tạo luôn user Superset cùng tên cho `moigioi1..4` (role `MoiGioi`) và `truongnhom1` (role `TruongNhom`), in mật khẩu như EspoCRM. Cách đầy đủ hơn: dùng guest token của Superset (đã bật `EMBEDDED_SUPERSET`) |
| C | Trang chủ của môi giới/trưởng nhóm **chưa có dashlet Superset**; phải chờ quản trị thêm tay | Lộc | `crm setup` tạo Dashboard Template cho role Môi giới (3 dashboard) và Trưởng nhóm (4 dashboard) rồi gán cho user, URL lấy từ `SUPERSET_URL` |
| D | Trang lead hiện **"Người phụ trách" và "Nhóm" hai lần** (khung giữa và khung phải). Ô ở khung giữa chỉ đọc và không cập nhật khi sửa: vừa giao lead xong vẫn ghi "Trống" | Lộc | Bỏ `assignedUser` và `teams` khỏi `layouts/Lead/detail.json` (khung phải đã có sẵn) |
| E | Panel **"Lịch sử trạng thái"** hiện mã thô (`moi`, `dang_lien_he`), không hiện "Mới", "Đang liên hệ"; panel không tự làm mới sau khi đổi trạng thái (phải tải lại trang) | Lộc | Đổi `fromStatus`, `toStatus` trong `entityDefs/LeadStatusLog.json` sang `enum` cùng `options` với `Lead.status` (dùng chung bản dịch); làm mới panel sau khi lưu lead |
| F | Khuyến nghị "khu vực nóng" có dòng **"(không rõ)"** (lead chưa xác định được phường) | Lộc | Lọc phường không xác định trong `recommend/weekly.py` (phần hot wards) |
| G | Giao diện Superset vẫn tiếng Anh ("Filters", "EDIT DASHBOARD") dù `BABEL_DEFAULT_LOCALE = "vi"`; bản đồ nhiệt không có nền vì chưa có `MAPBOX_API_KEY` | Lộc | Không bắt buộc. Thêm `LANGUAGES` cho tiếng Việt trong `superset_config.py` nếu Superset 4.1 có bản dịch; hướng dẫn lấy key Mapbox miễn phí trong README |
| H | Một lượt crawl bị ngắt (tắt máy, tắt tiến trình) **kẹt trạng thái `running` mãi**, làm `jobs.alert` dừng mốc và **không bao giờ gửi cảnh báo nữa** | Thịnh | ĐÃ SỬA: `crawler/storage.py` đóng các lượt kẹt của cùng nguồn thành `failed` khi bắt đầu lượt mới (lượt kẹt cũng sinh email cảnh báo). Đã thử: cảnh báo chạy lại bình thường |
| I | `src/frontend/` trống, dễ bị hiểu là thiếu giao diện | Thịnh | ĐÃ SỬA: thêm `src/frontend/README.md` giải thích dùng EspoCRM làm website (đề cương 12.1) và trỏ tới phần giao diện tự làm |

### Việc còn lại để hoàn thành đồ án

| Người | Việc |
|---|---|
| Hiếu | **Huấn luyện Logistic Regression trên nhãn thật** và đưa vào API: đây là mô hình chính trong đề cương; hiện API vẫn chạy baseline từ khóa. Cần thêm gold label lớp môi giới và vận hành mini |
| Hiếu | Gộp các dòng trùng ở Phase 4 trong `tien-do.md` (vd "Huấn luyện Logistic Regression thực tế" lặp khoảng 8 lần) cho gọn trước khi nộp |
| Lộc | Sửa A–F ở trên; viết 3–5 insight có số liệu (Phase 6) |
| Thịnh | Bổ sung trang chi tiết Phongtro123 (đang chạy, 2.161/5.013) → chạy lại ETL → xuất lại snapshot `dw` |
| Thịnh | Hỏi giảng viên trước khi bật scheduler, rồi chạy thử 24 giờ |
| Cả nhóm | Mỗi người chạy được Docker Compose trên máy mình (Phase 1); `danhsachnhom.md`; báo cáo; slide; video demo; PR nộp bài; xóa dữ liệu thật sau khi kết thúc (`jobs.retention purge-all`) |

---

# Đợt 1 (14/12/2026)

Ngày kiểm tra: 14/12/2026. Người kiểm tra: Thịnh (nhóm trưởng).

Cách kiểm tra: dựng toàn bộ hệ thống bằng Docker Compose trên **volume mới** (như máy vừa clone repo),
rồi chạy lần lượt: nạp kho `dw` ẩn danh → nhập dữ liệu thô → ETL gọi AI service thật → test backend →
cấu hình EspoCRM → đẩy lead → đồng bộ trạng thái → dựng dashboard Superset → khuyến nghị → cảnh báo.

## Tóm tắt đợt 1: ai cần làm gì (tất cả đã xong)

| Người | Việc cần làm | Mục |
|---|---|---|
| **Hiếu** | Sửa 2 chỗ kiểm tra tên mô hình trong `etl/ai_smoke.py` và `etl/ai_e2e.py` | 1 |
| **Lộc** | Mount code custom EspoCRM trong `docker-compose.yml` | 4 |
| **Lộc** | `superset/bootstrap.py` tự tạo role `MoiGioi`, `TruongNhom` | 5 |
| **Lộc** | Thêm `MAPBOX_API_KEY` vào `.env.example` | 8 |
| **Lộc** | Xem lại chỉ số "Độ chính xác Owner Score" khi chưa có mô hình Logistic | 1 |
| **Cả nhóm** | Pull code mới → áp file SQL → chạy lại ETL `--full` | 9 |
| **Hiếu, Lộc** | Tự tick các mục đã làm trong `tien-do.md` | cuối file |
| Thịnh | Đã sửa mục 1 (phía ETL/SQL), 2, 3, 6, 7; mục 10 đang chạy | |

## Phần đã chạy tốt

| Phần | Kết quả |
|---|---|
| Postgres khởi tạo trên volume mới | Tự nạp `dw` ẩn danh: 9.630 tin, đủ 11 bảng; `06_crm.sql`, `07_bi_views.sql` chạy đúng |
| AI service | `/health` trả `ok`; 362 test của module AI pass trong container |
| ETL gọi AI thật | 5.011 tin được bóc tách, 755 người đăng được chấm điểm, 0 lỗi gọi API |
| Test backend | 81 test pass; 7 test CRM/BI pass khi chạy trên CSDL thử |
| EspoCRM `setup --demo-users` | Tạo được team, 3 role, user mẫu, API key (sau bước thủ công ở mục 4) |
| Đẩy lead | Tạo 423 lead; chạy lại không tạo trùng |
| Superset bootstrap | Dựng đủ 4 dashboard |
| `recommend`, `jobs.alert` | Chạy được |
| Scheduler + retention (mới) | Chạy được cả trên máy và trong container Docker |

## Danh sách lỗi và thiếu sót

### 1. Lệch tên mô hình Owner Score – không có lead nào sang CRM – ĐÃ SỬA (Thịnh, Hiếu, Lộc)

**Trạng thái: Thịnh đã sửa phía ETL/SQL. Hiếu cần sửa test; Lộc xem lại một chỉ số.**

**Hiện tượng:** AI service trả `model_name = "owner_score_baseline"` (chưa có mô hình huấn luyện) hoặc
`"owner_score_logistic"`. ETL ghi nguyên tên này vào `dw.dim_model`, nhưng view lead, OLAP, KPI và Superset
chỉ lọc `owner_score`. Kết quả: 0 lead sang CRM.

**Quyết định (theo đề cương mục 8.2 và 9.2):** Owner Score là Logistic Regression, so sánh với
"baseline chỉ dùng từ khóa"; `Dim_Model` lưu tên mô hình và phiên bản. Tên trong kho:

| API trả về (`model_name`) | `dw.dim_model.name` | `dw.dim_model.version` |
|---|---|---|
| `owner_score_logistic` | `owner_score` (mô hình chính) | `owner_score_logistic@<version>` |
| `owner_score_baseline` | `keyword_baseline` (baseline) | `owner_score_baseline@<version>` |

Tên này khớp với comment trong `03_dw_dims.sql` và `src/backend/crm/README.md:189` của Lộc.
API của Hiếu **không phải đổi**: ETL tự chuyển tên.

**Thịnh đã sửa:**

- `src/backend/etl/ai_client.py`: thêm hàm `dw_model()` để chuyển tên như bảng trên, kèm test trong `tests/test_ai_client.py`.
- `src/database/05_ops.sql` (`ops.v_lead_candidates`) và `src/database/queries/olap_mau.sql`: ưu tiên `owner_score`.
  Người đăng chưa được mô hình chính chấm thì tạm dùng `keyword_baseline`. Nhờ vậy, khi Hiếu chưa huấn luyện xong
  Logistic thì vẫn có lead (đã kiểm: 433 ứng viên). Khi có Logistic thì mô hình chính tự được ưu tiên.

**Hiếu cần sửa** (đang chạy `python -m etl.ai_smoke` bị FAIL `score_posters: Incorrect model metadata`):

- `src/backend/etl/ai_smoke.py` khoảng dòng 321–326, đổi giá trị mong đợi:
  ```python
  model_params == ("keyword_baseline", "owner_score_baseline@0.1")
  ```
- `src/backend/etl/ai_e2e.py` khoảng dòng 459–462, đổi điều kiện:
  ```python
  row["model_name"] == "keyword_baseline"
  and row["model_version"] == "owner_score_baseline@0.1"
  ```
- Khi có mô hình Logistic thật, dòng trong kho sẽ là `owner_score` / `owner_score_logistic@<version>`.

**Lộc cần xem lại:** chỉ số "Độ chính xác Owner Score" (`superset/bootstrap.py:62`, `dw.v_kpi_config`) lọc
`owner_score`, nên sẽ trống cho tới khi có mô hình Logistic. Đúng theo đề cương (chỉ số này đo mô hình chính),
nhưng nên thêm một chỉ số "Độ chính xác baseline từ khóa" (`model_name = 'keyword_baseline'`) để dashboard 4
có số liệu, và để so sánh 2 mô hình như đề cương yêu cầu. Không cần sửa `v_lead_candidates`, Thịnh đã sửa.

### 2. Số điện thoại rõ trong tiêu đề tin ở `dw` – ĐÃ SỬA (Thịnh)

ETL ghi tiêu đề nguyên văn, khiến 148 tiêu đề lộ số. Đã sửa: `etl/load.py` che số bằng `mask_phone()`
trước khi ghi; bản gốc vẫn ở `raw`. Kiểm lại: 0 tiêu đề lộ số.

### 3. Số điện thoại trong URL Phongtro123 ở `dw` – ĐÃ SỬA (Thịnh)

91 URL Phongtro123 có số trong đường dẫn (`...-lh-09xxxxxxxx-pr123456.html`). Đã thử: URL thay số bằng `sdt`
vẫn mở đúng tin, vì Phongtro123 nhận diện tin theo mã `pr...`. Vì vậy chọn che số trong URL:
hàm `mask_phone_url()` trong `etl/phone.py`, dùng ở `etl/load.py` và `etl/dw_snapshot.py`.
Kiểm lại: 0 URL lộ số, URL Chợ Tốt giữ nguyên.

### 4. EspoCRM chưa tự nạp code custom – máy mới chạy `setup` bị lỗi – ĐÃ SỬA (Lộc)

**Hiện tượng:** trên máy mới, `python -m crm setup` báo lỗi
`EspoCRM POST Role -> HTTP 400: Scope LeadStatusLog is not allowed`. Lý do là code custom
(`LeadStatusLog`, hook đổi trạng thái, nút "Liên hệ") nằm ở `src/backend/crm/espocrm/` nhưng `docker-compose.yml`
không đưa vào container; README đang yêu cầu copy tay rồi rebuild.

**Cách sửa:** trong `docker-compose.yml`, service `espocrm`, thêm 2 mount bên cạnh volume `espocrm_data`:

```yaml
    volumes:
      - espocrm_data:/var/www/html
      - ./src/backend/crm/espocrm/custom/Espo/Custom:/var/www/html/custom/Espo/Custom
      - ./src/backend/crm/espocrm/client/custom:/var/www/html/client/custom
```

Sau đó vẫn cần chạy rebuild một lần:
`docker compose exec espocrm php command.php rebuild`. Ghi lệnh này vào bước cài đặt trong README CRM.
Đã thử trên máy kiểm tra: sau khi copy code vào và rebuild thì `setup --demo-users` chạy thành công.

### 5. Superset chưa có role `MoiGioi` / `TruongNhom` – dashboard chưa phân quyền – ĐÃ SỬA (Lộc)

**Hiện tượng:** `python -m superset.bootstrap` dựng được 4 dashboard nhưng báo
`Chưa có role Superset ['MoiGioi', 'TruongNhom']`, nên chưa gán quyền xem dashboard theo vai trò.

**Cách sửa:** cho `bootstrap.py` tự tạo 2 role (copy quyền của Gamma và thêm `datasource access` cho các
dataset `dw.v_*`) qua REST API `/api/v1/security/roles/`, rồi chạy lại phần phân quyền dashboard.
Nếu không kịp làm tự động thì giữ bước tạo tay trong README, nhưng phải có trong hướng dẫn chạy ở `danhsachnhom.md`.

### 6. Thiếu `scheduler.py` và `retention.py` – ĐÃ LÀM (Thịnh)

- `src/backend/scheduler.py`: chạy bằng APScheduler, giờ Việt Nam. Có 5 job: pipeline (crawl → ETL → tạo lead → cảnh báo,
  lúc 6h/12h/18h), alert (15 phút/lần), sync (23:30), retention (02:00), recommend (thứ Hai 07:00).
  Bước nào lỗi (gồm ETL lỗi) thì gửi email cho `ALERT_EMAIL_TO` qua `notify/mailer.py` của Lộc.
- `src/backend/jobs/retention.py`: xóa lead quá 90 ngày (dùng `crm.lead_admin` của Lộc), xóa ngay khi
  chủ nhà yêu cầu (`request-delete <SĐT>`), và lệnh `purge-all` để xóa toàn bộ dữ liệu thật khi kết thúc đồ án.
  ETL không ghi lại tên của số đã yêu cầu xóa.
- Service `scheduler` trong `docker-compose.yml`, **chỉ chạy khi bật** `--profile scheduler`
  (đề cương: hỏi giảng viên trước khi bật chạy định kỳ).
- Cách dùng: [phases/phase-7-tu-dong-hoa-va-bao-ve-du-lieu.md](phases/phase-7-tu-dong-hoa-va-bao-ve-du-lieu.md).

**Lộc lưu ý:** `jobs/alert.py` và `recommend` đã được scheduler gọi, không cần tự lập lịch thêm.

### 7. `pip install -r requirements.txt` lỗi trên Windows – ĐÃ SỬA (Thịnh)

Chú thích trong `src/backend/requirements.txt` đã viết lại không dấu; thêm `APScheduler==3.10.4`.

### 8. `.env.example` thiếu `MAPBOX_API_KEY` – ĐÃ SỬA (Lộc)

**Hiện tượng:** `docker-compose.yml` và `superset_config.py` đọc `MAPBOX_API_KEY`, nhưng `.env.example`
chưa có biến này, nên người mới không biết phải đặt key để bản đồ nhiệt hiển thị nền.

**Cách sửa:** thêm vào `.env.example`:

```
# Key Mapbox cho nền bản đồ trong Superset (để trống thì bản đồ không có nền)
MAPBOX_API_KEY=
```

### 9. Volume Postgres cũ không tự chạy file SQL mới (cả nhóm)

Postgres chỉ chạy các file trong `src/database/` khi volume còn trống. Sau khi pull code mới, **mỗi người** chạy:

```bash
docker compose exec -T postgres psql -U htkdtm -d htkdtm < src/database/05_ops.sql
docker compose exec -T postgres psql -U htkdtm -d htkdtm < src/database/06_crm.sql
docker compose exec -T postgres psql -U htkdtm -d htkdtm < src/database/07_bi_views.sql
```

Các file này chạy lại không hỏng dữ liệu. Ai có dữ liệu thô thì chạy thêm `python -m etl.load --full` trong
`src/backend` để áp phần che SĐT (mục 2, 3) và tên mô hình mới (mục 1).
Không dùng `docker compose down -v` trên máy có dữ liệu thô thật, vì lệnh này xóa luôn dữ liệu.
README đã ghi lưu ý này.

### 10. Bổ sung trang chi tiết Phongtro123 cho toàn bộ tin – ĐANG CHẠY (Thịnh, 2.161/5.013 ngày 15/12)

Đã có trang chi tiết cho 1.636/5.013 tin; đang lấy 3.377 tin còn lại (giãn 3–5 giây, khoảng 4 giờ).
Xong sẽ chạy lại ETL và xuất lại `06_dw_snapshot.sql.gz`.

### 11. Lưu ý khi chạy test CRM/BI (cả nhóm)

`tests/test_crm_bi.py` **xóa sạch** `ops.contact`, `ops.crm_lead_map`, … trước khi chạy.
Chỉ trỏ `DW_TEST_DSN` vào CSDL thử (tên có chữ `test`). Không đặt `DW_TEST_ALLOW_DB` cho CSDL đang dùng thật.

## Mục đã làm nhưng chưa tick trong `tien-do.md`

| Người | Mục | Bằng chứng |
|---|---|---|
| Lộc | Phase 5: cấu hình trường lead, phân quyền 3 vai trò, đẩy lead không trùng, đồng bộ trạng thái | Chạy được trên máy kiểm tra (sau bước thủ công ở mục 4) |
| Lộc | Phase 6: kết nối Superset, 4 dashboard, khuyến nghị hằng tuần | `superset.bootstrap`, `recommend` chạy được |
| Lộc | Phase 7: email cảnh báo, email khuyến nghị | Có `jobs/alert.py`, `recommend/email_report.py`, `notify/mailer.py`; scheduler đã gọi |
| Hiếu | Phase 4.2: `extraction_metrics.py`, `evaluate_extraction.py`, tích hợp Underthesea | Các file đã có trong `src/ai/` |
| Hiếu | Phase 4.4: tích hợp Docker Compose với ETL, kiểm thử end-to-end với PostgreSQL | ETL gọi service `api` trong compose: 0 lỗi |

Mỗi người tự xem lại và tick phần của mình. Riêng mục "Tích hợp Gemini API và Instructor": code có Gemini
nhưng không thấy dùng thư viện Instructor, Hiếu cần ghi rõ trong tiến độ (đề cương mục 9.1 có ghi instructor).
