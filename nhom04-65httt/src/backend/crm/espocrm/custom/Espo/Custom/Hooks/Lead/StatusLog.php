<?php
/**
 * Ghi mỗi lần đổi trạng thái lead (kể cả lúc tạo) vào LeadStatusLog.
 * Job crm/sync_status.py đọc bảng này để nạp dw.fact_lead_activity.
 */

namespace Espo\Custom\Hooks\Lead;

use Espo\Core\Hook\Hook\AfterSave;
use Espo\Core\Utils\Language;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;
use Espo\ORM\Repository\Option\SaveOptions;

/**
 * @implements AfterSave<Entity>
 */
class StatusLog implements AfterSave
{
    public function __construct(
        private EntityManager $entityManager,
        private Language $language
    ) {}

    public function afterSave(Entity $entity, SaveOptions $options): void
    {
        $isNew = $entity->isNew();

        if (!$isNew && !$entity->isAttributeChanged('status')) {
            return;
        }

        $from = $isNew ? null : $entity->getFetched('status');
        $to = $entity->get('status');

        // createdAt, createdBy do EspoCRM tự điền
        $this->entityManager->createEntity('LeadStatusLog', [
            // Tên hiển thị dùng nhãn trạng thái ("Mới -> Đang liên hệ"); mã thô vẫn ở fromStatus / toStatus
            'name' => ($from === null ? '(tạo mới)' : $this->label($from)) . ' -> ' . $this->label($to),
            'leadId' => $entity->getId(),
            'fromStatus' => $from,
            'toStatus' => $to,
            'assignedUserId' => $entity->get('assignedUserId'),
        ]);
    }

    private function label(?string $status): string
    {
        $label = $this->language->translateOption($status, 'status', 'Lead');

        return is_string($label) && $label !== '' ? $label : (string) $status;
    }
}
