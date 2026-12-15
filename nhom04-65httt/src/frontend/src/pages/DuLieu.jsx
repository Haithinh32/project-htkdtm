import { useState } from 'react'
import { Card, Progress, Table, Tabs, Tag, Tooltip, Typography } from 'antd'

import { API_ENDPOINTS } from '@/config/api'
import { POLL_DANH_SACH_MS, TRANG_THAI_CRAWL_UI } from '@/constants'
import { useApi } from '@/hooks/useApi'
import { http } from '@/services/http'
import { formatPhanTram, formatSo, formatThoiGian, formatThoiLuong } from '@/utils/format'
import StatusTag from '@/components/StatusTag'

const PAGE_SIZE = 20
// Cùng ngưỡng với jobs/alert.py: tăng >= 20 điểm % và tỉ lệ thiếu mới >= 30% thì cảnh báo
const NGUONG_TANG = 0.2
const NGUONG_THIEU = 0.3
const TRUONG_TOAN_BAN_GHI = '*'

const CrawlRunsTab = () => {
  const [page, setPage] = useState(1)
  const { data, isLoading } = useApi(
    () => http.get(API_ENDPOINTS.DATA.CRAWL_RUNS, { limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE }),
    { pollMs: POLL_DANH_SACH_MS, deps: [page] },
  )
  const columns = [
    { title: '#', dataIndex: 'run_id', width: 70 },
    { title: 'Nguồn', dataIndex: 'source', width: 120 },
    { title: 'Trạng thái', dataIndex: 'status', width: 120, render: (v) => <StatusTag value={v} config={TRANG_THAI_CRAWL_UI} /> },
    { title: 'Bắt đầu', dataIndex: 'started_at', width: 150, render: formatThoiGian },
    { title: 'Thời lượng', key: 'd', width: 130, render: (_, r) => formatThoiLuong(r.started_at, r.finished_at) },
    { title: 'Tin lấy được', dataIndex: 'items_fetched', align: 'right', render: formatSo },
    { title: 'Tin mới', dataIndex: 'items_new', align: 'right', render: formatSo },
    { title: 'Lỗi HTTP', key: 'e', render: (_, r) => (r.http_errors ? `${r.http_errors} (mã cuối ${r.last_http_code ?? '—'})` : 0) },
    { title: 'Ghi chú', dataIndex: 'error_message', ellipsis: true },
  ]
  return (
    <Table rowKey="run_id" size="small" columns={columns} dataSource={data?.items} loading={isLoading && !data}
      pagination={{ current: page, pageSize: PAGE_SIZE, total: data?.total, onChange: setPage, showSizeChanger: false }} />
  )
}

const QualityTab = () => {
  const { data, isLoading } = useApi(() => http.get(API_ENDPOINTS.DATA.QUALITY))
  const isAlert = (r) => r.missing_rate >= NGUONG_THIEU && r.missing_rate - (r.prev_missing_rate ?? 0) >= NGUONG_TANG
  const columns = [
    { title: 'Nguồn', dataIndex: 'source', width: 120 },
    { title: 'Trường', dataIndex: 'field_name', render: (v) => (v === TRUONG_TOAN_BAN_GHI ? 'Toàn bản ghi' : v) },
    { title: 'Lượt ETL', dataIndex: 'etl_run_at', width: 150, render: formatThoiGian },
    { title: 'Số bản ghi', dataIndex: 'n_total', align: 'right', render: formatSo },
    {
      title: 'Tỉ lệ thiếu', dataIndex: 'missing_rate', width: 220,
      render: (v, r) => (
        <Tooltip title={`Lượt trước: ${formatPhanTram(r.prev_missing_rate)}`}>
          <Progress percent={Number((v * 100).toFixed(1))} size="small" status={isAlert(r) ? 'exception' : 'normal'} />
        </Tooltip>
      ),
    },
    { title: 'Không hợp lệ', dataIndex: 'n_invalid', align: 'right', render: formatSo },
    { title: '', key: 'flag', width: 120, render: (_, r) => isAlert(r) && <Tag color="red">Tăng bất thường</Tag> },
  ]
  return (
    <>
      <Typography.Paragraph type="secondary">
        Lượt ETL mới nhất của mỗi nguồn. Đỏ = tỉ lệ thiếu ≥ 30% và tăng ≥ 20 điểm % so với lượt trước (có email cảnh báo).
      </Typography.Paragraph>
      <Table rowKey={(r) => `${r.source}-${r.field_name}`} size="small" columns={columns} dataSource={data?.items}
        loading={isLoading && !data} pagination={false} />
    </>
  )
}

const DuLieu = () => (
  <>
    <Typography.Title level={3} className="page-title">Dữ liệu thu thập</Typography.Title>
    <div className="page-sub">Nhật ký thu thập (bị chặn 403/429 thì dừng, không vượt chặn) và chất lượng dữ liệu sau ETL.</div>
    <Card>
      <Tabs items={[
        { key: 'crawl', label: 'Lượt thu thập', children: <CrawlRunsTab /> },
        { key: 'quality', label: 'Chất lượng dữ liệu', children: <QualityTab /> },
      ]} />
    </Card>
  </>
)

export default DuLieu
