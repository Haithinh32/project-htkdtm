import { useEffect, useRef, useState } from 'react'
import { Alert, Segmented, Skeleton, Spin } from 'antd'
import { embedDashboard } from '@superset-ui/embedded-sdk'

import { API_ENDPOINTS } from '@/config/api'
import { useApi } from '@/hooks/useApi'
import { http } from '@/services/http'

const DASHBOARD_UI = { hideTitle: true, hideChartControls: false, filters: { expanded: true, visible: true } }

// 4 dashboard Superset hiện ngay trong cổng bằng guest token (không cần tài khoản Superset riêng)
const BaoCao = () => {
  const mountRef = useRef(null)
  const { data, error } = useApi(() => http.get(API_ENDPOINTS.BI.DASHBOARDS))
  const [slug, setSlug] = useState(null)
  const [embedError, setEmbedError] = useState(null)
  const [isEmbedding, setIsEmbedding] = useState(false)

  const ready = data?.items.filter((d) => d.embedded_id) ?? []
  const current = ready.find((d) => d.slug === slug) ?? ready[0]

  useEffect(() => {
    if (!current || !mountRef.current) return undefined
    let cancelled = false
    let embedded = null
    setEmbedError(null)
    setIsEmbedding(true)
    embedDashboard({
      id: current.embedded_id,
      supersetDomain: data.superset_domain,
      mountPoint: mountRef.current,
      fetchGuestToken: () => http.post(API_ENDPOINTS.BI.GUEST_TOKEN, { embedded_id: current.embedded_id })
        .then((res) => res.token),
      dashboardUiConfig: DASHBOARD_UI,
    })
      .then((result) => {
        embedded = result
        if (cancelled) result.unmount()
      })
      .catch((err) => !cancelled && setEmbedError(err.message))
      .finally(() => !cancelled && setIsEmbedding(false))
    return () => {
      cancelled = true
      embedded?.unmount()
    }
  }, [current, data?.superset_domain])

  if (error) return <div className="embed-pad"><Alert type="error" showIcon title={error.message} /></div>
  if (!data) return <div className="embed-pad"><Skeleton active /></div>
  if (!ready.length) {
    return (
      <div className="embed-pad">
        <Alert type="warning" showIcon title="Chưa có dashboard"
          description="Dashboard được tạo ở bước Khởi tạo hệ thống (trang Vận hành, quản trị viên chạy một lần)." />
      </div>
    )
  }

  return (
    <div className="embed-wrap embed-column">
      <div className="bi-toolbar">
        <Segmented
          value={current.slug}
          onChange={setSlug}
          options={ready.map((d) => ({ value: d.slug, label: d.title }))}
        />
      </div>
      {embedError && <Alert type="error" showIcon title={`Không mở được dashboard: ${embedError}`} />}
      {isEmbedding && <Spin size="large" className="embed-spin" />}
      <div ref={mountRef} className="bi-mount" />
    </div>
  )
}

export default BaoCao
