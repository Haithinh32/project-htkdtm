import { useState } from 'react'
import { Alert, Form, Input, InputNumber, Modal, Typography } from 'antd'

import { MAT_KHAU_DEMO_TOI_THIEU, MAX_PAGES_MAC_DINH, THAM_SO_JOB } from '@/constants'

// Hộp xác nhận chạy job, có ô nhập tham số nếu job cần
const RunJobDialog = ({ job, onSubmit, onClose }) => {
  const [form] = Form.useForm()
  const [isSubmitting, setIsSubmitting] = useState(false)
  const needsPages = job.params.includes(THAM_SO_JOB.MAX_PAGES)
  const needsPassword = job.params.includes(THAM_SO_JOB.DEMO_PASSWORD)

  const handleOk = async () => {
    const values = await form.validateFields()
    setIsSubmitting(true)
    try {
      await onSubmit(job, values)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Modal open title={`Chạy: ${job.title}`} okText="Chạy" cancelText="Thôi" onOk={handleOk} onCancel={onClose}
      confirmLoading={isSubmitting}>
      <Typography.Paragraph>{job.description}</Typography.Paragraph>
      <ol style={{ paddingLeft: 20 }}>
        {job.steps.map((s) => <li key={s.title}>{s.title}</li>)}
      </ol>
      <Form form={form} layout="vertical" initialValues={{ [THAM_SO_JOB.MAX_PAGES]: MAX_PAGES_MAC_DINH }}>
        {needsPages && (
          <Form.Item name={THAM_SO_JOB.MAX_PAGES} label="Số trang danh sách mỗi nguồn" extra="Mỗi trang ~20 tin; có giãn cách giữa các request">
            <InputNumber min={1} max={20} />
          </Form.Item>
        )}
        {needsPassword && (
          <>
            <Alert type="info" showIcon style={{ marginBottom: 12 }}
              title="Mật khẩu cho các tài khoản demo moigioi1..4, truongnhom1, quantri1 (đặt cho cả tài khoản đã có). Để trống thì dùng ESPO_DEMO_PASSWORD trong .env; .env cũng trống thì chỉ tài khoản mới tạo nhận mật khẩu ngẫu nhiên, không hiện ra, nên hãy nhập ở đây. Mật khẩu không được ghi vào log." />
            <Form.Item name={THAM_SO_JOB.DEMO_PASSWORD} label="Mật khẩu tài khoản demo"
              rules={[{ min: MAT_KHAU_DEMO_TOI_THIEU, message: `Tối thiểu ${MAT_KHAU_DEMO_TOI_THIEU} ký tự` }]}>
              <Input.Password autoComplete="new-password" />
            </Form.Item>
          </>
        )}
      </Form>
    </Modal>
  )
}

export default RunJobDialog
