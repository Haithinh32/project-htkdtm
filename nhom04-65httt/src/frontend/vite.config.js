import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath, URL } from 'node:url'

// npm run dev: giao diện ở http://localhost:5173, gọi API và CRM (/crm) qua backend `python -m admin` (cổng 8090)
const ADMIN_API_URL = process.env.ADMIN_API_URL || 'http://127.0.0.1:8090'

export default defineConfig({
  plugins: [react()],
  build: { chunkSizeWarningLimit: 1600 },  // công cụ nội bộ, một file JS là đủ
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    proxy: { '/api': ADMIN_API_URL, '/crm': ADMIN_API_URL },
  },
})
