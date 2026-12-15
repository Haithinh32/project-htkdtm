// Trạng thái lần chạy job (ops.job_run.status)
export const TRANG_THAI_JOB = {
  RUNNING: 'running',
  SUCCESS: 'success',
  FAILED: 'failed',
  CANCELLED: 'cancelled',
}

export const TRANG_THAI_JOB_UI = {
  [TRANG_THAI_JOB.RUNNING]: { color: 'processing', text: 'Đang chạy' },
  [TRANG_THAI_JOB.SUCCESS]: { color: 'success', text: 'Thành công' },
  [TRANG_THAI_JOB.FAILED]: { color: 'error', text: 'Lỗi' },
  [TRANG_THAI_JOB.CANCELLED]: { color: 'default', text: 'Đã hủy' },
}

// Trạng thái lượt thu thập (ops.crawl_run.status)
export const TRANG_THAI_CRAWL = {
  RUNNING: 'running',
  SUCCESS: 'success',
  BLOCKED: 'blocked',
  FAILED: 'failed',
}

export const TRANG_THAI_CRAWL_UI = {
  [TRANG_THAI_CRAWL.RUNNING]: { color: 'processing', text: 'Đang chạy' },
  [TRANG_THAI_CRAWL.SUCCESS]: { color: 'success', text: 'Thành công' },
  [TRANG_THAI_CRAWL.BLOCKED]: { color: 'warning', text: 'Bị chặn' },
  [TRANG_THAI_CRAWL.FAILED]: { color: 'error', text: 'Lỗi' },
}

// Tình trạng dịch vụ trên trang tổng quan
export const TRANG_THAI_DICH_VU = {
  UP: 'up',
  DOWN: 'down',
  NOT_CONFIGURED: 'not_configured',
}

export const TRANG_THAI_DICH_VU_UI = {
  [TRANG_THAI_DICH_VU.UP]: { color: 'success', text: 'Hoạt động' },
  [TRANG_THAI_DICH_VU.DOWN]: { color: 'error', text: 'Không truy cập được' },
  [TRANG_THAI_DICH_VU.NOT_CONFIGURED]: { color: 'default', text: 'Chưa cấu hình' },
}
