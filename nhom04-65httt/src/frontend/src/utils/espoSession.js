import { ESPO_AUTH_COOKIE, ESPO_LOGOUT_PATH, ESPO_STORAGE_KEYS } from '@/constants'

const COOKIE_DAYS = 1
const MS_PER_DAY = 864e5

const encodeAuth = (userName, token) => btoa(String.fromCharCode(...new TextEncoder().encode(`${userName}:${token}`)))

// Ghi phiên EspoCRM để trang CRM nhúng trong cổng mở ra là đã đăng nhập
export const saveEspoSession = (espoAuth) => {
  if (!espoAuth) return
  localStorage.setItem(ESPO_STORAGE_KEYS.AUTH, encodeAuth(espoAuth.user_name, espoAuth.token))
  localStorage.removeItem(ESPO_STORAGE_KEYS.ANOTHER_USER)
  const expires = new Date(Date.now() + COOKIE_DAYS * MS_PER_DAY).toUTCString()
  document.cookie = `${ESPO_AUTH_COOKIE}=${espoAuth.token}; SameSite=Lax; expires=${expires}; path=/`
}

// Hủy token phía EspoCRM rồi xóa phiên trên trình duyệt
export const clearEspoSession = async () => {
  const auth = localStorage.getItem(ESPO_STORAGE_KEYS.AUTH)
  if (auth) {
    const token = atob(auth).split(':').slice(1).join(':')
    await fetch(ESPO_LOGOUT_PATH, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Espo-Authorization': auth },
      body: JSON.stringify({ token }),
    }).catch(() => null)
  }
  localStorage.removeItem(ESPO_STORAGE_KEYS.AUTH)
  localStorage.removeItem(ESPO_STORAGE_KEYS.ANOTHER_USER)
  document.cookie = `${ESPO_AUTH_COOKIE}=; SameSite=Lax; expires=Thu, 01 Jan 1970 00:00:01 GMT; path=/`
}
