<?php
/**
 * Ghi mỗi lần đổi trạng thái lead (kể cả lúc tạo) vào LeadStatusLog.
 * Job crm/sync_status.py đọc bảng này để nạp dw.fact_lead_activity.
 */

namespace Espo\Custom\Hooks\Lead;

use Espo\Core\Hook\Hook\AfterSave;
use Espo\ORM\Entity;
use Espo\ORM\EntityManager;
use Espo\ORM\Repository\Option\SaveOptions;

/**
 * @implements AfterSave<Entity>
 */
class StatusLog implements AfterSave
{
    public function __construct(
        private EntityManager $entityManager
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
            'name' => ($from ?? '(tạo mới)') . ' -> ' . $to,
            'leadId' => $entity->getId(),
            'fromStatus' => $from,
            'toStatus' => $to,
            'assignedUserId' => $entity->get('assignedUserId'),
        ]);
    }
}
