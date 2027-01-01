import React, { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertCircle, ArrowRight, Eye, EyeOff, Lock, Mail, User as UserIcon } from 'lucide-react'
import { AuthLayout } from '@/components/AuthLayout'
import { OAuthButtons } from '@/components/OAuthButtons'
import { useAuth } from '@/context/AuthContext'
import api from '@/lib/api'
import { getApiError } from '@/lib/utils'

export function Register() {
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const { login } = useAuth()
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!name.trim() || !email.trim() || !password) {
      setError('Please fill in every field to create your account.')
      return
    }
    if (password.length < 8) {
      setError('Password must be at least 8 characters.')
      return
    }
    setLoading(true)
    try {
      // 1. Create the account (returns the public user record).
      await api.post('/auth/signup', {
        name: name.trim(),
        email: email.trim(),
        password,
        role: 'MEMBER',
      })

      // 2. Sign in with the OAuth2 password form to obtain a JWT.
      const form = new URLSearchParams()
      form.append('username', email.trim())
      form.append('password', password)
      const tokenRes = await api.post('/auth/login', form, {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      })
      const accessToken: string = tokenRes.data.access_token
      const refreshToken: string | undefined = tokenRes.data.refresh_token

      // 3. Load the full profile with the fresh token.
      const meRes = await api.get('/auth/me', {
        headers: { Authorization: `Bearer ${accessToken}` },
      })
      login(accessToken, meRes.data, refreshToken)
      navigate('/dashboard', { replace: true })
    } catch (err) {
      setError(getApiError(err, 'Registration failed'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout
      title="Create account"
      subtitle="Join ApexFlow and start tracking your work in minutes."
      footer={
        <>
          Already have an account?{' '}
          <Link to="/login" className="font-semibold text-af-primary hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-5">
        {error && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="space-y-2">
          <label htmlFor="name" className="label">
            Full name
          </label>
          <div className="relative">
            <UserIcon className="pointer-events-none absolute left-3.5 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-af-muted" />
            <input
              id="name"
              name="name"
              type="text"
              autoComplete="name"
              required
              className="input !pl-11"
              placeholder="John Doe"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
        </div>

        <div className="space-y-2">
          <label htmlFor="email" className="label">
            Email
          </label>
          <div className="relative">
            <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-af-muted" />
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              required
              className="input !pl-11"
              placeholder="you@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
        </div>

        <div className="space-y-2">
          <label htmlFor="password" className="label">
            Password
          </label>
          <div className="relative">
            <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-af-muted" />
            <input
              id="password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              required
              minLength={8}
              className="input !pl-11 !pr-11"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <button
              type="button"
              onClick={() => setShowPassword((visible) => !visible)}
              aria-label={showPassword ? 'Hide characters' : 'Show characters'}
              className="absolute right-2.5 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-lg text-af-muted transition-colors hover:bg-af-surface-2 hover:text-af-ink"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
          <p className="text-xs text-af-muted">Use at least 8 characters with a mix of letters and numbers.</p>
        </div>

        <button type="submit" disabled={loading} className="btn-primary w-full !py-3">
          {loading ? (
            <>
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
              Creating account...
            </>
          ) : (
            <>
              Create account
              <ArrowRight className="h-4 w-4" />
            </>
          )}
        </button>
      </form>

      <div className="my-5 flex items-center gap-3">
        <span className="h-px flex-1 bg-af-border" />
        <span className="text-[11px] font-semibold uppercase tracking-wider text-af-muted">or</span>
        <span className="h-px flex-1 bg-af-border" />
      </div>
      <OAuthButtons disabled={loading} />
    </AuthLayout>
  )
}

export default Register
