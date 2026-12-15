import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Avatar, Button, Layout, Menu, Space, Tag, Typography } from 'antd'
import {
  BarChartOutlined, CalendarOutlined, DashboardOutlined, DatabaseOutlined, ExperimentOutlined, LogoutOutlined,
  PlayCircleOutlined, SafetyCertificateOutlined, TeamOutlined,
} from '@ant-design/icons'

import { FULL_BLEED_ROUTES, ROUTES, VAI_TRO_LABEL } from '@/constants'
import { useAuth } from '@/context/AuthContext'

const MENU_CHUNG = [
  { key: ROUTES.OVERVIEW, icon: <DashboardOutlined />, label: 'Tổng quan' },
  { key: ROUTES.CRM, icon: <TeamOutlined />, label: 'Quản lý lead (CRM)' },
  { key: ROUTES.BI, icon: <BarChartOutlined />, label: 'Báo cáo' },
  { key: ROUTES.AI, icon: <ExperimentOutlined />, label: 'Phân tích AI' },
]
const MENU_QUAN_TRI = {
  type: 'group',
  key: 'quan-tri',
  label: 'Quản trị hệ thống',
  children: [
    { key: ROUTES.OPERATIONS, icon: <PlayCircleOutlined />, label: 'Vận hành' },
    { key: ROUTES.DATA, icon: <DatabaseOutlined />, label: 'Dữ liệu thu thập' },
    { key: ROUTES.PROTECTION, icon: <SafetyCertificateOutlined />, label: 'Bảo vệ dữ liệu' },
    { key: ROUTES.SCHEDULE, icon: <CalendarOutlined />, label: 'Lịch chạy tự động' },
  ],
}
const HEADER_HEIGHT = 64

const AppLayout = () => {
  const { user, isAdmin, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const isFullBleed = FULL_BLEED_ROUTES.includes(location.pathname)

  const handleLogout = async () => {
    await logout()
    navigate('/')
  }

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Layout.Sider breakpoint="lg" collapsedWidth={0} width={232} style={{ background: '#16332b' }}>
        <div className="app-logo">
          HTKDTM · Nhóm 4
          <small>CRM chủ nhà cho thuê</small>
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[location.pathname]}
          items={isAdmin ? [...MENU_CHUNG, MENU_QUAN_TRI] : MENU_CHUNG}
          onClick={({ key }) => navigate(key)}
          style={{ background: 'transparent' }}
        />
      </Layout.Sider>
      <Layout>
        <Layout.Header style={{ background: '#fff', height: HEADER_HEIGHT, padding: '0 24px', display: 'flex',
          justifyContent: 'flex-end', borderBottom: '1px solid #eef0ef' }}>
          <Space>
            <Avatar style={{ background: '#1f6f5c' }}>{user.name.charAt(0)}</Avatar>
            <Typography.Text strong>{user.name}</Typography.Text>
            <Tag>{VAI_TRO_LABEL[user.role]}</Tag>
            <Button icon={<LogoutOutlined />} onClick={handleLogout}>Đăng xuất</Button>
          </Space>
        </Layout.Header>
        <Layout.Content style={{ padding: isFullBleed ? 0 : 24 }}>
          <Outlet />
        </Layout.Content>
      </Layout>
    </Layout>
  )
}

export default AppLayout
