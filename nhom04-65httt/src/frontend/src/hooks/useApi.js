import { useCallback, useEffect, useRef, useState } from 'react'

// Tải dữ liệu từ API; truyền pollMs để tự cập nhật định kỳ (vd khi job đang chạy)
export const useApi = (fetcher, { pollMs = null, deps = [] } = {}) => {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const fetcherRef = useRef(fetcher)
  const depsKey = JSON.stringify(deps)

  useEffect(() => {
    fetcherRef.current = fetcher
  })

  const reload = useCallback(async () => {
    try {
      setData(await fetcherRef.current())
      setError(null)
    } catch (err) {
      setError(err)
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    setIsLoading(true)
    reload()
  }, [reload, depsKey])

  useEffect(() => {
    if (!pollMs) return undefined
    const timer = setInterval(reload, pollMs)
    return () => clearInterval(timer)
  }, [pollMs, reload])

  return { data, error, isLoading, reload }
}
