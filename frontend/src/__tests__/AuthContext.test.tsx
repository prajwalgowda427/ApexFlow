import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { AuthProvider, useAuth } from '@/context/AuthContext'

vi.mock('@/lib/api', () => ({
  default: {
    post: vi.fn(),
    get: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import api from '@/lib/api'

const TestComponent = () => {
  const { user, login, logout, isLoading } = useAuth()
  if (isLoading) return <div data-testid="loading">Loading...</div>
  if (!user) {
    return (
      <div data-testid="not-logged-in">
        <button data-testid="login-btn" onClick={() => login('token123', { id: 1, email: 'a@b.com', name: 'A', role: 'MEMBER' })}>
          Login
        </button>
      </div>
    )
  }
  return (
    <div data-testid="logged-in">
      <span data-testid="user-name">{user.name}</span>
      <button data-testid="logout-btn" onClick={logout}>Logout</button>
    </div>
  )
}

describe('AuthContext', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.resetAllMocks()
  })

  afterEach(() => {
    localStorage.clear()
  })

  it('starts with no user', () => {
    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )
    expect(screen.getByTestId('login-btn')).toBeInTheDocument()
  })

  it('logs in a user', () => {
    vi.mocked(api.post).mockResolvedValueOnce({ data: { access_token: 'token123' } })
    vi.mocked(api.get).mockResolvedValueOnce({ data: { id: 1, email: 'a@b.com', name: 'A', role: 'MEMBER' } })

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )
    fireEvent.click(screen.getByTestId('login-btn'))
    expect(screen.getByTestId('user-name')).toHaveTextContent('A')
  })

  it('logs out a user', () => {
    vi.mocked(api.post).mockResolvedValueOnce({ data: { access_token: 'token123' } })
    vi.mocked(api.get).mockResolvedValueOnce({ data: { id: 1, email: 'a@b.com', name: 'A', role: 'MEMBER' } })

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )
    fireEvent.click(screen.getByTestId('login-btn'))
    expect(screen.getByTestId('user-name')).toBeInTheDocument()
    fireEvent.click(screen.getByTestId('logout-btn'))
    expect(screen.getByTestId('login-btn')).toBeInTheDocument()
  })
})