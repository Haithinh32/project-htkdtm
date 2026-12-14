/**
 * Dashlet nhúng dashboard Superset (chế độ standalone) bằng iframe.
 * Quản trị viên thêm dashlet vào Dashboard Template của từng vai trò:
 *   - Môi giới: Tổng quan thị trường, Nguồn cung, Giá thuê
 *   - Trưởng nhóm: thêm "Lead và hiệu suất"
 * Quyền xem dữ liệu vẫn do role Superset (DASHBOARD_RBAC) quyết định.
 * Nếu trình duyệt chặn iframe, bấm "Mở ở tab riêng" (phương án dự phòng của đề cương).
 */
define('custom:views/dashlets/superset-dashboard', ['views/dashlets/abstract/base'], function (Dep) {

    return Dep.extend({

        name: 'SupersetDashboard',

        templateContent:
            '{{#if url}}' +
                '<iframe src="{{url}}" style="width:100%;height:100%;min-height:480px;border:0;" ' +
                'loading="lazy" referrerpolicy="strict-origin-when-cross-origin"></iframe>' +
                '<div class="small text-muted" style="margin-top:4px;">' +
                    '<a href="{{url}}" target="_blank" rel="noopener">Mở ở tab riêng</a>' +
                '</div>' +
            '{{else}}' +
                '<div class="text-muted">Chưa cấu hình URL dashboard.</div>' +
            '{{/if}}',

        data: function () {
            const url = this.getOption('url') || '';

            // Chỉ cho phép http(s), tránh javascript: URL
            return {url: /^https?:\/\//i.test(url) ? url : null};
        },
    });
});
