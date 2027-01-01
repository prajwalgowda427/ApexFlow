import React from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { AuthProvider } from '@/context/AuthContext'
import { ForgotPassword } from '@/pages/ForgotPassword'
import { ResetPassword } from '@/pages/ResetPassword'
import { OAuthCallback } from '@/pages/OAuthCallback'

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

const mockedGet = vi.mocked(api.get)
const mockedPost = vi.mocked(api.post)

const PROFILE = { id: 5, name: 'Ada Lovelace', email: 'ada@example.com', role: 'MEMBER' }

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
})

afterEach(() => {
  localStorage.clear()
})

describe('ForgotPassword page', () => {
  function renderForgot() {
    return render(
      <MemoryRouter initialEntries={['/forgot-password']}>
        <AuthProvider>
          <Routes>
            <Route path="/forgot-password" element={<ForgotPassword />} />
            <Route path="/login" element={<div>LOGIN ROUTE</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    )
  }

  it('renders the heading, email field, submit button and back link', () => {
    renderForgot()
    expect(screen.getByRole('heading', { level: 1, name: 'Forgot password?' })).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toHaveAttribute('type', 'email')
    expect(screen.getByRole('button', { name: 'Send reset link' })).toHaveAttribute('type', 'submit')
    expect(screen.getByRole('link', { name: /Back to sign in/i })).toHaveAttribute('href', '/login')
  })

  it('requires an email before calling the API', () => {
    renderForgot()
    fireEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Please enter your email address.')
    expect(mockedPost).not.toHaveBeenCalled()
  })

  it('requests a reset link and shows the generic confirmation', async () => {
    mockedPost.mockResolvedValueOnce({
      data: { message: 'If the email is registered, a reset link has been sent.' },
    } as never)
    renderForgot()
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: '  ada@example.com  ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
    expect(await screen.findByRole('status')).toHaveTextContent(
      'If the email is registered, a reset link has been sent.',
    )
    expect(mockedPost).toHaveBeenCalledWith('/auth/password-reset/request', {
      email: 'ada@example.com',
    })
  })

  it('falls back to a generic message when the API omits one', async () => {
    mockedPost.mockResolvedValueOnce({ data: {} } as never)
    renderForgot()
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'ada@example.com' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
    expect(await screen.findByRole('status')).toHaveTextContent(
      'If the email is registered, a reset link has been sent.',
    )
  })

  it('shows API errors and the loading state', async () => {
    mockedPost.mockRejectedValueOnce({ response: { data: { detail: 'Mail service unavailable' } } })
    renderForgot()
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'ada@example.com' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Mail service unavailable')
  })
})

describe('ResetPassword page', () => {
  function renderReset(entry: string) {
    return render(
      <MemoryRouter initialEntries={[entry]}>
        <AuthProvider>
          <Routes>
            <Route path="/reset-password" element={<ResetPassword />} />
            <Route path="/login" element={<div>LOGIN ROUTE</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    )
  }

  it('renders the reset form when a token is present', () => {
    renderReset('/reset-password?token=abc123')
    expect(screen.getByRole('heading', { level: 1, name: 'Reset password' })).toBeInTheDocument()
    expect(screen.getByLabelText('New password')).toHaveAttribute('type', 'password')
    expect(screen.getByLabelText('Confirm new password')).toHaveAttribute('type', 'password')
    expect(screen.getByRole('button', { name: 'Reset password' })).toBeEnabled()
  })

  it('explains a missing token and disables submission', () => {
    renderReset('/reset-password')
    expect(screen.getByRole('alert')).toHaveTextContent('This reset link is missing a token.')
    expect(screen.getByRole('button', { name: 'Reset password' })).toBeDisabled()
    expect(mockedPost).not.toHaveBeenCalled()
  })

  it('validates the password length and confirmation before calling the API', () => {
    renderReset('/reset-password?token=abc123')
    const submit = screen.getByRole('button', { name: 'Reset password' })
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'short' } })
    fireEvent.click(submit)
    expect(screen.getByRole('alert')).toHaveTextContent('Password must be at least 8 characters.')

    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'newpassword' } })
    fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'different1' } })
    fireEvent.click(submit)
    expect(screen.getByRole('alert')).toHaveTextContent('Passwords do not match.')
    expect(mockedPost).not.toHaveBeenCalled()
  })

  it('submits the token and new password, clears the form and shows success', async () => {
    mockedPost.mockResolvedValueOnce({ data: { message: 'Password reset successful' } } as never)
    renderReset('/reset-password?token=abc123')
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'newpassword' } })
    fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'newpassword' } })
    fireEvent.click(screen.getByRole('button', { name: 'Reset password' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Password reset successful')
    expect(mockedPost).toHaveBeenCalledWith('/auth/password-reset/confirm', {
      token: 'abc123',
      new_password: 'newpassword',
    })
    expect(screen.getByLabelText('New password')).toHaveValue('')
    expect(screen.getByLabelText('Confirm new password')).toHaveValue('')
    expect(screen.getByRole('link', { name: /Continue to sign in/i })).toHaveAttribute('href', '/login')
  })

  it('shows the API error for an invalid or expired token', async () => {
    mockedPost.mockRejectedValueOnce({
      response: { data: { detail: 'Invalid or expired reset token' } },
    })
    renderReset('/reset-password?token=expired')
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'newpassword' } })
    fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'newpassword' } })
    fireEvent.click(screen.getByRole('button', { name: 'Reset password' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid or expired reset token')
  })
})

