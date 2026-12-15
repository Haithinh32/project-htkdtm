import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'

import { API_ENDPOINTS } from '@/config/api'
import { VAI_TRO } from '@/constants'
import { http } from '@/services/http'
import { clearEspoSession, saveEspoSession } from '@/utils/espoSession'

const AuthContext = createContext(null)

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    http.get(API_ENDPOINTS.AUTH.ME)
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setIsLoading(false))
  }, [])

  const login = useCallback(async (username, password) => {
    const { espo_auth: espoAuth, ...me } = await http.post(API_ENDPOINTS.AUTH.LOGIN, { username, password })
    if (espoAuth) saveEspoSession(espoAuth)
    else await clearEspoSession()
    setUser(me)
    return me
  }, [])

  const logout = useCallback(async () => {
    await clearEspoSession()
    await http.post(API_ENDPOINTS.AUTH.LOGOUT)
    setUser(null)
  }, [])

  const value = useMemo(() => ({
    user,
    isLoading,
    isAdmin: user?.role === VAI_TRO.ADMIN,
    isLeader: user?.role === VAI_TRO.LEADER,
    login,
    logout,
  }), [user, isLoading, login, logout])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
