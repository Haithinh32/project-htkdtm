# CRM, BI và email (phần của Lộc: phase 5, 6, 7)

Tài liệu này dành cho cả nhóm 4: mô tả phần CRM, dashboard và email mà Lộc phụ trách, cách cài đặt, và những điểm cần phối hợp với phần ETL (Thịnh) và AI (Hiếu).

## 1. File theo từng phase

| Phase | Việc | File |
|---|---|---|
| 5 | Bảng ánh xạ lead ↔ chủ nhà, mốc đồng bộ | [src/database/06_crm.sql](../../database/06_crm.sql) |
| 5 | Trường lead, 6 trạng thái, hook lịch sử trạng thái, nút "Liên hệ" | [crm/espocrm/](espocrm/) |
| 5 | Phân quyền 3 vai trò, tài khoản mẫu | [crm/setup_espocrm.py](setup_espocrm.py) |
| 5 | Đẩy lead từ `ops.v_lead_candidates` | [crm/push_leads.py](push_leads.py) |
| 5 | Đồng bộ trạng thái → `fact_lead_activity`, `dim_broker`, `true_group`, `ops.phone_view_log` | [crm/sync_status.py](sync_status.py) |
| 6 | Dataset SQL cho 7 KPI và 4 dashboard | [src/database/07_bi_views.sql](../../database/07_bi_views.sql) |
| 6 | Tạo 4 dashboard Superset, export ZIP | [superset/bootstrap.py](../superset/bootstrap.py) |
| 6 | Cấu hình Superset (nhúng, phân quyền dashboard, bản đồ) | [src/superset/superset_config.py](../../superset/superset_config.py) của nhóm |
| 6 | Khuyến nghị hằng tuần (4 loại) | [recommend/weekly.py](../recommend/weekly.py) |
| 6 | Số liệu cho 3–5 insight trong báo cáo | [recommend/insights.sql](../recommend/insights.sql) |
| 7 | Email cảnh báo (nguồn bị chặn, ETL lỗi, thiếu trường tăng) | [jobs/alert.py](../jobs/alert.py) |
| 7 | Email khuyến nghị hằng tuần | [recommend/email_report.py](../recommend/email_report.py) |
| 7 | Hàm xóa lead phía CRM để `retention.py` gọi | [crm/lead_admin.py](lead_admin.py) |
| – | Kiểm thử tích hợp | [tests/test_crm_bi.py](../tests/test_crm_bi.py) |

`06_crm.sql` và `07_bi_views.sql` nằm cùng thư mục với `01`–`05`, nên tự chạy khi khởi tạo volume PostgreSQL mới. Với kho đã có sẵn, chạy tay `06_crm.sql` và `07_bi_views.sql`. Kho ẩn danh `fallback/dw_snapshot.sql.gz` **không** tự nạp nữa: dữ liệu chính do Khởi tạo hệ thống thu thập, kho ẩn danh chỉ là dự phòng khi mất mạng / nguồn lỗi (xem README gốc).

### Dữ liệu thật trong kho ẩn danh dự phòng (`fallback/dw_snapshot.sql.gz`)

Mọi view, dashboard, khuyến nghị đều chạy trên dữ liệu thật, không còn dữ liệu giả. Với bản chia sẻ hiện tại (1 lượt crawl, 9.630 tin Phongtro123 + Chợ Tốt):

- **Có số ngay:** dashboard 1–3 (số tin, giá trung vị, giá/m², phân bố giá, bản đồ, bảng phường, tin giá thấp bất thường).
- **Trống cho tới khi xong phase 4 (Owner Score):** tỉ lệ / số tin chính chủ (mọi người đăng đang là "Chưa xác định"), `ops.v_lead_candidates`, nên `push-leads` chưa tạo lead nào.
- **Trống cho tới khi có lead trong EspoCRM:** dashboard 4, khuyến nghị gọi trước, lead bị bỏ quên.
- **Trống cho tới khi crawler chạy nhiều ngày:** "số ngày hiển thị" (chưa tin nào biến mất).
- **Ngày dùng cho "N ngày gần nhất"** là ngày có dữ liệu mới nhất (`dw.v_kpi_config.ref_date`), không phải hôm nay, nên kho chia sẻ nạp sau nhiều tuần vẫn ra số. Khi crawler chạy hằng ngày, mốc này chính là hôm nay.
- **Ngày đăng:** Phongtro123 hầu như không công bố ngày đăng; khi đó dùng ngày crawler thấy tin lần đầu (`has_posted_date = false` trong `dw.v_listing_enriched`). Vì vậy tuần đầu crawl có một "đỉnh" tin mới.

