import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { api } from '../lib/api'
import type { User } from '../types'

interface AuthContextValue {
  user: User | null
  loading: boolean
  login: (email: string, password: string, expectedPortal?: 'admin' | 'customer') => Promise<User>
  signup: (payload: {
    email: string
    password: string
    full_name: string
    company_name: string
    industry?: string
    city?: string
    state?: string
    phone?: string
  }) => Promise<User>
  logout: () => Promise<void>
  refresh: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  const refresh = useCallback(async () => {
    try {
      const me = await api.me()
      setUser(me)
    } catch {
      setUser(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const login = useCallback(
    async (email: string, password: string, expectedPortal?: 'admin' | 'customer') => {
      const loggedIn = await api.login({ email, password, expected_portal: expectedPortal })
      setUser(loggedIn)
      return loggedIn
    },
    [],
  )

  const signup = useCallback(
    async (payload: {
      email: string
      password: string
      full_name: string
      company_name: string
      industry?: string
      city?: string
      state?: string
      phone?: string
    }) => {
      const created = await api.signup(payload)
      setUser(created)
      return created
    },
    [],
  )

  const logout = useCallback(async () => {
    try {
      await api.logout()
    } finally {
      setUser(null)
    }
  }, [])

  return (
    <AuthContext.Provider value={{ user, loading, login, signup, logout, refresh }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