describe('OAuthCallback page', () => {
  function renderCallback(entry: string) {
    return render(
      <MemoryRouter initialEntries={[entry]}>
        <AuthProvider>
          <Routes>
            <Route path="/oauth/callback" element={<OAuthCallback />} />
            <Route path="/dashboard" element={<div>DASHBOARD ROUTE</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    )
  }

  it('exchanges the authorization code, loads the profile, stores tokens and navigates', async () => {
    mockedPost.mockResolvedValueOnce({
      data: { access_token: 'oauth-access', refresh_token: 'oauth-refresh' },
    } as never)
    mockedGet.mockResolvedValueOnce({ data: PROFILE } as never)
    renderCallback('/oauth/callback?provider=google&code=code-123')

    expect(await screen.findByText('DASHBOARD ROUTE')).toBeInTheDocument()
    expect(mockedPost).toHaveBeenCalledWith('/auth/oauth/login', {
      provider: 'google',
      code: 'code-123',
      redirect_uri: `${window.location.origin}/oauth/callback`,
    })
    expect(mockedGet).toHaveBeenCalledWith('/auth/me', {
      headers: { Authorization: 'Bearer oauth-access' },
    })
    expect(localStorage.getItem('apexflow_token')).toBe('oauth-access')
    expect(localStorage.getItem('apexflow_refresh_token')).toBe('oauth-refresh')
    expect(JSON.parse(localStorage.getItem('apexflow_user')!)).toEqual(PROFILE)
  })

  it('shows an error when the provider redirects with an error', async () => {
    renderCallback('/oauth/callback?error=access_denied')
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Sign-in was cancelled or denied by the provider (access_denied).',
    )
    expect(mockedPost).not.toHaveBeenCalled()
    expect(screen.getByRole('link', { name: /Back to sign in/i })).toHaveAttribute('href', '/login')
  })

  it('explains missing provider or code parameters', async () => {
    renderCallback('/oauth/callback?provider=github')
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'OAuth sign-in is missing the provider or authorization code.',
    )
    expect(mockedPost).not.toHaveBeenCalled()
  })

  it('shows the API error when the code exchange fails', async () => {
    mockedPost.mockRejectedValueOnce({
      response: { data: { detail: 'OAuth token exchange failed' } },
    })
    renderCallback('/oauth/callback?provider=github&code=bad')
    expect(await screen.findByRole('alert')).toHaveTextContent('OAuth token exchange failed')
    expect(localStorage.getItem('apexflow_token')).toBeNull()
  })

  it('shows a loading state while the exchange is in flight', () => {
    mockedPost.mockReturnValueOnce(new Promise(() => {}) as never)
    renderCallback('/oauth/callback?provider=github&code=slow')
    expect(screen.getByText('Signing you in...')).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: 'Completing sign-in' })).toBeInTheDocument()
  })
})