## 2. Luồng dữ liệu

```text
ETL + AI ──> dw.dim_poster, fact_listing, fact_owner_score, ops.contact
                │
                ▼  ops.v_lead_candidates (chính chủ, có SĐT, chưa yêu cầu xóa)
   python -m crm push-leads ──> EspoCRM Lead (1 lead / chủ nhà đã gộp cụm)
                                   │ hook PHP: LeadStatusLog, nút Liên hệ: PhoneRevealLog
   python -m crm sync <────────────┘
     ├─> dw.fact_lead_activity, dw.dim_broker
     ├─> dw.fact_owner_score.true_group (môi giới xác minh)
     └─> ops.phone_view_log
                │
   dw.v_* (07_bi_views.sql) ──> Superset 4 dashboard ──> nhúng vào EspoCRM
                └─> python -m recommend ──> callPriority trên lead + email tuần
   ops.crawl_run, ops.quality_log ──> python -m jobs.alert ──> email quản trị viên
```

## 3. Cài đặt

Chạy các lệnh trong thư mục `src/backend`:

```powershell
pip install -r requirements.txt -r crm/requirements.txt
```

`requirements.txt` chung của nhóm chưa có `requests` (phần CRM/BI cần), nên cài thêm `crm/requirements.txt`. Máy chưa cài thì `tests/test_crm_bi.py` tự bỏ qua, không làm hỏng `pytest` của cả nhóm.

Biến môi trường đọc từ file `.env` của nhóm, **cùng tên với `docker-compose.yml`**: `ESPOCRM_ADMIN_USERNAME`, `ESPOCRM_ADMIN_PASSWORD`, `ESPOCRM_API_KEY`, `ESPOCRM_PORT`, `SUPERSET_ADMIN_USERNAME`, `SUPERSET_ADMIN_PASSWORD`, `SUPERSET_PORT`, `POSTGRES_*`. Các biến riêng của phần này nằm ở mục "CRM và BI" cuối [.env.example](../../../.env.example). Tên cũ (`ESPO_API_KEY`, `ESPO_ADMIN_USER`, `ESPO_ADMIN_PASSWORD`, `SUPERSET_ADMIN_USER`) vẫn được nhận.

### 3.1. EspoCRM (phase 5)

1. Đưa phần tùy biến vào EspoCRM. Với Docker Compose của nhóm, service `espocrm` đã mount sẵn:
   - `crm/espocrm/custom/Espo/Custom` → `/var/www/html/custom/Espo/Custom`
   - `crm/espocrm/client/custom` → `/var/www/html/client/custom`

   Máy đang chạy container cũ (chưa có mount) thì tạo lại container. Dữ liệu trong volume `espocrm_data` vẫn giữ nguyên:

   ```powershell
   docker compose up -d espocrm
   ```

   Không dùng Docker thì chép hai thư mục trên vào đúng vị trí trong thư mục cài EspoCRM.
2. Rebuild để EspoCRM nhận trường, ACL và hook mới. Bỏ bước này thì `crm setup` báo lỗi `Scope LeadStatusLog is not allowed`:

   ```powershell
   docker compose exec espocrm php command.php rebuild
   ```

   Lưu ý: thư mục được mount từ repo, nên nếu sửa trường hoặc layout bằng *Administration → Entity Manager*,
   EspoCRM sẽ ghi thẳng vào `crm/espocrm/custom/` trong repo. Kiểm tra `git status` trước khi commit.
3. Tạo team, role và tài khoản. Nên đặt sẵn `ESPO_DEMO_PASSWORD` trong `.env` để mật khẩu demo cố định:

   ```powershell
   python -m crm setup --demo-users   # in ESPOCRM_API_KEY và mật khẩu demo -> điền vào .env
   ```

   Lệnh này cũng:
   - Tạo Dashboard Template "HTKDTM - Môi giới" (3 dashboard thị trường) và "HTKDTM - Trưởng nhóm" (thêm dashboard
     lead). Mỗi dashboard là một tab trên trang chủ, URL lấy từ `SUPERSET_URL` (mặc định `http://localhost:<SUPERSET_PORT>`).
     Với `--demo-users` thì gán luôn cho `moigioi1..4` và `truongnhom1` (ghi đè trang chủ của họ).
   - Với `--demo-users`, tạo user Superset cùng tên, cùng mật khẩu (role `MoiGioi` / `TruongNhom`) để dashboard nhúng
     không hiện trang đăng nhập. Người dùng đăng nhập Superset một lần trên trình duyệt; cùng `localhost` nên cookie
     dùng chung cho khung nhúng. Superset chưa chạy thì lệnh chỉ in cảnh báo, chạy lại sau.
   - Chạy lại được. User Superset đã có thì được đặt lại role và mật khẩu theo mật khẩu demo.

