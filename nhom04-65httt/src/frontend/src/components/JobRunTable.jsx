import { Button, Table } from 'antd'

import { TRANG_THAI_JOB_UI } from '@/constants'
import { formatThoiGian, formatThoiLuong } from '@/utils/format'
import StatusTag from '@/components/StatusTag'

// Bảng lịch sử chạy job (ops.job_run)
const JobRunTable = ({ data, isLoading, page, pageSize, onPageChange, onOpen }) => {
  const columns = [
    { title: '#', dataIndex: 'id', width: 70 },
    { title: 'Job', dataIndex: 'title' },
    { title: 'Trạng thái', dataIndex: 'status', width: 120, render: (v) => <StatusTag value={v} config={TRANG_THAI_JOB_UI} /> },
    { title: 'Người chạy', dataIndex: 'triggered_by', width: 130 },
    { title: 'Bắt đầu', dataIndex: 'started_at', width: 150, render: formatThoiGian },
    { title: 'Thời lượng', key: 'duration', width: 140, render: (_, r) => formatThoiLuong(r.started_at, r.finished_at) },
    { title: '', key: 'action', width: 90, render: (_, r) => <Button size="small" onClick={() => onOpen(r.id)}>Xem log</Button> },
  ]

  return (
    <Table
      rowKey="id"
      size="small"
      columns={columns}
      dataSource={data?.items}
      loading={isLoading && !data}
      pagination={{ current: page, pageSize, total: data?.total, onChange: onPageChange, showSizeChanger: false }}
    />
  )
}

export default JobRunTable
