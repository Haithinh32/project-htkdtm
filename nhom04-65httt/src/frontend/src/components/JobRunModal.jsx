import { useEffect, useRef } from 'react'
import { App, Button, Descriptions, Modal, Space } from 'antd'
import { StopOutlined } from '@ant-design/icons'

import { API_ENDPOINTS } from '@/config/api'
import { POLL_JOB_RUN_MS, TRANG_THAI_JOB, TRANG_THAI_JOB_UI } from '@/constants'
import { useApi } from '@/hooks/useApi'
import { http } from '@/services/http'
import { formatThoiGian, formatThoiLuong } from '@/utils/format'
import StatusTag from '@/components/StatusTag'

// Xem log một lần chạy job; tự cập nhật khi job còn đang chạy
const JobRunModal = ({ runId, onClose }) => {
  const { message } = App.useApp()
  const logRef = useRef(null)
  const { data: run, reload } = useApi(() => http.get(API_ENDPOINTS.JOB_RUNS.DETAIL(runId)), { deps: [runId] })
  const isRunning = run?.status === TRANG_THAI_JOB.RUNNING

  useEffect(() => {
    if (!isRunning) return undefined
    const timer = setInterval(reload, POLL_JOB_RUN_MS)
    return () => clearInterval(timer)
  }, [isRunning, reload])

  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight
  }, [run?.output])

  const handleCancel = async () => {
    try {
      await http.post(API_ENDPOINTS.JOB_RUNS.CANCEL(runId))
      message.info('Đã gửi yêu cầu hủy')
      reload()
    } catch (err) {
      message.error(err.message)
    }
  }

  return (
    <Modal
      open
      width={920}
      title={run ? `${run.title} · lần chạy #${run.id}` : 'Đang tải...'}
      onCancel={onClose}
      footer={
        <Space>
          {isRunning && <Button danger icon={<StopOutlined />} onClick={handleCancel}>Hủy job</Button>}
          <Button type="primary" onClick={onClose}>Đóng</Button>
        </Space>
      }
    >
      {run && (
        <>
          <Descriptions size="small" column={3} style={{ marginBottom: 12 }}>
            <Descriptions.Item label="Trạng thái"><StatusTag value={run.status} config={TRANG_THAI_JOB_UI} /></Descriptions.Item>
            <Descriptions.Item label="Người chạy">{run.triggered_by}</Descriptions.Item>
            <Descriptions.Item label="Thời lượng">{formatThoiLuong(run.started_at, run.finished_at)}</Descriptions.Item>
            <Descriptions.Item label="Bắt đầu">{formatThoiGian(run.started_at)}</Descriptions.Item>
            <Descriptions.Item label="Bước" span={2}>{run.current_step || '—'}</Descriptions.Item>
          </Descriptions>
          <pre className="log-box" ref={logRef}>{run.output || 'Đang chờ output...'}</pre>
        </>
      )}
    </Modal>
  )
}

export default JobRunModal
