import { Tag } from 'antd'

// Tag trạng thái dùng bảng cấu hình màu/nhãn trong constants/trangThai.js
const StatusTag = ({ value, config }) => {
  const ui = config[value] || { color: 'default', text: value }
  return <Tag color={ui.color}>{ui.text}</Tag>
}

export default StatusTag