Đã tùy biến trên EspoCRM:

- **Trạng thái lead:** `moi` → `dang_lien_he` → `xac_minh_chinh_chu` / `loai_moi_gioi` → `da_ky_gui` → `da_cho_thue`. Mã trùng với `dw.dim_lead_status.code`.
- **Trường mới:** điểm chính chủ, lý do, phường, quận cũ, loại hình, giá, diện tích, số tin đã gộp, link tin đăng, lần đăng đầu và gần nhất, nhóm thật (môi giới chọn), thứ tự nên gọi, khuyến nghị tuần.
- **Nút "Liên hệ":** số điện thoại bị ẩn với Môi giới và Trưởng nhóm. Bấm nút gọi `POST /api/v1/Lead/:id/revealPhone`; server kiểm tra quyền, ghi `PhoneRevealLog` rồi mới trả số. Lần đồng bộ sau sẽ chép log này sang `ops.phone_view_log`.
- **Lịch sử trạng thái:** hook ghi `LeadStatusLog`, hiển thị ở panel dưới trang lead bằng tên trạng thái tiếng Việt. Panel tự làm mới sau khi lưu lead hoặc bấm "Liên hệ".
- **Tên gọi:** bản dịch vi_VN mặc định của EspoCRM gọi Lead là "Trưởng nhóm" / "Chỉ dẫn"; đã đổi thành "Lead chủ nhà" để không nhầm với vai trò Trưởng nhóm.

| Vai trò | Lead | Số điện thoại | Tài khoản demo |
|---|---|---|---|
| Môi giới | Chỉ lead được giao | Chỉ qua nút Liên hệ | `moigioi1`..`moigioi4` |
| Trưởng nhóm môi giới | Toàn bộ lead của team, giao lead | Chỉ qua nút Liên hệ | `truongnhom1` |
| Quản trị viên | Toàn quyền, xem nhật ký xem SĐT | Có | `quantri1` |
| Tích hợp hệ thống | API user `htkdtm-sync` dùng cho các job | Ghi | – |

Lead mới được gán team theo quận cũ, xem [team_map.json](team_map.json). Tên quận trong kho có tiền tố ("Quận Cầu Giấy", "Huyện Gia Lâm"); khi so khớp tiền tố được bỏ đi, nên trong file chỉ ghi "Cầu Giấy".

### 3.2. Superset (phase 6)

