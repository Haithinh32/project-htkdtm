import { useState } from 'react'
import { Spin } from 'antd'

import { ESPO_BASE_PATH } from '@/constants'

// EspoCRM nhúng ngay trong cổng (cùng địa chỉ, đã đăng nhập sẵn bằng tài khoản vừa vào cổng)
const QuanLyLead = () => {
  const [isLoading, setIsLoading] = useState(true)

  return (
    <div className="embed-wrap">
      {isLoading && <Spin size="large" className="embed-spin" />}
      <iframe
        title="EspoCRM - quản lý lead"
        src={ESPO_BASE_PATH}
        className="embed-frame"
        onLoad={() => setIsLoading(false)}
      />
    </div>
  )
}

export default QuanLyLead
