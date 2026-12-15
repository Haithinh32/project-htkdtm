import { useState } from 'react'
import { App, Button, Card, Col, Collapse, Row, Skeleton, Space, Tag, Typography } from 'antd'
import { CaretRightOutlined, ClockCircleOutlined } from '@ant-design/icons'

import { API_ENDPOINTS } from '@/config/api'
import { NHOM_JOB_LIST, POLL_DANH_SACH_MS, TRANG_THAI_JOB_UI } from '@/constants'
import { useApi } from '@/hooks/useApi'
import { http } from '@/services/http'
import { formatTuongDoi } from '@/utils/format'
import JobRunModal from '@/components/JobRunModal'
import JobRunTable from '@/components/JobRunTable'
import RunJobDialog from '@/components/RunJobDialog'
import StatusTag from '@/components/StatusTag'

const PAGE_SIZE = 10

const VanHanh = () => {
  const { message } = App.useApp()
  const [selectedJob, setSelectedJob] = useState(null)
  const [openRunId, setOpenRunId] = useState(null)
  const [page, setPage] = useState(1)
  const jobs = useApi(() => http.get(API_ENDPOINTS.JOBS.LIST), { pollMs: POLL_DANH_SACH_MS })
  const runs = useApi(
    () => http.get(API_ENDPOINTS.JOB_RUNS.LIST, { limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE }),
    { pollMs: POLL_DANH_SACH_MS, deps: [page] },
  )

  const handleRun = async (job, values) => {
    const body = Object.fromEntries(Object.entries(values).filter(([, v]) => v !== undefined && v !== ''))
    try {
      const run = await http.post(API_ENDPOINTS.JOBS.RUN(job.name), body)
      setSelectedJob(null)
      setOpenRunId(run.id)
      jobs.reload()
      runs.reload()
    } catch (err) {
      message.error(err.message)
    }
  }

  if (!jobs.data) return <Skeleton active />

  return (
    <>
      <Typography.Title level={3} className="page-title">Vận hành</Typography.Title>
      <div className="page-sub">
        Chạy từng phần của hệ thống bằng một nút bấm. Mỗi lúc chỉ một job chạy; log hiện trực tiếp và lưu lại trong lịch sử.
      </div>

      {NHOM_JOB_LIST.map((group) => {
        const items = jobs.data.items.filter((j) => j.group === group.key)
        if (!items.length) return null
        return (
          <div key={group.key} style={{ marginBottom: 20 }}>
            <Typography.Title level={5}>{group.title}</Typography.Title>
            <Row gutter={[16, 16]}>
              {items.map((job) => (
                <Col xs={24} md={12} xl={8} key={job.name}>
                  <Card
                    size="small"
                    title={job.title}
                    extra={job.scheduled && <Tag icon={<ClockCircleOutlined />}>Có lịch</Tag>}
                    style={{ height: '100%' }}
                    actions={[
                      <Button key="run" type="link" icon={<CaretRightOutlined />} onClick={() => setSelectedJob(job)}>Chạy</Button>,
                      job.last_run && <Button key="log" type="link" onClick={() => setOpenRunId(job.last_run.id)}>Log gần nhất</Button>,
                    ].filter(Boolean)}
                  >
                    <Typography.Paragraph type="secondary" style={{ minHeight: 44 }}>{job.description}</Typography.Paragraph>
                    <Space>
                      {job.last_run
                        ? <><StatusTag value={job.last_run.status} config={TRANG_THAI_JOB_UI} />
                          <Typography.Text type="secondary">{formatTuongDoi(job.last_run.started_at)}</Typography.Text></>
                        : <Typography.Text type="secondary">Chưa chạy lần nào</Typography.Text>}
                    </Space>
                    <Collapse ghost size="small" items={[{
                      key: 'steps',
                      label: `${job.steps.length} bước`,
                      children: job.steps.map((s) => <div key={s.title}><Typography.Text code>{s.command}</Typography.Text></div>),
                    }]} />
                  </Card>
                </Col>
              ))}
            </Row>
          </div>
        )
      })}

      <Card title="Lịch sử chạy">
        <JobRunTable data={runs.data} isLoading={runs.isLoading} page={page} pageSize={PAGE_SIZE}
          onPageChange={setPage} onOpen={setOpenRunId} />
      </Card>

      {selectedJob && <RunJobDialog job={selectedJob} onSubmit={handleRun} onClose={() => setSelectedJob(null)} />}
      {openRunId && <JobRunModal runId={openRunId} onClose={() => { setOpenRunId(null); runs.reload() }} />}
    </>
  )
}

export default VanHanh