1. Cấu hình đã có sẵn trong [src/superset/superset_config.py](../../superset/superset_config.py) của nhóm: cho phép nhúng (`EMBEDDED_SUPERSET`, `TALISMAN_ENABLED = False`), phân quyền từng dashboard theo role (`DASHBOARD_RBAC`), drill-by, API quản lý role và user (`FAB_ADD_SECURITY_API`), nền OpenStreetMap cho bản đồ nhiệt (`DECKGL_BASE_MAP`, Superset 6.1, không cần key). Sửa cấu hình thì chạy lại `docker compose up -d --build superset`.
   - **Key Mapbox (tùy chọn):** có key `pk.…` (đăng ký miễn phí ở https://account.mapbox.com/auth/signup/, mục *Tokens*) thì đặt vào
     `MAPBOX_API_KEY` trong `.env` để có thêm lựa chọn nền Mapbox. Để trống thì bản đồ nhiệt vẫn có nền OpenStreetMap.
   - **Ngôn ngữ:** Superset 6.1 chưa có bản dịch tiếng Việt, nên nút và menu ("Filters", "EDIT DASHBOARD") là tiếng Anh.
     Không đặt `BABEL_DEFAULT_LOCALE = "vi"`: `LANGUAGES` mặc định rỗng nên giao diện Superset đọc
     `LANGUAGES["vi"].flag` bị lỗi, trang đăng nhập và dashlet trong EspoCRM chỉ hiện trang trắng.
     Tên chart, bộ lọc và nhãn số liệu do `bootstrap.py` đặt đều là tiếng Việt.
2. Kết nối kho: để trống `SUPERSET_DW_URI` thì Superset dùng `POSTGRES_USER` (đủ cho demo). Nên dùng role chỉ đọc schema `dw` (không thấy `raw`, `ops`, nơi có SĐT mã hóa). Tạo một lần bằng tay, thay `<mat_khau>`:

   ```sql
   CREATE ROLE bi_reader LOGIN PASSWORD '<mat_khau>';
   GRANT CONNECT ON DATABASE htkdtm TO bi_reader;
   GRANT USAGE ON SCHEMA dw TO bi_reader;
   GRANT SELECT ON ALL TABLES IN SCHEMA dw TO bi_reader;
   ALTER DEFAULT PRIVILEGES IN SCHEMA dw GRANT SELECT ON TABLES TO bi_reader;
   ```

   rồi đặt `SUPERSET_DW_URI=postgresql+psycopg2://bi_reader:<mat_khau>@postgres:5432/htkdtm`. Mật khẩu không ghi vào file SQL của repo.
3. Tạo dashboard và export. `bootstrap.py` tự tạo hoặc cập nhật 2 role `MoiGioi` và `TruongNhom` (quyền như Gamma, cộng quyền đọc đúng các dataset của dashboard mà role đó được xem):

   ```powershell
   python superset/bootstrap.py           # tạo/cập nhật database, 7 dataset, 26 chart, 4 dashboard
   python superset/bootstrap.py --export  # superset/export/htkdtm_dashboards.zip để nộp
   ```

4. Nhúng vào EspoCRM: `crm setup` đã tạo sẵn Dashboard Template (mục 3.1). Với user mới, quản trị viên vào *Administration → Dashboard Templates*, chọn template rồi bấm *Deploy to Users*. Nếu khung không nhúng được, dashlet có link "Mở ở tab riêng".

| Dashboard (slug) | Nội dung | Vai trò được xem |
|---|---|---|
| `thi-truong` | 4 thẻ KPI, tin mới theo ngày, cơ cấu người đăng, tỉ lệ chính chủ theo nguồn, tin chính chủ theo tuần | Môi giới, Trưởng nhóm |
| `nguon-cung` | Bản đồ nhiệt theo phường, treemap quận cũ → phường mới, drill-by, số ngày hiển thị, bảng theo phường | Môi giới, Trưởng nhóm |
| `gia-thue` | Pivot giá trung vị phường × loại hình, phân bố giá, xu hướng giá, bảng tin giá thấp bất thường | Môi giới, Trưởng nhóm |
| `lead-hieu-suat` | Thẻ KPI, phễu, chuyển đổi theo môi giới, độ chính xác Owner Score so với baseline, chỗ nghẽn, lead bị bỏ quên | Trưởng nhóm |

Bộ lọc dùng chung: thời gian, phường, loại hình, nguồn, nhóm người đăng. Dashboard 4 dùng bộ lọc môi giới, nhóm, phường.

Định nghĩa 7 KPI nằm trong `07_bi_views.sql` và các metric của `bootstrap.py`:

| KPI | Định nghĩa |
|---|---|
| Số tin mới | `COUNT(*)` tin |
| Tỉ lệ chính chủ | `AVG(is_owner)` |
| Giá thuê trung vị | `percentile_cont(0.5)` của giá |
| Giá/m² trung vị | `percentile_cont(0.5)` của giá/m² |
| Số ngày hiển thị | Trung vị `days_visible` của tin đã biến mất |
| Tỉ lệ chuyển đổi | Số lead đã ký gửi / số lead đã liên hệ |
| Độ chính xác Owner Score | `AVG(is_correct)` trên lead đã xác minh, theo tuần |

Ngưỡng cấu hình đặt trong `dw.v_kpi_config`: giá thấp bất thường khi dưới 40% trung vị (cùng ngưỡng `PRICE_LOW_RATIO` của ETL) và có ít nhất 5 tin cùng nhóm; lead bị coi là bỏ quên khi ở trạng thái Mới quá 3 ngày.

### 3.3. Lịch chạy (đưa vào `scheduler.py` của Thịnh)

| Việc | Hàm | Tần suất | Chạy tay |
|---|---|---|---|
| Tạo / cập nhật lead (sau mỗi lượt ETL + chấm điểm) | `crm.push_leads.run()` | vài lần/ngày | `python -m crm push-leads` |
| Đồng bộ trạng thái lead về kho | `crm.sync_status.run()` | hằng ngày | `python -m crm sync` |
| Email cảnh báo | `jobs.alert.run()` | 15 phút/lần (không gửi lặp) | `python -m jobs.alert` |
| Khuyến nghị + email tuần | `recommend.weekly.run()` | sáng thứ Hai | `python -m recommend [--no-email] [--no-crm]` |
| Xóa lead quá hạn (trong `retention.py`) | `crm.lead_admin.delete_expired_leads()` | hằng đêm | `python -m crm delete-expired` |
| Xóa theo yêu cầu (trong `retention.py`) | `crm.lead_admin.delete_leads_by_phone_hash(h)` | khi `ops.contact.delete_requested_at` được đặt | `python -m crm delete-phone <hash>` |

Khi demo, đặt `MAIL_PREVIEW_DIR` để ghi email ra file HTML thay vì gửi thật.

## 4. Kiểm thử

Bộ test chạy trên **CSDL thử riêng** nạp kho dữ liệu thật (test ghi và xóa dữ liệu, nên tên CSDL bắt buộc có chữ `test`; trỏ nhầm vào kho chính sẽ bị từ chối). Tạo một lần, chạy trong thư mục `nhom04-65httt`:

```powershell
docker exec htkdtm-postgres createdb -U htkdtm htkdtm_test
Get-ChildItem src/database/0*.sql* | Sort-Object Name | ForEach-Object {
    if ($_.Extension -eq ".gz") { docker exec htkdtm-postgres sh -c "gunzip -c /docker-entrypoint-initdb.d/$($_.Name) | psql -q -U htkdtm -d htkdtm_test" }
    else { docker exec htkdtm-postgres psql -q -U htkdtm -d htkdtm_test -f /docker-entrypoint-initdb.d/$($_.Name) }
}
```

Chạy test trong thư mục `src/backend`:

```powershell
$env:DW_TEST_DSN = "postgresql://htkdtm:<mật khẩu>@localhost:5432/htkdtm_test"
python -m unittest tests.test_crm_bi -v
python superset/bootstrap.py --dry-run
```

Kho chia sẻ chưa có Owner Score, SĐT mã hóa và nhật ký crawl, nên đầu mỗi lần chạy test tự làm sạch các bảng CRM / lead / `ops` của CSDL thử rồi thêm dữ liệu mồi tối thiểu **gắn trên người đăng và tin thật**: điểm cho 40 người đăng có SĐT, SĐT thử `+8491xxxxxxx` (dạng E.164 như ETL; EspoCRM 9 từ chối số sai định dạng) mã hóa bằng khóa thử, 1 lượt crawl bị chặn 429, 1 lần tỉ lệ thiếu `area_m2` tăng vọt. Bộ test dùng EspoCRM giả lập trong bộ nhớ và kiểm tra:

- Tạo lead từ tin thật, kể cả tin không có ngày đăng; gán team theo quận cũ (chạy lại không trùng, mất ánh xạ vẫn tìm lại được lead).
- Đồng bộ trạng thái, nhóm thật, log xem số.
- Khuyến nghị và email.
- Toàn bộ truy vấn của 26 chart.
- Email cảnh báo (không gửi lặp).
- Xóa lead.
- Escape HTML trong email.

## 5. Cần thống nhất với Thịnh và Hiếu

- **Tên mô hình (đã chốt):** ETL đổi tên khi ghi `dw.dim_model`: API trả `owner_score_logistic` → `owner_score` (mô hình chính), `owner_score_baseline` → `keyword_baseline`. View KPI lọc theo hai tên này (cấu hình trong `dw.v_kpi_config`). Dashboard 4 có cả độ chính xác của mô hình chính và của baseline để so sánh; ô của mô hình chính sẽ trống cho tới khi có mô hình Logistic.
- **Thay đổi trên bảng của nhóm:** `06_crm.sql` thêm cột `espo_log_id` (unique) vào `ops.phone_view_log` để chép log nhiều lần không bị trùng.
- **`retention.py`:** khi xóa dữ liệu theo hạn, gọi thêm hai hàm trong `crm.lead_admin` để xóa cả lead trong EspoCRM. EspoCRM chỉ xóa mềm, nên các hàm này ghi đè dữ liệu cá nhân trước khi xóa.
