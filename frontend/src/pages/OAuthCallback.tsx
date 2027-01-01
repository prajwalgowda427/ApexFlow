import React, { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { AlertCircle, ArrowLeft } from 'lucide-react'
import { AuthLayout } from '@/components/AuthLayout'
import { useAuth } from '@/context/AuthContext'
import api from '@/lib/api'
import { getApiError } from '@/lib/utils'

export function OAuthCallback() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const { login } = useAuth()
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const started = useRef(false)

  const provider = searchParams.get('provider') || ''
  const code = searchParams.get('code') || ''
  const providerError = searchParams.get('error') || ''

  useEffect(() => {
    if (started.current) return
    started.current = true

    const finish = async () => {
      if (providerError) {
        setError(`Sign-in was cancelled or denied by the provider (${providerError}).`)
        setLoading(false)
        return
      }
      if (!provider || !code) {
        setError('OAuth sign-in is missing the provider or authorization code.')
        setLoading(false)
        return
      }
      try {
        const redirectUri = `${window.location.origin}/oauth/callback`
        const tokenRes = await api.post('/auth/oauth/login', {
          provider,
          code,
          redirect_uri: redirectUri,
        })
        const accessToken: string = tokenRes.data.access_token
        const refreshToken: string | undefined = tokenRes.data.refresh_token
        const meRes = await api.get('/auth/me', {
          headers: { Authorization: `Bearer ${accessToken}` },
        })
        login(accessToken, meRes.data, refreshToken)
        navigate('/dashboard', { replace: true })
      } catch (err) {
        setError(getApiError(err, 'Could not complete social sign-in. Please try again.'))
        setLoading(false)
      }
    }

    finish()
  }, [code, login, navigate, provider, providerError])

  return (
    <AuthLayout
      title="Completing sign-in"
      subtitle="We are verifying your identity with the provider."
      footer={
        <Link to="/login" className="inline-flex items-center gap-1.5 font-semibold text-af-primary hover:underline">
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to sign in
        </Link>
      }
    >
      {loading && !error && (
        <div className="flex items-center gap-3 rounded-xl border border-af-border bg-af-surface-2/50 px-4 py-4 text-sm text-af-body">
          <span className="h-4 w-4 animate-spin rounded-full border-2 border-af-primary border-t-transparent" />
          Signing you in...
        </div>
      )}
      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </AuthLayout>
  )
}

export default OAuthCallback
