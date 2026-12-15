# Lỗi cần sửa phần CRM/BI (Lộc)

Kiểm thử ngày 15/12/2026, người kiểm thử: Thịnh. Hệ thống được dựng lại trên máy sạch từ code mới nhất, cài đúng theo README,
rồi dùng Playwright đăng nhập và thao tác lần lượt với vai trò Quản trị, Trưởng nhóm và Môi giới.

Các luồng chính đã chạy đúng, gồm: giao lead, ẩn số điện thoại, nút "Liên hệ", đổi trạng thái, phân quyền 403,
`crm sync`, `recommend`, 4 dashboard và phân quyền dashboard theo role. Còn lại các lỗi dưới đây.

## A. Lead bị dịch thành "Trưởng nhóm" / "chỉ dẫn"

**Hiện tượng:** menu bên trái và tiêu đề trang danh sách lead ghi **"Trưởng nhóm"**, nút tạo mới ghi "Tạo chỉ dẫn",
luồng hoạt động ghi "tạo chỉ dẫn", "cập nhật chỉ dẫn". Nguyên nhân là bản dịch vi_VN mặc định của EspoCRM dịch "Lead"
thành "Trưởng nhóm". Tên này trùng với vai trò Trưởng nhóm môi giới nên người dùng rất dễ nhầm.

**Cách sửa:**

- `src/backend/crm/espocrm/custom/Espo/Custom/Resources/i18n/vi_VN/Global.json`: thêm `"Lead": "Lead chủ nhà"`
  vào cả `scopeNames` và `scopeNamesPlural`.
- `.../i18n/vi_VN/Lead.json`: thêm `"labels": {"Create Lead": "Tạo lead"}`.
- Chạy `docker compose exec espocrm php command.php rebuild`, rồi tải lại trình duyệt (Ctrl+F5).

## B, C. Dashboard cho môi giới / trưởng nhóm: KHÔNG CẦN LÀM NỮA

Thịnh đã gộp hệ thống thành một website <http://localhost:8090>. Trang **Báo cáo** nhúng 4 dashboard bằng guest token
của Superset, phân theo vai trò: môi giới xem 3 dashboard thị trường, trưởng nhóm và quản trị xem thêm `lead-hieu-suat`.
Người dùng không cần tài khoản Superset, nên không phải tạo user Superset (lỗi B) và không cần dashlet trên trang chủ
EspoCRM (lỗi C). Lộc không sửa 2 mục này. Dashlet `superset-dashboard.js` cứ để nguyên, không bắt buộc dùng.

## D. "Người phụ trách" và "Nhóm" hiện hai lần trên trang lead

**Hiện tượng:** hai trường này hiện ở cả khung giữa lẫn khung phải. Ô ở khung giữa chỉ đọc và không cập nhật:
trưởng nhóm vừa giao lead xong, khung giữa vẫn ghi "Trống" trong khi khung phải đã ghi "Môi giới 1".

**Cách sửa:** bỏ `assignedUser` và `teams` khỏi `custom/Espo/Custom/Resources/layouts/Lead/detail.json`,
vì khung phải đã có sẵn hai trường này.

## E. Panel "Lịch sử trạng thái" hiện mã thô và không tự làm mới

**Hiện tượng:**

- Các cột "Từ trạng thái" và "Sang trạng thái" hiện mã thô `moi`, `dang_lien_he`, thay vì "Mới", "Đang liên hệ".
- Sau khi đổi trạng thái, panel vẫn chỉ có dòng cũ, phải tải lại trang mới thấy dòng mới.
  Dữ liệu trong `LeadStatusLog` vẫn được ghi đủ, `crm sync` không bị ảnh hưởng.

**Cách sửa:**

- Trong `metadata/entityDefs/LeadStatusLog.json`, đổi `fromStatus` và `toStatus` từ `varchar` sang `enum`,
  với cùng `options` như `Lead.status`. Thêm bản dịch tương ứng trong `i18n/vi_VN/LeadStatusLog.json`.
- Làm mới panel `statusLogs` sau khi lead được lưu, ví dụ lắng nghe sự kiện `after:save` của model rồi gọi
  `fetch()` lại collection của panel. Nút "Liên hệ" cũng đổi trạng thái nên cần làm mới tương tự.

## F. Khuyến nghị "khu vực nóng" có dòng "(không rõ)"

**Hiện tượng:** email và kết quả `python -m recommend` có dòng `(không rõ): 0 -> 39 tin chính chủ`.
Đây là các tin chưa xác định được phường, không có ý nghĩa với môi giới.

**Cách sửa:** trong `src/backend/recommend/weekly.py`, phần tính khu vực nóng, bỏ các dòng có phường rỗng
hoặc là "(không rõ)" / "Chưa xác định".

## G. Không bắt buộc: giao diện Superset tiếng Anh

- Superset vẫn hiện "Filters", "No filter", "No results were returned for this query" dù đã đặt
  `BABEL_DEFAULT_LOCALE = "vi"`: Superset 6.1 không có bản dịch tiếng Việt. Không cần sửa, chỉ cần
  đặt tiêu đề chart, nhãn bộ lọc bằng tiếng Việt (đã làm).
- (Đã xong, Thịnh) Bản đồ nhiệt ở dashboard `nguon-cung` dùng nền OpenStreetMap, không cần key Mapbox:
  Superset lên 6.1.0, cấu hình `DECKGL_BASE_MAP` trong `src/superset/superset_config.py`.

## H. File do container EspoCRM tự tạo trong repo

Vì thư mục custom được mount từ repo, container đã tự tạo 2 file mặc định của EspoCRM:

- `src/backend/crm/espocrm/client/custom/modules/dummy.txt`
- `src/backend/crm/espocrm/custom/Espo/Custom/.htaccess`, nội dung `Deny from all`

Hai file này vô hại. Nên commit luôn để `git status` không báo file lạ trên máy mọi người.

## Việc khác của Lộc trong tiến độ

- Phase 6: viết 3–5 insight có số liệu, dùng `src/backend/recommend/insights.sql`.

Sửa xong thì báo Thịnh để chạy lại bộ kiểm thử Playwright.
