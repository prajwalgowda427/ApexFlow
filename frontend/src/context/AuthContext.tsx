import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import api from '@/lib/api'

export type User = {
  id: number
  email: string
  name: string | null
  image?: string | null
  role: string
  is_active?: boolean
  is_verified?: boolean
  created_at?: string
}

type AuthContextType = {
  user: User | null
  token: string | null
  login: (token: string, user: User, refreshToken?: string | null) => void
  logout: () => void
  updateUser: (patch: Partial<User>) => void
  isLoading: boolean
}

const TOKEN_KEY = 'apexflow_token'
const REFRESH_KEY = 'apexflow_refresh_token'
const USER_KEY = 'apexflow_user'

const AuthContext = createContext<AuthContextType | undefined>(undefined)

/** Used when a component is rendered in isolation (e.g. unit tests). */
const fallbackAuth: AuthContextType = {
  user: null,
  token: null,
  login: () => {},
  logout: () => {},
  updateUser: () => {},
  isLoading: false,
}

function readStoredUser(): User | null {
  try {
    const stored = localStorage.getItem(USER_KEY)
    return stored ? (JSON.parse(stored) as User) : null
  } catch {
    return null
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(() => readStoredUser())
  const [token, setToken] = useState<string | null>(() => {
    try {
      return localStorage.getItem(TOKEN_KEY)
    } catch {
      return null
    }
  })
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    // localStorage is synchronous, but keep the same async contract for callers.
    setIsLoading(false)
  }, [])

  const login = useCallback((tokenValue: string, userData: User, refreshToken?: string | null) => {
    localStorage.setItem(TOKEN_KEY, tokenValue)
    localStorage.setItem(USER_KEY, JSON.stringify(userData))
    if (refreshToken) {
      localStorage.setItem(REFRESH_KEY, refreshToken)
    } else {
      localStorage.removeItem(REFRESH_KEY)
    }
    setToken(tokenValue)
    setUser(userData)
  }, [])

  const logout = useCallback(() => {
    const refreshToken = localStorage.getItem(REFRESH_KEY)
    if (refreshToken) {
      // Best-effort server-side revocation; local logout must still succeed offline.
      Promise.resolve(api.post('/auth/logout', { refresh_token: refreshToken })).catch(() => {})
    }
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(REFRESH_KEY)
    localStorage.removeItem(USER_KEY)
    setToken(null)
    setUser(null)
    window.location.href = '/login'
  }, [])

  const updateUser = useCallback((patch: Partial<User>) => {
    setUser((current) => {
      if (!current) return current
      const next = { ...current, ...patch }
      localStorage.setItem(USER_KEY, JSON.stringify(next))
      return next
    })
  }, [])

  const value = useMemo(
    () => ({ user, token, login, logout, updateUser, isLoading }),
    [user, token, login, logout, updateUser, isLoading],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => {
  const context = useContext(AuthContext)
  return context ?? fallbackAuth
}
