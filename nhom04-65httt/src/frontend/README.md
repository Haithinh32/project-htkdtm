# Giao diện người dùng

Nhóm **không tự viết frontend riêng**. Theo đề cương mục 12.1, nhóm dùng EspoCRM (mã nguồn mở, có giao diện
tiếng Việt) làm website chính, vì EspoCRM đã có sẵn đăng nhập, phân quyền, REST API và cấu hình trường trên giao diện.
Dashboard dùng Apache Superset, nhúng vào EspoCRM.

| Phần giao diện | Nằm ở đâu |
|---|---|
| Website quản lý lead (đăng nhập, 3 vai trò) | EspoCRM, service `espocrm` trong `docker-compose.yml` |
| Trường lead, layout, 6 trạng thái, bản dịch | [src/backend/crm/espocrm/custom/](../backend/crm/espocrm/custom/) |
| Nút "Liên hệ" (hiện số điện thoại, ghi nhật ký) | [src/backend/crm/espocrm/client/custom/src/handlers/lead/reveal-phone.js](../backend/crm/espocrm/client/custom/src/handlers/lead/reveal-phone.js) |
| Dashlet nhúng dashboard Superset | [src/backend/crm/espocrm/client/custom/src/views/dashlets/superset-dashboard.js](../backend/crm/espocrm/client/custom/src/views/dashlets/superset-dashboard.js) |
| 4 dashboard Superset | [src/backend/superset/bootstrap.py](../backend/superset/bootstrap.py), cấu hình [src/superset/](../superset/) |

Cài đặt và cách dùng: [src/backend/crm/README.md](../backend/crm/README.md).
