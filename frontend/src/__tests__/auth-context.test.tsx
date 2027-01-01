import React from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { AuthProvider, useAuth } from '@/context/AuthContext'
import api from '@/lib/api'

const USER = { id: 7, email: 'ada@example.com', name: 'Ada Lovelace', role: 'ADMIN' }

function Probe() {
  const { user, token, login, logout, updateUser, isLoading } = useAuth()
  return (
    <div>
      <span data-testid="loading">{String(isLoading)}</span>
      <span data-testid="user">{user ? `${user.name}|${user.role}|${user.id}` : 'none'}</span>
      <span data-testid="token">{token ?? 'none'}</span>
      <button onClick={() => login('tok-1', USER)}>do-login</button>
      <button onClick={() => login('tok-2', USER, 'refresh-2')}>do-login-refresh</button>
      <button onClick={() => updateUser({ name: 'Ada Byron' })}>rename</button>
      <button onClick={() => updateUser({ role: 'VIEWER' })}>demote</button>
      <button onClick={logout}>do-logout</button>
    </div>
  )
}

beforeEach(() => {
  localStorage.clear()
  window.location.href = '/start'
})

afterEach(() => {
  localStorage.clear()
  vi.restoreAllMocks()
})

describe('AuthProvider state', () => {
  it('starts logged out and finishes its initial loading state', () => {
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    expect(screen.getByTestId('loading')).toHaveTextContent('false')
    expect(screen.getByTestId('user')).toHaveTextContent('none')
    expect(screen.getByTestId('token')).toHaveTextContent('none')
  })

  it('restores a persisted session from localStorage', () => {
    localStorage.setItem('apexflow_token', 'stored-token')
    localStorage.setItem('apexflow_user', JSON.stringify(USER))
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    expect(screen.getByTestId('user')).toHaveTextContent('Ada Lovelace|ADMIN|7')
    expect(screen.getByTestId('token')).toHaveTextContent('stored-token')
  })

  it('treats corrupted stored user JSON as logged out without crashing', () => {
    localStorage.setItem('apexflow_token', 'stored-token')
    localStorage.setItem('apexflow_user', '{not valid json')
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    expect(screen.getByTestId('user')).toHaveTextContent('none')
    expect(screen.getByTestId('token')).toHaveTextContent('stored-token')
  })

  it('restores a stored user record even when no token is present (current behaviour)', () => {
    localStorage.setItem('apexflow_user', JSON.stringify(USER))
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    expect(screen.getByTestId('user')).toHaveTextContent('Ada Lovelace|ADMIN|7')
    expect(screen.getByTestId('token')).toHaveTextContent('none')
  })
})

describe('login', () => {
  it('stores token and user in localStorage and state', () => {
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    fireEvent.click(screen.getByText('do-login'))
    expect(localStorage.getItem('apexflow_token')).toBe('tok-1')
    expect(JSON.parse(localStorage.getItem('apexflow_user')!)).toEqual(USER)
    expect(screen.getByTestId('user')).toHaveTextContent('Ada Lovelace|ADMIN|7')
    expect(screen.getByTestId('token')).toHaveTextContent('tok-1')
  })

  it('replaces a previously stored session', () => {
    localStorage.setItem('apexflow_token', 'old-token')
    localStorage.setItem('apexflow_user', JSON.stringify({ ...USER, name: 'Old Name' }))
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    expect(screen.getByTestId('user')).toHaveTextContent('Old Name')
    fireEvent.click(screen.getByText('do-login'))
    expect(screen.getByTestId('user')).toHaveTextContent('Ada Lovelace')
    expect(localStorage.getItem('apexflow_token')).toBe('tok-1')
    expect(localStorage.getItem('apexflow_refresh_token')).toBeNull()
  })

  it('stores an optional refresh token and clears any previous one when omitted', () => {
    localStorage.setItem('apexflow_refresh_token', 'stale-refresh')
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    fireEvent.click(screen.getByText('do-login-refresh'))
    expect(localStorage.getItem('apexflow_refresh_token')).toBe('refresh-2')
    fireEvent.click(screen.getByText('do-login'))
    expect(localStorage.getItem('apexflow_refresh_token')).toBeNull()
  })
})

