import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { App as AntApp, ConfigProvider } from 'antd'
import viVN from 'antd/locale/vi_VN'
import dayjs from 'dayjs'
import 'dayjs/locale/vi'
import relativeTime from 'dayjs/plugin/relativeTime'

import { AuthProvider } from '@/context/AuthContext'
import App from '@/App'
import '@/styles.css'

dayjs.locale('vi')
dayjs.extend(relativeTime)

const THEME = {
  token: {
    colorPrimary: '#1f6f5c',
    borderRadius: 8,
    fontFamily: "'Be Vietnam Pro', 'Segoe UI', Roboto, sans-serif",
  },
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ConfigProvider locale={viVN} theme={THEME}>
      <AntApp>
        <BrowserRouter>
          <AuthProvider>
            <App />
          </AuthProvider>
        </BrowserRouter>
      </AntApp>
    </ConfigProvider>
  </StrictMode>,
)
