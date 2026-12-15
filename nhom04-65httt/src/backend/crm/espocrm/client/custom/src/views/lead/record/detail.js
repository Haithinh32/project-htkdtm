/**
 * Trang chi tiết Lead: giữ nguyên view gốc của EspoCRM (nút Convert...),
 * thêm: lưu lead xong thì tải lại panel "Lịch sử trạng thái" (statusLogs) để thấy dòng mới ngay.
 */
define('custom:views/lead/record/detail', ['crm:views/lead/record/detail'], function (Dep) {

    return Dep.extend({

        setup: function () {
            Dep.prototype.setup.call(this);

            // Panel quan hệ tự fetch lại khi model phát sự kiện update-related:<link>
            this.listenTo(this.model, 'after:save', () => {
                this.model.trigger('update-related:statusLogs');
            });
        },
    });
});
