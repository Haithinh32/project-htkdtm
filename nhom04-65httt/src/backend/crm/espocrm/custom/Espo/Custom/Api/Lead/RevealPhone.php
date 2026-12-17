<?php
/**
 * POST /api/v1/Lead/:id/revealPhone  (nút "Liên hệ")
 *
 * Số điện thoại bị ẩn với Môi giới / Trưởng nhóm bằng phân quyền theo trường. Admin EspoCRM luôn bỏ qua
 * phân quyền theo trường, nên phoneNumber cũng được bỏ khỏi layout detail / detailSmall: mọi vai trò
 * (kể cả quản trị) xem số qua nút này để lần xem nào cũng được ghi log.
 * Endpoint kiểm tra người dùng được xem lead này, ghi PhoneRevealLog
 * (job đồng bộ chép sang ops.phone_view_log) rồi mới trả số.
 */

namespace Espo\Custom\Api\Lead;

use Espo\Core\Acl;
use Espo\Core\Api\Action;
use Espo\Core\Api\Request;
use Espo\Core\Api\Response;
use Espo\Core\Api\ResponseComposer;
use Espo\Core\Exceptions\BadRequest;
use Espo\Core\Exceptions\Forbidden;
use Espo\Core\Exceptions\NotFound;
use Espo\ORM\EntityManager;

class RevealPhone implements Action
{
    public function __construct(
        private EntityManager $entityManager,
        private Acl $acl
    ) {}

    public function process(Request $request): Response
    {
        $id = $request->getRouteParam('id');

        if (!$id) {
            throw new BadRequest();
        }

        $lead = $this->entityManager->getEntityById('Lead', $id);

        if (!$lead) {
            throw new NotFound();
        }

        if (!$this->acl->checkEntityRead($lead)) {
            throw new Forbidden();
        }

        $this->entityManager->createEntity('PhoneRevealLog', [
            'name' => (string) $lead->get('name'),
            'leadId' => $lead->getId(),
            'phoneHash' => $lead->get('phoneHash'),
            'ipAddress' => $request->getServerParam('REMOTE_ADDR'),
        ]);

        return ResponseComposer::json([
            'phoneNumber' => $lead->get('phoneNumber'),
            'name' => $lead->get('name'),
        ]);
    }
}
