import { useState } from 'react'
import { Alert, App, Card, Skeleton, Space, Switch, Table, Typography } from 'antd'

import { API_ENDPOINTS } from '@/config/api'
import { useApi } from '@/hooks/useApi'
import { http } from '@/services/http'
import { formatThoiGian, formatTuongDoi } from '@/utils/format'

const LichChay = () => {
  const { message, modal } = App.useApp()
  const [isSaving, setIsSaving] = useState(false)
  const { data, reload } = useApi(() => http.get(API_ENDPOINTS.SCHEDULE))

  const save = async (enabled) => {
    setIsSaving(true)
    try {
      await http.put(API_ENDPOINTS.SCHEDULE, { enabled })
      message.success(enabled ? 'Đã bật lịch chạy tự động' : 'Đã tắt lịch chạy tự động')
      reload()
    } catch (err) {
      message.error(err.message)
    } finally {
      setIsSaving(false)
    }
  }

  const handleToggle = (enabled) => {
    if (!enabled) {
      save(false)
      return
    }
    modal.confirm({
      title: 'Bật lịch chạy tự động?',
      content: 'Hệ thống sẽ tự thu thập tin theo giờ đã đặt. Theo đề cương, chỉ bật sau khi đã hỏi ý kiến giảng viên.',
      okText: 'Đã hỏi, bật lịch',
      cancelText: 'Thôi',
      onOk: () => save(true),
    })
  }

  if (!data) return <Skeleton active />

  const columns = [
    { title: 'Job', dataIndex: 'title' },
    { title: 'Lịch', dataIndex: 'rule' },
    { title: 'Lần chạy kế tiếp', dataIndex: 'next_run_at', render: (v) => `${formatThoiGian(v)} (${formatTuongDoi(v)})` },
  ]

  return (
    <>
      <Typography.Title level={3} className="page-title">Lịch chạy tự động</Typography.Title>
      <div className="page-sub">Giờ Việt Nam. Đổi giờ bằng các biến SCHEDULE_* trong .env rồi khởi động lại cổng quản trị.</div>
      <Card style={{ marginBottom: 16 }}>
        <Space size="large" align="center">
          <Switch checked={data.enabled} loading={isSaving} onChange={handleToggle} />
          <div>
            <Typography.Text strong>{data.enabled ? 'Đang BẬT' : 'Đang TẮT'}</Typography.Text>
            {data.updated_by && (
              <div><Typography.Text type="secondary">Đổi lần cuối bởi {data.updated_by} lúc {formatThoiGian(data.updated_at)}</Typography.Text></div>
            )}
          </div>
        </Space>
        <Alert type="info" showIcon style={{ marginTop: 16 }}
          title="Job đến giờ mà đang có job khác chạy thì bỏ lượt đó. Job lỗi sẽ gửi email cho quản trị viên (ALERT_EMAIL_TO). Không bật cùng lúc với service scheduler riêng (profile scheduler)." />
      </Card>
      <Card title="Các job theo lịch">
        <Table rowKey="job" size="small" columns={columns} dataSource={data.items} pagination={false} />
      </Card>
    </>
  )
}

export default LichChay
