import { Navigate, Route, Routes } from 'react-router-dom'
import { Spin } from 'antd'

import { ROUTES } from '@/constants'
import { useAuth } from '@/context/AuthContext'
import AppLayout from '@/components/AppLayout'
import DangNhap from '@/pages/DangNhap'
import TongQuan from '@/pages/TongQuan'
import QuanLyLead from '@/pages/QuanLyLead'
import BaoCao from '@/pages/BaoCao'
import PhanTichAI from '@/pages/PhanTichAI'
import VanHanh from '@/pages/VanHanh'
import DuLieu from '@/pages/DuLieu'
import BaoVeDuLieu from '@/pages/BaoVeDuLieu'
import LichChay from '@/pages/LichChay'

const AdminOnly = ({ children }) => {
  const { isAdmin } = useAuth()
  return isAdmin ? children : <Navigate to={ROUTES.OVERVIEW} replace />
}

const App = () => {
  const { user, isLoading } = useAuth()

  if (isLoading) return <Spin fullscreen />
  if (!user) {
    return (
      <Routes>
        <Route path={ROUTES.LOGIN} element={<DangNhap />} />
        <Route path="*" element={<Navigate to={ROUTES.LOGIN} replace />} />
      </Routes>
    )
  }

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path={ROUTES.OVERVIEW} element={<TongQuan />} />
        <Route path={ROUTES.CRM} element={<QuanLyLead />} />
        <Route path={ROUTES.BI} element={<BaoCao />} />
        <Route path={ROUTES.AI} element={<PhanTichAI />} />
        <Route path={ROUTES.OPERATIONS} element={<AdminOnly><VanHanh /></AdminOnly>} />
        <Route path={ROUTES.DATA} element={<AdminOnly><DuLieu /></AdminOnly>} />
        <Route path={ROUTES.PROTECTION} element={<AdminOnly><BaoVeDuLieu /></AdminOnly>} />
        <Route path={ROUTES.SCHEDULE} element={<AdminOnly><LichChay /></AdminOnly>} />
      </Route>
      <Route path="*" element={<Navigate to={ROUTES.OVERVIEW} replace />} />
    </Routes>
  )
}

export default App
