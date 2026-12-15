import dayjs from 'dayjs'

export const formatThoiGian = (value) => (value ? dayjs(value).format('DD/MM/YYYY HH:mm') : '—')

export const formatTuongDoi = (value) => (value ? dayjs(value).fromNow() : '—')

export const formatThoiLuong = (start, end) => {
  if (!start) return '—'
  const seconds = Math.max(0, dayjs(end || undefined).diff(dayjs(start), 'second'))
  if (seconds < 60) return `${seconds} giây`
  const minutes = Math.floor(seconds / 60)
  return minutes < 60 ? `${minutes} phút ${seconds % 60} giây` : `${Math.floor(minutes / 60)} giờ ${minutes % 60} phút`
}

export const formatSo = (value) => (value == null ? '—' : value.toLocaleString('vi-VN'))

export const formatPhanTram = (value) => (value == null ? '—' : `${(Number(value) * 100).toFixed(1)}%`)
