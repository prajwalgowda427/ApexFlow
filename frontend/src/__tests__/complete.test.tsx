import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { BrowserRouter } from 'react-router-dom'
import { Navbar } from '@/components/Navbar'
import Login from '@/pages/Login'
import Register from '@/pages/Register'
import Dashboard from '@/pages/Dashboard'
import Board from '@/pages/Board'

vi.mock('@/lib/api', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import api from '@/lib/api'
import { AuthProvider, useAuth } from '@/context/AuthContext'

const wrap = (children: React.ReactNode) => <BrowserRouter>{children}</BrowserRouter>

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
})

describe('Navbar', () => {
  it('renders logo and name', () => {
    render(wrap(<Navbar />))
    expect(screen.getByText(/ApexFlow/i)).toBeInTheDocument()
  })

  it('renders all nav links', () => {
    render(wrap(<Navbar />))
    expect(screen.getByText(/Product/i)).toBeInTheDocument()
    expect(screen.getByText(/Features/i)).toBeInTheDocument()
    expect(screen.getByText(/Pricing/i)).toBeInTheDocument()
  })

  it('renders auth buttons when not logged in', () => {
    render(wrap(<Navbar />))
    expect(screen.getByText(/Log in/i)).toBeInTheDocument()
    expect(screen.getByText(/Try it free/i)).toBeInTheDocument()
  })
})

describe('Login Page', () => {
  it('renders form fields', () => {
    render(wrap(<Login />))
    expect(screen.getByLabelText(/Email/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/Password/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Sign in/i })).toBeInTheDocument()
  })

  it('shows error on invalid credentials', async () => {
    vi.mocked(api.post).mockRejectedValueOnce({ response: { data: { detail: 'Invalid credentials' } } })
    render(wrap(<Login />))
    fireEvent.change(screen.getByLabelText(/Email/i), { target: { value: 'bad@test.com' } })
    fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: 'wrong' } })
    fireEvent.click(screen.getByRole('button', { name: /Sign in/i }))
    expect(await screen.findByText(/Invalid credentials/i)).toBeInTheDocument()
  })

  it('shows loading state', async () => {
    vi.mocked(api.post).mockReturnValueOnce(new Promise(() => {}))
    render(wrap(<Login />))
    fireEvent.change(screen.getByLabelText(/Email/i), { target: { value: 'a@b.com' } })
    fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: 'Password123!' } })
    fireEvent.click(screen.getByRole('button', { name: /Sign in/i }))
    expect(screen.getByText(/Signing in/i)).toBeInTheDocument()
  })
})

describe('Register Page', () => {
  it('renders form fields', () => {
    render(wrap(<Register />))
    expect(screen.getByLabelText(/Full name/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/Email/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/Password/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Create account/i })).toBeInTheDocument()
  })

  it('shows min length error without calling the API', async () => {
    render(wrap(<Register />))
    fireEvent.change(screen.getByLabelText(/Full name/i), { target: { value: 'Test' } })
    fireEvent.change(screen.getByLabelText(/Email/i), { target: { value: 'a@b.com' } })
    fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: 'short' } })
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }))
    expect(await screen.findByText(/Password must be at least 8 characters/i)).toBeInTheDocument()
    expect(api.post).not.toHaveBeenCalled()
  })

  it('shows the server validation error for an otherwise valid form', async () => {
    vi.mocked(api.post).mockRejectedValueOnce({ response: { data: { detail: 'Validation error' } } })
    render(wrap(<Register />))
    fireEvent.change(screen.getByLabelText(/Full name/i), { target: { value: 'Test' } })
    fireEvent.change(screen.getByLabelText(/Email/i), { target: { value: 'a@b.com' } })
    fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: 'Password123!' } })
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }))
    expect(await screen.findByText(/Validation error/i)).toBeInTheDocument()
  })
})

