/**
 * Nút "Liên hệ" trên trang chi tiết Lead.
 * Gọi POST Lead/:id/revealPhone (server kiểm tra quyền và ghi log) rồi hiện số điện thoại.
 */
define('custom:handlers/lead/reveal-phone', [], function () {

    class RevealPhoneHandler {

        constructor(view) {
            this.view = view;
        }

        reveal() {
            const model = this.view.model;

            Espo.Ui.notify(' ... ');

            Espo.Ajax.postRequest('Lead/' + model.id + '/revealPhone')
                .then(response => {
                    const phone = response.phoneNumber || '(không có số)';
                    const title = this.view.translate('Phone revealed', 'labels', 'Lead');
                    const safe = Handlebars.Utils.escapeExpression(phone);

                    Espo.Ui.notify(
                        title + ': <a href="tel:' + encodeURIComponent(phone) + '"><b>' + safe + '</b></a>',
                        'success',
                        30000,
                        {closeButton: true}
                    );

                    // Lead còn "Mới" thì chuyển sang "Đang liên hệ"
                    if (model.get('status') === 'moi' && this.view.getAcl().checkModel(model, 'edit')) {
                        model.save({status: 'dang_lien_he'}, {patch: true})
                            .then(() => model.fetch())
                            // tải lại panel "Lịch sử trạng thái" để thấy dòng Mới -> Đang liên hệ
                            .then(() => model.trigger('update-related:statusLogs'));
                    }
                })
                .catch(() => Espo.Ui.notify(false));
        }
    }

    return RevealPhoneHandler;
});
