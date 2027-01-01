import { useState } from 'react'
import { Github, Globe } from 'lucide-react'
import api from '@/lib/api'
import { getApiError } from '@/lib/utils'

const PROVIDERS = [
  { id: 'google', label: 'Google', icon: Globe },
  { id: 'github', label: 'GitHub', icon: Github },
  { id: 'microsoft', label: 'Microsoft', icon: Globe },
] as const

type OAuthButtonsProps = {
  disabled?: boolean
}

/** Starts the real OAuth authorization-code flow with a configured provider. */
export function OAuthButtons({ disabled = false }: OAuthButtonsProps) {
  const [pending, setPending] = useState<string | null>(null)
  const [error, setError] = useState('')

  const start = async (provider: string, label: string) => {
    setError('')
    setPending(provider)
    try {
      const redirectUri = `${window.location.origin}/oauth/callback`
      const res = await api.get(`/auth/oauth/${provider}/authorize`, {
        params: { redirect_uri: redirectUri },
      })
      const url = res?.data?.authorization_url
      if (!url) throw new Error('Missing authorization URL')
      window.location.href = url
    } catch (err) {
      setError(getApiError(err, `Could not start ${label} sign-in.`))
      setPending(null)
    }
  }

  return (
    <div className="space-y-3">
      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300"
        >
          {error}
        </div>
      )}
      <div className="grid gap-2 sm:grid-cols-3">
        {PROVIDERS.map((provider) => {
          const Icon = provider.icon
          return (
            <button
              key={provider.id}
              type="button"
              disabled={disabled || pending !== null}
              onClick={() => start(provider.id, provider.label)}
              className="btn-outline justify-center !px-3 !py-2.5 text-xs disabled:cursor-not-allowed disabled:opacity-60 sm:text-sm"
            >
              <Icon className="h-4 w-4" />
              {pending === provider.id ? 'Redirecting...' : `Continue with ${provider.label}`}
            </button>
          )
        })}
      </div>
      <p className="text-center text-[11px] text-af-muted">
        Social sign-in is available once the provider is configured by an administrator.
      </p>
    </div>
  )
}

export default OAuthButtons
