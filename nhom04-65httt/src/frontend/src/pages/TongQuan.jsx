import { Alert, Button, Card, Col, List, Row, Skeleton, Statistic, Typography } from 'antd'
import { BarChartOutlined, ExperimentOutlined, PlayCircleOutlined, TeamOutlined } from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'

import { API_ENDPOINTS } from '@/config/api'
import { POLL_TONG_QUAN_MS, ROUTES, TRANG_THAI_CRAWL_UI, TRANG_THAI_DICH_VU, TRANG_THAI_DICH_VU_UI } from '@/constants'
import { useAuth } from '@/context/AuthContext'
import { useApi } from '@/hooks/useApi'
import { http } from '@/services/http'
import { formatSo, formatThoiGian, formatTuongDoi } from '@/utils/format'
import StatusTag from '@/components/StatusTag'

const STAT_CRM_LEADS = 'crm_leads'
const ICON_STYLE = { fontSize: 28, color: '#1f6f5c' }
const CHUC_NANG_CHUNG = [
  { route: ROUTES.CRM, icon: <TeamOutlined style={ICON_STYLE} />, title: 'Quản lý lead',
    description: 'Danh sách chủ nhà, gọi điện, cập nhật trạng thái (EspoCRM)' },
  { route: ROUTES.BI, icon: <BarChartOutlined style={ICON_STYLE} />, title: 'Báo cáo',
    description: 'Dashboard thị trường, nguồn cung, giá thuê, hiệu suất' },
  { route: ROUTES.AI, icon: <ExperimentOutlined style={ICON_STYLE} />, title: 'Phân tích AI',
    description: 'Bóc tách tin đăng, chấm Owner Score' },
]
const CHUC_NANG_QUAN_TRI = { route: ROUTES.OPERATIONS, icon: <PlayCircleOutlined style={ICON_STYLE} />,
  title: 'Vận hành', description: 'Thu thập, ETL, đồng bộ CRM, gợi ý, cảnh báo' }

const TongQuan = () => {
  const { isAdmin } = useAuth()
  const navigate = useNavigate()
  const { data, error } = useApi(() => http.get(API_ENDPOINTS.OVERVIEW), { pollMs: POLL_TONG_QUAN_MS })

  if (error) return <Alert type="error" showIcon title={error.message} />
  if (!data) return <Skeleton active />

  const crmLeads = data.stats.find((s) => s.key === STAT_CRM_LEADS)?.value
  const isServiceDown = data.services.some((s) => s.status === TRANG_THAI_DICH_VU.DOWN)
  const chucNang = isAdmin ? [...CHUC_NANG_CHUNG, CHUC_NANG_QUAN_TRI] : CHUC_NANG_CHUNG

  return (
    <>
      <Typography.Title level={3} className="page-title">Tổng quan</Typography.Title>
      <div className="page-sub">Mọi phần của hệ thống trong một trang: CRM, báo cáo, AI và vận hành.</div>

      {isAdmin && crmLeads === 0 && (
        <Alert type="warning" showIcon style={{ marginBottom: 16 }} title="Hệ thống chưa khởi tạo"
          description="Chưa có lead nào trong EspoCRM. Vào Vận hành → Khởi tạo hệ thống để cấu hình CRM, dashboard và nạp dữ liệu (chỉ cần chạy một lần)."
          action={<Button type="primary" onClick={() => navigate(ROUTES.OPERATIONS)}>Đi tới Vận hành</Button>} />
      )}
      {isServiceDown && (
        <Alert type="error" showIcon style={{ marginBottom: 16 }} title="Có dịch vụ không truy cập được"
          description="Kiểm tra Docker Desktop đang chạy và các container đã lên (lần đầu EspoCRM, Superset mất 1–2 phút)." />
      )}

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={14}>
          <Card title="Chức năng">
            <Row gutter={[12, 12]}>
              {chucNang.map((c) => (
                <Col xs={24} sm={12} key={c.route}>
                  <Card hoverable size="small" onClick={() => navigate(c.route)}>
                    <Card.Meta avatar={c.icon} title={c.title} description={c.description} />
                  </Card>
                </Col>
              ))}
            </Row>
          </Card>
        </Col>
        <Col xs={24} lg={10}>
          <Card title="Tình trạng dịch vụ">
            <List
              dataSource={data.services}
              renderItem={(s) => (
                <List.Item extra={<StatusTag value={s.status} config={TRANG_THAI_DICH_VU_UI} />}>
                  <List.Item.Meta title={s.title} description={s.detail} />
                </List.Item>
              )}
            />
          </Card>
        </Col>
      </Row>

      {isAdmin && (
        <>
          <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
            {data.stats.map((s) => (
              <Col xs={12} md={8} xl={6} key={s.key}>
                <Card size="small"><Statistic title={s.title} value={s.value ?? '—'} formatter={(v) => formatSo(v)} /></Card>
              </Col>
            ))}
          </Row>
          <Card title="Thu thập và ETL gần nhất" style={{ marginTop: 16 }}>
            <List
              dataSource={data.last_crawl}
              locale={{ emptyText: 'Chưa có lượt thu thập nào' }}
              renderItem={(c) => (
                <List.Item extra={<StatusTag value={c.status} config={TRANG_THAI_CRAWL_UI} />}>
                  <List.Item.Meta title={c.source}
                    description={`${formatThoiGian(c.started_at)} (${formatTuongDoi(c.started_at)}) · ${formatSo(c.items_fetched)} tin, ${formatSo(c.items_new)} mới`} />
                </List.Item>
              )}
            />
            <Typography.Text type="secondary">
              ETL gần nhất: {formatThoiGian(data.last_etl_at)} ({formatTuongDoi(data.last_etl_at)})
            </Typography.Text>
          </Card>
        </>
      )}
    </>
  )
}

export default TongQuan
