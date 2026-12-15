export const ROUTES = {
  LOGIN: '/dang-nhap',
  OVERVIEW: '/',
  CRM: '/quan-ly-lead',
  BI: '/bao-cao',
  AI: '/phan-tich-ai',
  OPERATIONS: '/van-hanh',
  DATA: '/du-lieu',
  PROTECTION: '/bao-ve-du-lieu',
  SCHEDULE: '/lich-chay',
}

// Trang nhúng ứng dụng khác chiếm toàn bộ vùng nội dung (không có lề)
export const FULL_BLEED_ROUTES = [ROUTES.CRM, ROUTES.BI]
