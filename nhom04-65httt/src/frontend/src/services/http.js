// Gọi API backend: cookie phiên gửi kèm tự động, lỗi trả về dạng { detail, code }
export class ApiError extends Error {
  constructor(status, detail, code) {
    super(detail)
    this.status = status
    this.code = code
  }
}

const request = async (method, url, { body, params } = {}) => {
  const query = params ? `?${new URLSearchParams(Object.entries(params).filter(([, v]) => v != null))}` : ''
  const response = await fetch(url + query, {
    method,
    credentials: 'same-origin',
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(response.status, data?.detail || `Lỗi HTTP ${response.status}`, data?.code)
  }
  return data
}

export const http = {
  get: (url, params) => request('GET', url, { params }),
  post: (url, body) => request('POST', url, { body: body ?? {} }),
  put: (url, body) => request('PUT', url, { body }),
}
