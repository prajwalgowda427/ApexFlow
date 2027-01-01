import axios, { type InternalAxiosRequestConfig } from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const TOKEN_KEY = 'apexflow_token'
const REFRESH_KEY = 'apexflow_refresh_token'
const USER_KEY = 'apexflow_user'

export const api = axios.create({
  baseURL: `${API_BASE_URL}`,
  headers: {
    'Content-Type': 'application/json',
  },
})

type RetriableConfig = InternalAxiosRequestConfig & { _retry?: boolean }

let refreshPromise: Promise<string | null> | null = null

function clearStoredAuth() {
  try {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(REFRESH_KEY)
    localStorage.removeItem(USER_KEY)
  } catch {
    // Storage can be unavailable (private mode); nothing else to clear.
  }
}

/**
 * Exchange the stored refresh token for a fresh access token.
 * Concurrent 401 responses share a single in-flight refresh request.
 */
async function refreshAccessToken(): Promise<string | null> {
  const refreshToken = localStorage.getItem(REFRESH_KEY)
  if (!refreshToken) return null
  try {
    const res = await axios.post(`${API_BASE_URL}/auth/refresh`, {
      refresh_token: refreshToken,
    })
    const data = res.data as { access_token?: string; refresh_token?: string } | undefined
    if (!data?.access_token) return null
    localStorage.setItem(TOKEN_KEY, data.access_token)
    if (data.refresh_token) {
      localStorage.setItem(REFRESH_KEY, data.refresh_token)
    }
    return data.access_token
  } catch {
    return null
  }
}

// Request interceptor: attach JWT token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem(TOKEN_KEY)
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error)
)

// Response interceptor: refresh once on 401, otherwise clear the session.
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status !== 401) {
      return Promise.reject(error)
    }

    const config = error.config as RetriableConfig | undefined
    const url = String(config?.url || '')
    const isAuthEndpoint =
      url.startsWith('/auth/login') ||
      url.startsWith('/auth/refresh') ||
      url.startsWith('/auth/logout') ||
      url.startsWith('/auth/password-reset') ||
      url.startsWith('/auth/oauth')

    if (config && !config._retry && !isAuthEndpoint) {
      const storedRefresh = localStorage.getItem(REFRESH_KEY)
      if (storedRefresh) {
        config._retry = true
        if (!refreshPromise) {
          refreshPromise = refreshAccessToken().finally(() => {
            refreshPromise = null
          })
        }
        const newToken = await refreshPromise
        if (newToken) {
          config.headers = config.headers ?? {}
          config.headers.Authorization = `Bearer ${newToken}`
          return api(config)
        }
      }
    }

    clearStoredAuth()
    if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export default api