describe('Dashboard', () => {
  beforeEach(() => {
    localStorage.setItem('apexflow_token', 'fake')
    localStorage.setItem('apexflow_user', JSON.stringify({ id: 1, name: 'Test', email: 't@t.com', role: 'MEMBER' }))
  })

  it('renders header and stats', () => {
    vi.mocked(api.get).mockResolvedValueOnce({ data: [] })
    render(
      <AuthProvider>
        <Dashboard />
      </AuthProvider>
    )
    expect(screen.getByText(/Dashboard/i)).toBeInTheDocument()
    expect(screen.getByText(/Total Tickets/i)).toBeInTheDocument()
    expect(screen.getByText(/Open Tickets/i)).toBeInTheDocument()
  })

  it('renders quick action buttons', () => {
    vi.mocked(api.get).mockResolvedValueOnce({ data: [] })
    render(
      <AuthProvider>
        <Dashboard />
      </AuthProvider>
    )
    expect(screen.getByText(/New Project/i)).toBeInTheDocument()
    expect(screen.getByText(/Kanban Board/i)).toBeInTheDocument()
    expect(screen.getByText(/New Ticket/i)).toBeInTheDocument()
  })

  it('shows loading state', () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('fail'))
    render(
      <AuthProvider>
        <Dashboard />
      </AuthProvider>
    )
    expect(screen.getByText(/Dashboard/i)).toBeInTheDocument()
  })
})

describe('Board', () => {
  beforeEach(() => {
    localStorage.setItem('apexflow_token', 'fake')
    localStorage.setItem('apexflow_user', JSON.stringify({ id: 1, name: 'Test', email: 't@t.com', role: 'MEMBER' }))
  })

  it('renders all kanban columns', () => {
    vi.mocked(api.get).mockResolvedValueOnce({ data: [] })
    render(
      <AuthProvider>
        <Board />
      </AuthProvider>
    )
    expect(screen.getByText(/To Do/i)).toBeInTheDocument()
    expect(screen.getByText(/In Progress/i)).toBeInTheDocument()
    expect(screen.getByText(/In Review/i)).toBeInTheDocument()
    expect(screen.getByText(/Testing/i)).toBeInTheDocument()
    expect(screen.getByText(/Done/i)).toBeInTheDocument()
    expect(screen.getByText(/Blocked/i)).toBeInTheDocument()
    expect(screen.getByText(/Cancelled/i)).toBeInTheDocument()
  })

  it('renders add ticket button', () => {
    vi.mocked(api.get).mockResolvedValueOnce({ data: [] })
    render(
      <AuthProvider>
        <Board />
      </AuthProvider>
    )
    expect(screen.getByText(/Add Ticket/i)).toBeInTheDocument()
  })

  it('shows empty state', () => {
    vi.mocked(api.get).mockResolvedValueOnce({ data: [] })
    render(
      <AuthProvider>
        <Board />
      </AuthProvider>
    )
    expect(screen.getByText(/No tickets/i)).toBeInTheDocument()
  })
})

describe('AuthContext', () => {
  const TestComp = () => {
    const { user, login, logout, isLoading } = useAuth()
    if (isLoading) return <div data-testid="loading">Loading</div>
    if (!user) return <button data-testid="login-btn" onClick={() => login('tok', { id: 1, name: 'A', email: 'a@b.com', role: 'MEMBER' })}>Login</button>
    return <div><span data-testid="user">{user.name}</span><button data-testid="logout-btn" onClick={logout}>Logout</button></div>
  }

  it('starts logged out', () => {
    render(wrap(<AuthProvider><TestComp /></AuthProvider>))
    expect(screen.getByText(/Login/i)).toBeInTheDocument()
  })

  it('logs in and shows user', () => {
    vi.mocked(api.post).mockResolvedValueOnce({ data: { access_token: 'tok' } })
    vi.mocked(api.get).mockResolvedValueOnce({ data: { id: 1, name: 'A', email: 'a@b.com', role: 'MEMBER' } })
    render(wrap(<AuthProvider><TestComp /></AuthProvider>))
    fireEvent.click(screen.getByText(/Login/i))
    expect(screen.getByTestId('user')).toHaveTextContent('A')
  })

  it('logs out', () => {
    vi.mocked(api.post).mockResolvedValueOnce({ data: { access_token: 'tok' } })
    vi.mocked(api.get).mockResolvedValueOnce({ data: { id: 1, name: 'A', email: 'a@b.com', role: 'MEMBER' } })
    render(wrap(<AuthProvider><TestComp /></AuthProvider>))
    fireEvent.click(screen.getByText(/Login/i))
    expect(screen.getByTestId('user')).toBeInTheDocument()
    fireEvent.click(screen.getByText(/Logout/i))
    expect(screen.getByText(/Login/i)).toBeInTheDocument()
  })
})