import { useState } from 'react'
import { Alert, App, Button, Card, Col, Form, Input, Popconfirm, Row, Table, Tag, Typography } from 'antd'
import { DeleteOutlined, WarningOutlined } from '@ant-design/icons'

import { API_ENDPOINTS } from '@/config/api'
import { POLL_DANH_SACH_MS, XAC_NHAN_XOA_HET } from '@/constants'
import { useApi } from '@/hooks/useApi'
import { http } from '@/services/http'
import { formatThoiGian } from '@/utils/format'
import JobRunModal from '@/components/JobRunModal'

const BaoVeDuLieu = () => {
  const { message } = App.useApp()
  const [form] = Form.useForm()
  const [confirmText, setConfirmText] = useState('')
  const [openRunId, setOpenRunId] = useState(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const requests = useApi(() => http.get(API_ENDPOINTS.PROTECTION.DELETE_REQUESTS), { pollMs: POLL_DANH_SACH_MS })

  const submit = async (url, body, onDone) => {
    setIsSubmitting(true)
    try {
      const run = await http.post(url, body)
      onDone()
      setOpenRunId(run.id)
    } catch (err) {
      message.error(err.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleDeleteRequest = async () => {
    const { phone } = await form.validateFields()
    await submit(API_ENDPOINTS.PROTECTION.DELETE_REQUESTS, { phone }, () => form.resetFields())
  }

  const handlePurge = () => submit(API_ENDPOINTS.PROTECTION.PURGE, { confirm: confirmText }, () => setConfirmText(''))

  const columns = [
    { title: 'Mã băm SĐT', dataIndex: 'phone_hash_prefix', render: (v) => <Typography.Text code>{v}…</Typography.Text> },
    { title: 'Yêu cầu lúc', dataIndex: 'delete_requested_at', render: formatThoiGian },
    { title: 'SĐT mã hóa', dataIndex: 'phone_deleted', render: (v) => (v ? <Tag color="green">Đã xóa</Tag> : <Tag color="orange">Còn lưu</Tag>) },
  ]

  return (
    <>
      <Typography.Title level={3} className="page-title">Bảo vệ dữ liệu cá nhân</Typography.Title>
      <div className="page-sub">
        SĐT chỉ lưu dạng mã hóa; kho dữ liệu chỉ có mã băm. Lead không chuyển đổi tự xóa sau {requests.data?.retention_days ?? '…'} ngày (job Xóa dữ liệu quá hạn).
      </div>
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}>
          <Card title="Chủ nhà yêu cầu xóa dữ liệu">
            <Typography.Paragraph type="secondary">
              Nhập SĐT chủ nhà cung cấp. Hệ thống băm ngay trên máy chủ (SĐT không ghi vào log), rồi xóa SĐT, tên, lead trong EspoCRM
              và không tạo lại lead cho số này.
            </Typography.Paragraph>
            <Form form={form} layout="inline" style={{ marginBottom: 16 }}>
              <Form.Item name="phone" rules={[{ required: true, message: 'Nhập SĐT' }]} style={{ flex: 1 }}>
                <Input placeholder="VD: 0912 345 678" autoComplete="off" />
              </Form.Item>
              <Popconfirm title="Xóa toàn bộ dữ liệu của số này?" okText="Xóa" cancelText="Thôi" onConfirm={handleDeleteRequest}>
                <Button danger icon={<DeleteOutlined />} loading={isSubmitting}>Xóa theo yêu cầu</Button>
              </Popconfirm>
            </Form>
            <Table rowKey="phone_hash_prefix" size="small" columns={columns} dataSource={requests.data?.items}
              loading={requests.isLoading && !requests.data} pagination={{ pageSize: 8 }}
              locale={{ emptyText: 'Chưa có yêu cầu xóa' }} />
          </Card>
        </Col>
        <Col xs={24} lg={12}>
          <Card title={<><WarningOutlined style={{ color: '#cf1322' }} /> Kết thúc đồ án: xóa toàn bộ dữ liệu thật</>} className="danger-zone">
            <Alert type="error" showIcon style={{ marginBottom: 16 }}
              title="Không hoàn tác được"
              description="Xóa mọi lead trong EspoCRM, SĐT mã hóa, dữ liệu thô và tên người đăng. Chỉ giữ kho dw ẩn danh. Thư mục bản lưu src/database/data trên từng máy phải tự xóa tay." />
            <Typography.Paragraph>Gõ <Typography.Text code>{XAC_NHAN_XOA_HET}</Typography.Text> để xác nhận:</Typography.Paragraph>
            <Input value={confirmText} onChange={(e) => setConfirmText(e.target.value)} placeholder={XAC_NHAN_XOA_HET}
              style={{ marginBottom: 12 }} />
            <Button danger type="primary" block disabled={confirmText !== XAC_NHAN_XOA_HET} loading={isSubmitting} onClick={handlePurge}>
              Xóa toàn bộ dữ liệu thật
            </Button>
          </Card>
        </Col>
      </Row>
      {openRunId && <JobRunModal runId={openRunId} onClose={() => { setOpenRunId(null); requests.reload() }} />}
    </>
  )
}

export default BaoVeDuLieu
