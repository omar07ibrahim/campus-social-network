/** Signed-in user state, shared by the whole app. */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'

import { ApiError, api, getToken, setToken, setUnauthorizedHandler } from '../api/client'
import type { Me, TokenResponse } from '../api/types'
import { realtime } from '../realtime/socket'

interface AuthState {
  user: Me | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (email: string, displayName: string, password: string) => Promise<void>
  logout: () => void
  /** Reload the profile after joining/leaving groups or role changes. */
  refresh: () => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null)
  const [loading, setLoading] = useState(() => getToken() !== null)

  const logout = useCallback(() => {
    setToken(null)
    realtime.disconnect()
    setUser(null)
  }, [])

  const startSession = useCallback((res: TokenResponse) => {
    setToken(res.access_token)
    realtime.connect(res.access_token)
    setUser(res.user)
  }, [])

  const refresh = useCallback(async () => {
    setUser(await api<Me>('/me'))
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(logout)
    const token = getToken()
    if (!token) return
    let timer: number | undefined
    // Restore the session after a page reload. Only a real 401 signs the user out; if the
    // server is unreachable (e.g. restarting) keep the token and try again.
    const restore = () =>
      api<Me>('/me')
        .then((me) => {
          realtime.connect(token)
          setUser(me)
          setLoading(false)
        })
        .catch((err) => {
          if (err instanceof ApiError && err.status === 401) {
            logout()
            setLoading(false)
          } else timer = window.setTimeout(restore, 3000)
        })
    restore()
    return () => window.clearTimeout(timer)
  }, [logout])

  const value = useMemo<AuthState>(
    () => ({
      user,
      loading,
      logout,
      refresh,
      login: async (email, password) =>
        startSession(
          await api<TokenResponse>('/auth/login', { method: 'POST', body: { email, password } }),
        ),
      register: async (email, displayName, password) =>
        startSession(
          await api<TokenResponse>('/auth/register', {
            method: 'POST',
            body: { email, display_name: displayName, password },
          }),
        ),
    }),
    [user, loading, logout, refresh, startSession],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}

/** True if the signed-in user is an officer of the group. */
// eslint-disable-next-line react-refresh/only-export-components
export function isOfficer(user: Me | null, groupId: number | null | undefined): boolean {
  return !!user && user.memberships.some((m) => m.group_id === groupId && m.role === 'officer')
}
