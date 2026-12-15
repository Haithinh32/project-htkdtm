export const JOB_NAME = {
  SETUP: 'setup',
  PIPELINE: 'pipeline',
  CRAWL: 'crawl',
  IMPORT_SNAPSHOT: 'import_snapshot',
  ETL: 'etl',
  PUSH_LEADS: 'push_leads',
  SYNC: 'sync',
  RECOMMEND: 'recommend',
  ALERT: 'alert',
  RETENTION: 'retention',
  SUPERSET: 'superset',
  EXPORT_DW: 'export_dw',
  DELETE_REQUEST: 'delete_request',
  PURGE_ALL: 'purge_all',
}

export const NHOM_JOB = {
  SETUP: 'setup',
  DATA: 'data',
  CRM: 'crm',
  PROTECTION: 'protection',
}

export const NHOM_JOB_LIST = [
  { key: NHOM_JOB.SETUP, title: 'Khởi tạo và cấu hình' },
  { key: NHOM_JOB.DATA, title: 'Thu thập và kho dữ liệu' },
  { key: NHOM_JOB.CRM, title: 'CRM, khuyến nghị, cảnh báo' },
  { key: NHOM_JOB.PROTECTION, title: 'Bảo vệ dữ liệu' },
]

export const THAM_SO_JOB = {
  MAX_PAGES: 'max_pages',
  DEMO_PASSWORD: 'demo_password',
}

export const MAX_PAGES_MAC_DINH = 2
export const MAT_KHAU_DEMO_TOI_THIEU = 8
export const XAC_NHAN_XOA_HET = 'XOA-HET'

// Chu kỳ tự cập nhật (ms)
export const POLL_JOB_RUN_MS = 2000
export const POLL_DANH_SACH_MS = 5000
export const POLL_TONG_QUAN_MS = 30000
