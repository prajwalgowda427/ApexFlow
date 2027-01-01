import React from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { AuthProvider } from '@/context/AuthContext'
import Login from '@/pages/Login'
import Register from '@/pages/Register'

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

const mockedPost = vi.mocked(api.post)
const mockedGet = vi.mocked(api.get)

const PROFILE = { id: 5, name: 'Ada Lovelace', email: 'ada@example.com', role: 'MEMBER' }

function renderAt(path: '/login' | '/register') {
  const Page = path === '/login' ? Login : Register
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/dashboard" element={<div>DASHBOARD ROUTE</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

function fill(label: RegExp, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
})

afterEach(() => {
  localStorage.clear()
})

describe('Login page', () => {
  it('renders the form, heading, subtitle and register link', () => {
    renderAt('/login')
    expect(screen.getByRole('heading', { level: 1, name: 'Welcome back' })).toBeInTheDocument()
    expect(
      screen.getByText('Sign in to your ApexFlow account to pick up where you left off.'),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toHaveAttribute('type', 'email')
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password')
    expect(screen.getByRole('button', { name: /Sign in/i })).toHaveAttribute('type', 'submit')
    expect(screen.getByRole('link', { name: 'Create one' })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: 'Forgot password?' })).toHaveAttribute(
      'href',
      '/forgot-password',
    )
    for (const provider of ['Google', 'GitHub', 'Microsoft']) {
      expect(screen.getByRole('button', { name: `Continue with ${provider}` })).toBeInTheDocument()
    }
  })

  it('stores the refresh token returned at login', async () => {
    mockedPost.mockResolvedValueOnce({
      data: { access_token: 'tok-123', refresh_token: 'ref-456' },
    } as never)
    mockedGet.mockResolvedValueOnce({ data: PROFILE } as never)
    renderAt('/login')
    fill(/Email/, 'ada@example.com')
    fill(/Password/, 'Password123!')
    fireEvent.click(screen.getByRole('button', { name: /Sign in/i }))
    expect(await screen.findByText('DASHBOARD ROUTE')).toBeInTheDocument()
    expect(localStorage.getItem('apexflow_refresh_token')).toBe('ref-456')
  })

  it('requests the provider authorization URL and shows the error when OAuth is not configured', async () => {
    mockedGet.mockRejectedValueOnce({
      response: { data: { detail: "OAuth provider 'google' is not configured" } },
    })
    renderAt('/login')
    fireEvent.click(screen.getByRole('button', { name: 'Continue with Google' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      "OAuth provider 'google' is not configured",
    )
    expect(mockedGet).toHaveBeenCalledWith('/auth/oauth/google/authorize', {
      params: { redirect_uri: `${window.location.origin}/oauth/callback` },
    })
    expect(screen.getByRole('button', { name: 'Continue with Google' })).toBeEnabled()
  })

  it('navigates to the register page from the footer link', () => {
    renderAt('/login')
    fireEvent.click(screen.getByRole('link', { name: 'Create one' }))
    expect(screen.getByRole('heading', { level: 1, name: 'Create account' })).toBeInTheDocument()
  })

  it.each([
    ['', ''],
    ['user@example.com', ''],
    ['', 'Password123!'],
    ['   ', 'Password123!'],
  ])('requires email and password (email=%j, password=%j)', (email, password) => {
    renderAt('/login')
    if (email) fill(/Email/, email)
    if (password) fill(/Password/, password)
    fireEvent.click(screen.getByRole('button', { name: /Sign in/i }))
    expect(screen.getByRole('alert')).toHaveTextContent('Please enter your email and password.')
    expect(mockedPost).not.toHaveBeenCalled()
    expect(mockedGet).not.toHaveBeenCalled()
  })

  it('submits form-encoded credentials, loads the profile, stores the session and navigates', async () => {
    mockedPost.mockResolvedValueOnce({ data: { access_token: 'tok-123' } } as never)
    mockedGet.mockResolvedValueOnce({ data: PROFILE } as never)
    renderAt('/login')
    fill(/Email/, '  ada@example.com  ')
    fill(/Password/, 'Password123!')
    fireEvent.click(screen.getByRole('button', { name: /Sign in/i }))

    expect(await screen.findByText('DASHBOARD ROUTE')).toBeInTheDocument()
    expect(mockedPost).toHaveBeenCalledTimes(1)
    const [url, body, config] = mockedPost.mock.calls[0] as unknown as [
      string,
      URLSearchParams,
      { headers: Record<string, string> },
    ]
    expect(url).toBe('/auth/login')
    expect(body).toBeInstanceOf(URLSearchParams)
    expect(body.get('username')).toBe('ada@example.com')
    expect(body.get('password')).toBe('Password123!')
    expect(config.headers['Content-Type']).toBe('application/x-www-form-urlencoded')

    expect(mockedGet).toHaveBeenCalledTimes(1)
    expect(mockedGet).toHaveBeenCalledWith('/auth/me', {
      headers: { Authorization: 'Bearer tok-123' },
    })
    expect(localStorage.getItem('apexflow_token')).toBe('tok-123')
    expect(JSON.parse(localStorage.getItem('apexflow_user')!)).toEqual(PROFILE)
  })

  it.each([
    ['server detail', { response: { data: { detail: 'Incorrect email or password' } } }, 'Incorrect email or password'],
    ['generic error', new Error('Network Error'), 'Invalid email or password'],
    ['empty rejection', {}, 'Invalid email or password'],
  ])('shows an error for %s and keeps the user on the page', async (_name, rejection, expected) => {
    mockedPost.mockRejectedValueOnce(rejection)
    renderAt('/login')
    fill(/Email/, 'ada@example.com')
    fill(/Password/, 'wrong-password')
    fireEvent.click(screen.getByRole('button', { name: /Sign in/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(expected)
    expect(mockedGet).not.toHaveBeenCalled()
    expect(localStorage.getItem('apexflow_token')).toBeNull()
    expect(screen.getByRole('button', { name: /Sign in/i })).toBeEnabled()
  })

  it('formats FastAPI validation error arrays', async () => {
    mockedPost.mockRejectedValueOnce({
      response: {
        data: {
          detail: [{ loc: ['body', 'username'], msg: 'Field required', type: 'missing' }],
        },
      },
    })
    renderAt('/login')
    fill(/Email/, 'ada@example.com')
    fill(/Password/, 'Password123!')
    fireEvent.click(screen.getByRole('button', { name: /Sign in/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('username: Field required')
  })

  it('shows a disabled loading button while the request is in flight', () => {
    mockedPost.mockReturnValueOnce(new Promise(() => {}) as never)
    renderAt('/login')
    fill(/Email/, 'ada@example.com')
    fill(/Password/, 'Password123!')
    fireEvent.click(screen.getByRole('button', { name: /Sign in/i }))
    const button = screen.getByRole('button', { name: /Signing in/i })
    expect(button).toBeDisabled()
  })

  it('reports a profile fetch failure after a successful password check', async () => {
    mockedPost.mockResolvedValueOnce({ data: { access_token: 'tok-123' } } as never)
    mockedGet.mockRejectedValueOnce({ response: { data: { detail: 'Profile unavailable' } } })
    renderAt('/login')
    fill(/Email/, 'ada@example.com')
    fill(/Password/, 'Password123!')
    fireEvent.click(screen.getByRole('button', { name: /Sign in/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Profile unavailable')
    expect(screen.queryByText('DASHBOARD ROUTE')).not.toBeInTheDocument()
    expect(localStorage.getItem('apexflow_token')).toBeNull()
  })

  it('toggles password visibility', () => {
    renderAt('/login')
    const password = screen.getByLabelText('Password')
    expect(password).toHaveAttribute('type', 'password')
    fireEvent.click(screen.getByRole('button', { name: 'Show characters' }))
    expect(password).toHaveAttribute('type', 'text')
    expect(screen.getByRole('button', { name: 'Hide characters' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Hide characters' }))
    expect(password).toHaveAttribute('type', 'password')
  })
})

describe('Register page', () => {
  it('renders the form, heading, password hint and login link', () => {
    renderAt('/register')
    expect(screen.getByRole('heading', { level: 1, name: 'Create account' })).toBeInTheDocument()
    expect(screen.getByLabelText(/Full name/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/Email/i)).toBeInTheDocument()
    const password = screen.getByLabelText(/Password/i)
    expect(password).toHaveAttribute('type', 'password')
    expect(password).toHaveAttribute('minLength', '8')
    expect(screen.getByText('Use at least 8 characters with a mix of letters and numbers.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Create account/i })).toHaveAttribute('type', 'submit')
    expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/login')
    for (const provider of ['Google', 'GitHub', 'Microsoft']) {
      expect(screen.getByRole('button', { name: `Continue with ${provider}` })).toBeInTheDocument()
    }
  })

  it('navigates to the login page from the footer link', () => {
    renderAt('/register')
    fireEvent.click(screen.getByRole('link', { name: 'Sign in' }))
    expect(screen.getByRole('heading', { level: 1, name: 'Welcome back' })).toBeInTheDocument()
  })

  it.each([
    ['', 'ada@example.com', 'Password123!'],
    ['   ', 'ada@example.com', 'Password123!'],
    ['Ada', '', 'Password123!'],
    ['Ada', '   ', 'Password123!'],
    ['Ada', 'ada@example.com', ''],
  ])('requires every field (name=%j, email=%j, password=%j)', (name, email, password) => {
    renderAt('/register')
    if (name) fill(/Full name/i, name)
    if (email) fill(/Email/i, email)
    if (password) fill(/Password/i, password)
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }))
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Please fill in every field to create your account.',
    )
    expect(mockedPost).not.toHaveBeenCalled()
  })

  it('creates the account, signs in, loads the profile, stores the session and navigates', async () => {
    mockedPost
      .mockResolvedValueOnce({ data: { id: 5, name: 'Ada Lovelace', email: 'ada@example.com' } } as never)
      .mockResolvedValueOnce({ data: { access_token: 'fresh-token' } } as never)
    mockedGet.mockResolvedValueOnce({ data: PROFILE } as never)
    renderAt('/register')
    fill(/Full name/i, '  Ada Lovelace  ')
    fill(/Email/i, '  ada@example.com  ')
    fill(/Password/i, 'Password123!')
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }))

    expect(await screen.findByText('DASHBOARD ROUTE')).toBeInTheDocument()
    expect(mockedPost).toHaveBeenCalledTimes(2)

    const [signupUrl, signupBody] = mockedPost.mock.calls[0] as unknown as [string, Record<string, unknown>]
    expect(signupUrl).toBe('/auth/signup')
    expect(signupBody).toEqual({
      name: 'Ada Lovelace',
      email: 'ada@example.com',
      password: 'Password123!',
      role: 'MEMBER',
    })

    const [loginUrl, form, loginConfig] = mockedPost.mock.calls[1] as unknown as [
      string,
      URLSearchParams,
      { headers: Record<string, string> },
    ]
    expect(loginUrl).toBe('/auth/login')
    expect(form.get('username')).toBe('ada@example.com')
    expect(form.get('password')).toBe('Password123!')
    expect(loginConfig.headers['Content-Type']).toBe('application/x-www-form-urlencoded')

    expect(mockedGet).toHaveBeenCalledWith('/auth/me', {
      headers: { Authorization: 'Bearer fresh-token' },
    })
    expect(localStorage.getItem('apexflow_token')).toBe('fresh-token')
    expect(JSON.parse(localStorage.getItem('apexflow_user')!)).toEqual(PROFILE)
  })

  it('rejects a short password on the client before calling the API', async () => {
    renderAt('/register')
    fill(/Full name/i, 'Ada')
    fill(/Email/i, 'ada@example.com')
    fill(/Password/i, 'short')
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Password must be at least 8 characters.')
    expect(mockedPost).not.toHaveBeenCalled()
    expect(localStorage.getItem('apexflow_token')).toBeNull()
  })

  it('surfaces server validation details for an otherwise valid form', async () => {
    mockedPost.mockRejectedValueOnce({
      response: {
        data: {
          detail: [
            {
              loc: ['body', 'email'],
              msg: 'value is not a valid email address',
              type: 'value_error',
            },
          ],
        },
      },
    })
    renderAt('/register')
    fill(/Full name/i, 'Ada')
    fill(/Email/i, 'ada@example.com')
    fill(/Password/i, 'Password123!')
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'email: value is not a valid email address',
    )
    expect(mockedPost).toHaveBeenCalledTimes(1)
    expect(localStorage.getItem('apexflow_token')).toBeNull()
  })

  it('shows the duplicate-email error from the API', async () => {
    mockedPost.mockRejectedValueOnce({
      response: { data: { detail: 'Email already registered' } },
    })
    renderAt('/register')
    fill(/Full name/i, 'Ada')
    fill(/Email/i, 'ada@example.com')
    fill(/Password/i, 'Password123!')
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Email already registered')
    expect(mockedPost).toHaveBeenCalledTimes(1)
  })

  it('shows the fallback error for unexpected failures', async () => {
    mockedPost.mockRejectedValueOnce(new Error('Network down'))
    renderAt('/register')
    fill(/Full name/i, 'Ada')
    fill(/Email/i, 'ada@example.com')
    fill(/Password/i, 'Password123!')
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Registration failed')
  })

  it('shows the password-field error when the follow-up login fails', async () => {
    mockedPost
      .mockResolvedValueOnce({ data: { id: 5 } } as never)
      .mockRejectedValueOnce({ response: { data: { detail: 'Inactive user' } } })
    renderAt('/register')
    fill(/Full name/i, 'Ada')
    fill(/Email/i, 'ada@example.com')
    fill(/Password/i, 'Password123!')
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Inactive user')
    expect(mockedPost).toHaveBeenCalledTimes(2)
    expect(mockedGet).not.toHaveBeenCalled()
    expect(localStorage.getItem('apexflow_token')).toBeNull()
  })

  it('shows a disabled loading button while creating the account', () => {
    mockedPost.mockReturnValueOnce(new Promise(() => {}) as never)
    renderAt('/register')
    fill(/Full name/i, 'Ada')
    fill(/Email/i, 'ada@example.com')
    fill(/Password/i, 'Password123!')
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }))
    expect(screen.getByRole('button', { name: /Creating account/i })).toBeDisabled()
  })

  it('toggles password visibility', () => {
    renderAt('/register')
    const password = screen.getByLabelText(/Password/i)
    expect(password).toHaveAttribute('type', 'password')
    fireEvent.click(screen.getByRole('button', { name: 'Show characters' }))
    expect(password).toHaveAttribute('type', 'text')
    fireEvent.click(screen.getByRole('button', { name: 'Hide characters' }))
    expect(password).toHaveAttribute('type', 'password')
  })
})