describe('logout', () => {
  it('clears both storage keys and resets state', () => {
    localStorage.setItem('apexflow_token', 'tok')
    localStorage.setItem('apexflow_user', JSON.stringify(USER))
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    fireEvent.click(screen.getByText('do-logout'))
    expect(localStorage.getItem('apexflow_token')).toBeNull()
    expect(localStorage.getItem('apexflow_user')).toBeNull()
    expect(screen.getByTestId('user')).toHaveTextContent('none')
    expect(screen.getByTestId('token')).toHaveTextContent('none')
    // logout() assigns window.location.href = '/login'; jsdom does not expose
    // the navigation, so only the observable state is asserted here.
  })

  it('is safe to call when already logged out', () => {
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    fireEvent.click(screen.getByText('do-logout'))
    expect(screen.getByTestId('user')).toHaveTextContent('none')
  })

  it('revokes the refresh token on the server before clearing the local session', async () => {
    const postSpy = vi.spyOn(api, 'post').mockResolvedValue({ data: { message: 'Logged out' } })
    localStorage.setItem('apexflow_token', 'tok')
    localStorage.setItem('apexflow_refresh_token', 'refresh-7')
    localStorage.setItem('apexflow_user', JSON.stringify(USER))
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    fireEvent.click(screen.getByText('do-logout'))
    expect(postSpy).toHaveBeenCalledWith('/auth/logout', { refresh_token: 'refresh-7' })
    expect(localStorage.getItem('apexflow_refresh_token')).toBeNull()
    expect(localStorage.getItem('apexflow_token')).toBeNull()
    expect(localStorage.getItem('apexflow_user')).toBeNull()
    postSpy.mockRestore()
  })

  it('still logs out locally when the revocation request fails', () => {
    const postSpy = vi.spyOn(api, 'post').mockRejectedValue(new Error('offline'))
    localStorage.setItem('apexflow_token', 'tok')
    localStorage.setItem('apexflow_refresh_token', 'refresh-7')
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    fireEvent.click(screen.getByText('do-logout'))
    expect(localStorage.getItem('apexflow_refresh_token')).toBeNull()
    expect(localStorage.getItem('apexflow_token')).toBeNull()
    expect(screen.getByTestId('user')).toHaveTextContent('none')
    postSpy.mockRestore()
  })
})

describe('updateUser', () => {
  it('merges the patch into state and persists the merged user', () => {
    localStorage.setItem('apexflow_token', 'tok')
    localStorage.setItem('apexflow_user', JSON.stringify(USER))
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    fireEvent.click(screen.getByText('rename'))
    expect(screen.getByTestId('user')).toHaveTextContent('Ada Byron|ADMIN|7')
    expect(JSON.parse(localStorage.getItem('apexflow_user')!)).toMatchObject({
      name: 'Ada Byron',
      email: 'ada@example.com',
      role: 'ADMIN',
    })
    fireEvent.click(screen.getByText('demote'))
    expect(screen.getByTestId('user')).toHaveTextContent('Ada Byron|VIEWER|7')
    expect(JSON.parse(localStorage.getItem('apexflow_user')!).role).toBe('VIEWER')
  })

  it('does nothing when no user is signed in', () => {
    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )
    fireEvent.click(screen.getByText('rename'))
    expect(screen.getByTestId('user')).toHaveTextContent('none')
    expect(localStorage.getItem('apexflow_user')).toBeNull()
  })

})

describe('useAuth fallback', () => {
  it('returns a safe logged-out context outside AuthProvider', () => {
    function Isolated() {
      const { user, token, login, logout, updateUser, isLoading } = useAuth()
      return (
        <div>
          <span data-testid="user">{user ? 'yes' : 'no'}</span>
          <span data-testid="token">{token ?? 'none'}</span>
          <span data-testid="loading">{String(isLoading)}</span>
          <button
            onClick={() => {
              login('t', USER)
              logout()
              updateUser({ name: 'x' })
            }}
          >
            call
          </button>
        </div>
      )
    }
    render(<Isolated />)
    expect(screen.getByTestId('user')).toHaveTextContent('no')
    expect(screen.getByTestId('token')).toHaveTextContent('none')
    expect(screen.getByTestId('loading')).toHaveTextContent('false')
    act(() => {
      fireEvent.click(screen.getByText('call'))
    })
    expect(screen.getByTestId('user')).toHaveTextContent('no')
    expect(localStorage.getItem('apexflow_token')).toBeNull()
  })
})
