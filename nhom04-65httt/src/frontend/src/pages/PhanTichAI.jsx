import { useState } from 'react'
import {
  Alert, Button, Card, Col, Descriptions, Form, Input, InputNumber, List, Progress, Row, Select, Switch, Tag,
  Typography,
} from 'antd'
import { ExperimentOutlined, UserOutlined } from '@ant-design/icons'

import { API_ENDPOINTS } from '@/config/api'
import { LOAI_HINH_LABEL, MAX_MAU_TIN, NGUON_TIN, NGUON_TIN_OPTIONS, NHOM_NGUOI_DANG_UI } from '@/constants'
import { http } from '@/services/http'
import { formatSo } from '@/utils/format'

const EMPTY = '—'
const SCORE_GOOD = 70
const SCORE_MID = 40

const scoreColor = (score) => {
  if (score >= SCORE_GOOD) return '#1f6f5c'
  if (score >= SCORE_MID) return '#d48806'
  return '#cf1322'
}

const BocTachTin = () => {
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [isLoading, setIsLoading] = useState(false)

  const handleSubmit = async (values) => {
    setIsLoading(true)
    setError(null)
    try {
      setResult(await http.post(API_ENDPOINTS.AI.EXTRACT, values))
    } catch (err) {
      setResult(null)
      setError(err.message)
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <Card title={<><ExperimentOutlined /> Bóc tách tin đăng</>}>
      <Typography.Paragraph type="secondary">
        Dán một tin cho thuê, AI tách giá, diện tích, loại hình, số phòng ngủ (giống bước ETL làm với mọi tin thu thập).
      </Typography.Paragraph>
      <Form layout="vertical" initialValues={{ source: NGUON_TIN.CHOTOT }} onFinish={handleSubmit}>
        <Form.Item name="source" label="Nguồn tin"><Select options={NGUON_TIN_OPTIONS} /></Form.Item>
        <Form.Item name="title" label="Tiêu đề"><Input maxLength={2000} placeholder="Cho thuê phòng trọ 25m2 ..." /></Form.Item>
        <Form.Item name="text" label="Nội dung tin" rules={[{ required: true, message: 'Nhập nội dung tin' }]}>
          <Input.TextArea rows={6} maxLength={20000} showCount placeholder="Số điện thoại trong tin sẽ được che trước khi phân tích" />
        </Form.Item>
        <Button type="primary" htmlType="submit" loading={isLoading}>Phân tích</Button>
      </Form>
      {error && <Alert type="error" showIcon title={error} style={{ marginTop: 16 }} />}
      {result && (
        <Descriptions bordered size="small" column={1} style={{ marginTop: 16 }}>
          <Descriptions.Item label="Giá thuê">{result.price_vnd ? `${formatSo(result.price_vnd)} đ/tháng` : EMPTY}</Descriptions.Item>
          <Descriptions.Item label="Diện tích">{result.area_m2 ? `${result.area_m2} m²` : EMPTY}</Descriptions.Item>
          <Descriptions.Item label="Loại hình">{LOAI_HINH_LABEL[result.property_type] ?? EMPTY}</Descriptions.Item>
          <Descriptions.Item label="Phòng ngủ">{result.bedrooms ?? EMPTY}</Descriptions.Item>
        </Descriptions>
      )}
    </Card>
  )
}

const ChamOwnerScore = () => {
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [isLoading, setIsLoading] = useState(false)

  const handleSubmit = async ({ texts, ...values }) => {
    setIsLoading(true)
    setError(null)
    try {
      const lines = (texts ?? '').split('\n').map((t) => t.trim()).filter(Boolean).slice(0, MAX_MAU_TIN)
      setResult(await http.post(API_ENDPOINTS.AI.SCORE, { ...values, texts: lines }))
    } catch (err) {
      setResult(null)
      setError(err.message)
    } finally {
      setIsLoading(false)
    }
  }

  const group = result?.predicted_group ? NHOM_NGUOI_DANG_UI[result.predicted_group] : null

  return (
    <Card title={<><UserOutlined /> Chấm Owner Score người đăng</>}>
      <Typography.Paragraph type="secondary">
        Nhập thông tin một người đăng, mô hình đoán chính chủ hay môi giới và chấm điểm 0–100 kèm lý do.
      </Typography.Paragraph>
      <Form layout="vertical" initialValues={{ source: NGUON_TIN.CHOTOT, is_company_ad: false }} onFinish={handleSubmit}>
        <Row gutter={12}>
          <Col span={12}><Form.Item name="source" label="Nguồn tin"><Select options={NGUON_TIN_OPTIONS} /></Form.Item></Col>
          <Col span={12}><Form.Item name="n_listings" label="Số tin đã đăng"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item></Col>
          <Col span={12}><Form.Item name="n_locations" label="Số khu vực khác nhau"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item></Col>
          <Col span={12}><Form.Item name="n_property_types" label="Số loại hình khác nhau"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item></Col>
          <Col span={12}><Form.Item name="source_active_ads" label="Tin đang hiển thị trên nguồn"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item></Col>
          <Col span={12}><Form.Item name="is_company_ad" label="Tài khoản doanh nghiệp" valuePropName="checked"><Switch /></Form.Item></Col>
        </Row>
        <Form.Item name="texts" label={`Mẫu tiêu đề / nội dung tin (mỗi dòng một tin, tối đa ${MAX_MAU_TIN})`}>
          <Input.TextArea rows={4} placeholder="Chính chủ cho thuê phòng, miễn trung gian" />
        </Form.Item>
        <Button type="primary" htmlType="submit" loading={isLoading}>Chấm điểm</Button>
      </Form>
      {error && <Alert type="error" showIcon title={error} style={{ marginTop: 16 }} />}
      {result && (
        <div className="ai-result" style={{ marginTop: 16 }}>
          {group ? (
            <Row gutter={16} align="middle">
              <Col>
                <Progress type="circle" size={84} percent={Math.round(result.owner_score)}
                  strokeColor={scoreColor(result.owner_score)} format={(p) => p} />
              </Col>
              <Col><Tag color={group.color} style={{ fontSize: 14, padding: '2px 10px' }}>{group.label}</Tag></Col>
            </Row>
          ) : (
            <Alert type="info" showIcon title="Mô hình chưa đủ căn cứ để kết luận (bỏ qua, không tạo lead)" />
          )}
          <List size="small" header="Lý do" dataSource={result.reasons} renderItem={(r) => <List.Item>{r}</List.Item>} />
          <Typography.Text type="secondary">Mô hình: {result.model_name} v{result.model_version}</Typography.Text>
        </div>
      )}
    </Card>
  )
}

const PhanTichAI = () => (
  <>
    <Typography.Title level={3} className="page-title">Phân tích AI</Typography.Title>
    <div className="page-sub">Thử trực tiếp hai mô hình AI của hệ thống (phase 4) trên dữ liệu bạn nhập.</div>
    <Row gutter={[16, 16]}>
      <Col xs={24} xl={12}><BocTachTin /></Col>
      <Col xs={24} xl={12}><ChamOwnerScore /></Col>
    </Row>
  </>
)

export default PhanTichAI
