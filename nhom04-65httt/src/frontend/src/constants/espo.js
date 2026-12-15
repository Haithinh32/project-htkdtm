// EspoCRM chạy dưới /crm/ cùng địa chỉ với cổng (backend chuyển tiếp), lưu phiên như chính EspoCRM:
// localStorage "espo-user-auth" = base64(tên đăng nhập:token) và cookie auth-token (ảnh, file đính kèm)
export const ESPO_BASE_PATH = '/crm/'
export const ESPO_STORAGE_KEYS = {
  AUTH: 'espo-user-auth',
  ANOTHER_USER: 'espo-user-anotherUser',
}
export const ESPO_AUTH_COOKIE = 'auth-token'
export const ESPO_LOGOUT_PATH = '/crm/api/v1/App/destroyAuthToken'
