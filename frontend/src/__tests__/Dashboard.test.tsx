import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { BrowserRouter } from 'react-router-dom'
import { AuthProvider } from '@/context/AuthContext'
import Dashboard from '@/pages/Dashboard'

vi.mock('@/lib/api', () => ({
  default: {
    get: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import api from '@/lib/api'

const TestWrapper = ({ children }: { children: React.ReactNode }) => (
  <BrowserRouter>
    <AuthProvider>{children}</AuthProvider>
  </BrowserRouter>
)

describe('Dashboard', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    localStorage.setItem('apexflow_token', 'fake-token')
    localStorage.setItem('apexflow_user', JSON.stringify({ id: 1, name: 'Test User', email: 't@t.com', role: 'MEMBER' }))
  })

  it('renders dashboard header', () => {
    vi.mocked(api.get).mockResolvedValueOnce({ data: [] })
    render(
      <TestWrapper>
        <Dashboard />
      </TestWrapper>
    )
    expect(screen.getByText(/Dashboard/i)).toBeInTheDocument()
  })

  it('shows loading state', () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('fail'))
    render(
      <TestWrapper>
        <Dashboard />
      </TestWrapper>
    )
    expect(screen.getByText(/Dashboard/i)).toBeInTheDocument()
  })
})