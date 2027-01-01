import React, { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import {
  AlertCircle,
  Bell,
  Check,
  CheckCircle2,
  Eye,
  EyeOff,
  Lock,
  LogOut,
  Monitor,
  Moon,
  Palette,
  Save,
  Shield,
  Sun,
  User as UserIcon,
} from 'lucide-react'
import { LogoMark } from '@/components/Logo'
import { useAuth } from '@/context/AuthContext'
import { useTheme, type ThemePreference } from '@/context/ThemeContext'
import api from '@/lib/api'
import { cn, getApiError, initials } from '@/lib/utils'

const tabs = [
  { id: 'profile', label: 'Profile', icon: UserIcon },
  { id: 'security', label: 'Security', icon: Shield },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'appearance', label: 'Appearance', icon: Palette },
] as const

type TabId = (typeof tabs)[number]['id']

const DEFAULT_NOTIFICATIONS = [
  { id: 'assigned', label: 'Ticket assigned to you', description: 'Get notified when a ticket is assigned to you.' },
  { id: 'comments', label: 'Comment on your ticket', description: 'Get notified when someone comments on a ticket you follow.' },
  { id: 'status', label: 'Status change on watched ticket', description: 'Get notified when a watched ticket moves stage.' },
  { id: 'digest', label: 'Daily digest email', description: 'A morning summary of what changed across your projects.' },
]

const THEME_OPTIONS: { value: ThemePreference; label: string; description: string; icon: typeof Sun }[] = [
  { value: 'light', label: 'Light', description: 'Bright, crisp workspace', icon: Sun },
  { value: 'dark', label: 'Dark', description: 'Easy on the eyes at night', icon: Moon },
  { value: 'system', label: 'System', description: 'Follow your device setting', icon: Monitor },
]

const fieldClasses = 'input !py-2.5 text-sm'

const DEFAULT_PREFS: Record<string, boolean> = {
  assigned: true,
  comments: true,
  status: false,
  digest: true,
}

function mergePrefs(source: unknown): Record<string, boolean> {
  const merged = { ...DEFAULT_PREFS }
  if (source && typeof source === 'object') {
    const stored = source as Record<string, unknown>
    for (const item of DEFAULT_NOTIFICATIONS) {
      if (typeof stored[item.id] === 'boolean') merged[item.id] = stored[item.id] as boolean
    }
  }
  return merged
}

function initialTabFromLocation(search: string): TabId {
  const requested = new URLSearchParams(search).get('tab')
  return requested === 'notifications' ? 'notifications' : 'profile'
}

function Toggle({
  id,
  checked,
  onChange,
  label,
}: {
  id: string
  checked: boolean
  onChange: (checked: boolean) => void
  label: string
}) {
  return (
    <span className="relative inline-flex h-6 w-11 shrink-0 items-center">
      <input
        id={id}
        type="checkbox"
        aria-label={label}
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="toggle-checkbox focus-visible:ring-4 focus-visible:ring-af-primary/20"
      />
      <span className="toggle-block" aria-hidden="true" />
    </span>
  )
}

export function Settings() {
  const { user, logout, updateUser } = useAuth()
  const { theme, resolvedTheme, setTheme } = useTheme()
  const location = useLocation()
  const [activeTab, setActiveTab] = useState<TabId>(() => initialTabFromLocation(location.search))

  // Profile
  const [name, setName] = useState(user?.name || '')
  const [savingProfile, setSavingProfile] = useState(false)
  const [profileError, setProfileError] = useState('')
  const [profileSaved, setProfileSaved] = useState(false)

  // Security
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPasswords, setShowPasswords] = useState(false)
  const [savingPassword, setSavingPassword] = useState(false)
  const [passwordError, setPasswordError] = useState('')
  const [passwordSaved, setPasswordSaved] = useState('')

  // Notifications (persisted server-side per account)
  const [notifications, setNotifications] = useState<Record<string, boolean>>({ ...DEFAULT_PREFS })
  const [prefsLoading, setPrefsLoading] = useState(false)
  const [prefsSaving, setPrefsSaving] = useState(false)
  const [prefsError, setPrefsError] = useState('')
  const [prefsSaved, setPrefsSaved] = useState(false)

  useEffect(() => {
    if (activeTab !== 'notifications') return
    let cancelled = false
    const loadPrefs = async () => {
      setPrefsLoading(true)
      setPrefsError('')
      try {
        const res = await api.get('/notifications/preferences')
        if (!cancelled) setNotifications(mergePrefs(res?.data))
      } catch (err) {
        if (!cancelled) {
          setPrefsError(getApiError(err, 'Could not load notification preferences.'))
        }
      } finally {
        if (!cancelled) setPrefsLoading(false)
      }
    }
    loadPrefs()
    return () => {
      cancelled = true
    }
  }, [activeTab])

  const updateNotification = async (key: string, checked: boolean) => {
    const previous = notifications
    const next = { ...notifications, [key]: checked }
    setNotifications(next)
    setPrefsError('')
    setPrefsSaved(false)
    setPrefsSaving(true)
    try {
      const res = await api.put('/notifications/preferences', { [key]: checked })
      if (res?.data && typeof res.data === 'object') {
        setNotifications(mergePrefs(res.data))
      }
      setPrefsSaved(true)
      window.setTimeout(() => setPrefsSaved(false), 3500)
    } catch (err) {
      setNotifications(previous)
      setPrefsError(getApiError(err, 'Could not save notification preferences.'))
    } finally {
      setPrefsSaving(false)
    }
  }

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setProfileError('')
    setProfileSaved(false)
    const cleanName = name.trim()
    if (!cleanName) {
      setProfileError('Display name cannot be empty.')
      return
    }
    setSavingProfile(true)
    try {
      const res = await api.put('/auth/me', { name: cleanName })
      updateUser(res?.data && typeof res.data === 'object' ? res.data : { name: cleanName })
      setProfileSaved(true)
      window.setTimeout(() => setProfileSaved(false), 3500)
    } catch (err) {
      setProfileError(getApiError(err, 'Could not save your profile. Please try again.'))
    } finally {
      setSavingProfile(false)
    }
  }

  const handlePasswordSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setPasswordError('')
    setPasswordSaved('')
    if (!currentPassword) {
      setPasswordError('Enter your current password.')
      return
    }
    if (newPassword.length < 8) {
      setPasswordError('New password must be at least 8 characters.')
      return
    }
    if (newPassword !== confirmPassword) {
      setPasswordError('New password and confirmation do not match.')
      return
    }
    if (newPassword === currentPassword) {
      setPasswordError('New password must be different from the current one.')
      return
    }
    setSavingPassword(true)
    try {
      await api.post('/auth/change-password', {
        current_password: currentPassword,
        new_password: newPassword,
      })
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
      setPasswordSaved('Your password has been updated.')
      window.setTimeout(() => setPasswordSaved(''), 4000)
    } catch (err) {
      setPasswordError(getApiError(err, 'Could not change your password.'))
    } finally {
      setSavingPassword(false)
    }
  }

  return (
    <div className="mx-auto max-w-5xl animate-fade-in space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-af-ink">Settings</h1>
          <p className="mt-1 text-sm text-af-body">Manage your account preferences and workspace appearance.</p>
        </div>
        <button
          type="button"
          onClick={logout}
          className="inline-flex w-fit items-center gap-2 rounded-xl border border-rose-500/25 bg-rose-500/5 px-4 py-2 text-sm font-semibold text-rose-600 transition-colors hover:bg-rose-500/10 dark:text-rose-300"
        >
          <LogOut className="h-4 w-4" />
          Sign out
        </button>
      </div>

      <div className="grid gap-5 md:grid-cols-[220px_1fr]">
        {/* Sidebar tabs */}
        <nav
          className="card flex gap-1 overflow-x-auto p-2 hide-scrollbar md:h-fit md:flex-col"
          aria-label="Settings sections"
        >
          {tabs.map((tab) => {
            const active = activeTab === tab.id
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                aria-current={active ? 'page' : undefined}
                className={cn(
                  'flex shrink-0 items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all',
                  active
                    ? 'bg-af-primary/10 text-af-primary shadow-af-sm ring-1 ring-af-primary/15'
                    : 'text-af-body hover:bg-af-surface-2 hover:text-af-ink',
                )}
              >
                <tab.icon className="h-4 w-4" />
                {tab.label}
              </button>
            )
          })}
        </nav>

        {/* Panel */}
        <div className="min-w-0 space-y-5">
          {activeTab === 'profile' && (
            <section className="card p-5 sm:p-7">
              <h2 className="text-lg font-bold text-af-ink">Profile</h2>
              <p className="mt-1 text-sm text-af-body">This is how your teammates will see you across projects.</p>

              <div className="mt-6 flex flex-col gap-4 rounded-2xl border border-af-border bg-af-surface-2/50 p-4 sm:flex-row sm:items-center">
                <span className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-af-grad text-xl font-bold text-white shadow-af-glow">
                  {initials(name || user?.name, 'U')}
                </span>
                <div className="min-w-0">
                  <p className="truncate text-base font-bold text-af-ink">{name || user?.name || 'Unknown User'}</p>
                  <p className="truncate text-sm text-af-muted">{user?.email || 'No email on file'}</p>
                  <span className="mt-1.5 inline-flex rounded-full bg-af-primary/10 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wider text-af-primary ring-1 ring-af-primary/20">
                    {user?.role || 'MEMBER'}
                  </span>
                </div>
              </div>

              <form onSubmit={handleProfileSave} noValidate className="mt-6 max-w-md space-y-5">
                {profileError && (
                  <p role="alert" className="flex items-start gap-2 rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    {profileError}
                  </p>
                )}
                {profileSaved && (
                  <p role="status" className="flex items-center gap-2 rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3 text-sm font-medium text-emerald-700 dark:text-emerald-300">
                    <CheckCircle2 className="h-4 w-4 shrink-0" />
                    Profile updated successfully.
                  </p>
                )}

                <div className="space-y-2">
                  <label htmlFor="settings-name" className="label">
                    Display name
                  </label>
                  <input
                    id="settings-name"
                    type="text"
                    value={name}
                    maxLength={100}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Your name"
                    className={fieldClasses}
                  />
                </div>

                <div className="space-y-2">
                  <label htmlFor="settings-email" className="label">
                    Email
                  </label>
                  <input
                    id="settings-email"
                    type="email"
                    value={user?.email || ''}
                    readOnly
                    disabled
                    className={cn(fieldClasses, 'cursor-not-allowed opacity-60')}
                  />
                  <p className="text-xs text-af-muted">Contact your workspace administrator to change your email.</p>
                </div>

                <button type="submit" disabled={savingProfile} className="btn-primary">
                  {savingProfile ? (
                    <>
                      <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                      Saving...
                    </>
                  ) : (
                    <>
                      <Save className="h-4 w-4" />
                      Save Changes
                    </>
                  )}
                </button>
              </form>
            </section>
          )}

          {activeTab === 'security' && (
            <>
              <section className="card p-5 sm:p-7">
                <div className="flex items-center gap-3">
                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-af-primary/10 text-af-primary">
                    <Lock className="h-4 w-4" />
                  </span>
                  <div>
                    <h2 className="text-lg font-bold text-af-ink">Change Password</h2>
                    <p className="text-sm text-af-body">Choose a strong password you do not use elsewhere.</p>
                  </div>
                </div>

                <form onSubmit={handlePasswordSave} noValidate className="mt-6 max-w-md space-y-4">
                  {passwordError && (
                    <p role="alert" className="flex items-start gap-2 rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300">
                      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                      {passwordError}
                    </p>
                  )}
                  {passwordSaved && (
                    <p role="status" className="flex items-center gap-2 rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3 text-sm font-medium text-emerald-700 dark:text-emerald-300">
                      <CheckCircle2 className="h-4 w-4 shrink-0" />
                      {passwordSaved}
                    </p>
                  )}

                  <div className="space-y-2">
                    <label htmlFor="current-password" className="label">
                      Current password
                    </label>
                    <input
                      id="current-password"
                      type={showPasswords ? 'text' : 'password'}
                      autoComplete="current-password"
                      value={currentPassword}
                      onChange={(e) => setCurrentPassword(e.target.value)}
                      className={fieldClasses}
                      placeholder="••••••••"
                    />
                  </div>

                  <div className="space-y-2">
                    <label htmlFor="new-password" className="label">
                      New password
                    </label>
                    <input
                      id="new-password"
                      type={showPasswords ? 'text' : 'password'}
                      autoComplete="new-password"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      className={fieldClasses}
                      placeholder="At least 8 characters"
                    />
                  </div>

                  <div className="space-y-2">
                    <label htmlFor="confirm-password" className="label">
                      Confirm new password
                    </label>
                    <input
                      id="confirm-password"
                      type={showPasswords ? 'text' : 'password'}
                      autoComplete="new-password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      className={fieldClasses}
                      placeholder="Repeat your new password"
                    />
                  </div>

                  <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-af-muted">
                    <input
                      type="checkbox"
                      checked={showPasswords}
                      onChange={(e) => setShowPasswords(e.target.checked)}
                      className="h-3.5 w-3.5 rounded border-af-border-strong accent-indigo-600"
                    />
                    {showPasswords ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                    Show passwords
                  </label>

                  <button type="submit" disabled={savingPassword} className="btn-primary">
                    {savingPassword ? (
                      <>
                        <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                        Updating...
                      </>
                    ) : (
                      <>
                        <Shield className="h-4 w-4" />
                        Update password
                      </>
                    )}
                  </button>
                </form>
              </section>

              <section className="card flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6">
                <div>
                  <h3 className="font-semibold text-af-ink">Two-Factor Authentication</h3>
                  <p className="mt-1 text-sm text-af-body">
                    Add an extra layer of security to your account. Coming in a future release.
                  </p>
                </div>
                <span className="inline-flex w-fit items-center gap-1.5 rounded-full bg-af-surface-2 px-3 py-1.5 text-xs font-semibold text-af-muted ring-1 ring-af-border">
                  <Lock className="h-3.5 w-3.5" />
                  Not enabled
                </span>
              </section>
            </>
          )}

          {activeTab === 'notifications' && (
            <section className="card p-5 sm:p-7">
              <h2 className="text-lg font-bold text-af-ink">Notifications</h2>
              <p className="mt-1 text-sm text-af-body">
                Choose which updates you want to hear about. Preferences are saved to your account.
              </p>

              {prefsLoading && (
                <p role="status" className="mt-5 text-xs text-af-muted">
                  Loading notification preferences...
                </p>
              )}
              {prefsError && (
                <p
                  role="alert"
                  className="mt-5 flex items-start gap-2 rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  {prefsError}
                </p>
              )}
              {prefsSaved && (
                <p
                  role="status"
                  className="mt-5 flex items-center gap-2 rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3 text-sm font-medium text-emerald-700 dark:text-emerald-300"
                >
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  Notification preferences saved.
                </p>
              )}

              <div className="mt-6 space-y-3">
                {DEFAULT_NOTIFICATIONS.map((item) => (
                  <div
                    key={item.id}
                    className="flex items-center justify-between gap-4 rounded-2xl border border-af-border bg-af-surface-2/40 p-4"
                  >
                    <div className="min-w-0">
                      <label htmlFor={`notify-${item.id}`} className="block cursor-pointer text-sm font-semibold text-af-ink">
                        {item.label}
                      </label>
                      <p className="mt-0.5 text-xs text-af-muted">{item.description}</p>
                    </div>
                    <Toggle
                      id={`notify-${item.id}`}
                      label={item.label}
                      checked={!!notifications[item.id]}
                      onChange={(checked) => updateNotification(item.id, checked)}
                    />
                  </div>
                ))}
              </div>

              <p className="mt-5 rounded-xl border border-af-border bg-af-surface-2/40 px-4 py-3 text-xs text-af-muted">
                {prefsSaving
                  ? 'Saving your preferences...'
                  : 'Changes are saved to your account and apply on every device.'}
              </p>
            </section>
          )}

          {activeTab === 'appearance' && (
            <section className="card p-5 sm:p-7">
              <h2 className="text-lg font-bold text-af-ink">Appearance</h2>
              <p className="mt-1 text-sm text-af-body">
                Choose your preferred colour scheme. It is saved on this device and applies instantly.
              </p>

              <div className="mt-6 grid gap-3 sm:grid-cols-3" role="radiogroup" aria-label="Colour theme">
                {THEME_OPTIONS.map((option) => {
                  const active = theme === option.value
                  return (
                    <button
                      key={option.value}
                      type="button"
                      role="radio"
                      aria-checked={active}
                      onClick={() => setTheme(option.value)}
                      className={cn(
                        'relative flex flex-col rounded-2xl border p-4 text-left transition-all',
                        active
                          ? 'border-af-primary bg-af-primary/5 shadow-af-sm ring-2 ring-af-primary/20'
                          : 'border-af-border bg-af-surface hover:border-af-primary/35 hover:bg-af-surface-2/50',
                      )}
                    >
                      {/* Mini theme preview */}
                      <span
                        className={cn(
                          'mb-3 flex h-20 w-full items-center justify-center overflow-hidden rounded-xl border',
                          option.value === 'dark'
                            ? 'border-slate-700 bg-slate-950'
                            : option.value === 'light'
                              ? 'border-slate-200 bg-slate-50'
                              : 'border-af-border-strong bg-gradient-to-r from-slate-50 to-slate-950',
                        )}
                      >
                        <LogoMark size={30} />
                      </span>
                      <span className="flex items-center justify-between">
                        <span className="flex items-center gap-2 text-sm font-semibold text-af-ink">
                          <option.icon className="h-4 w-4 text-af-primary" />
                          {option.label}
                        </span>
                        {active && (
                          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-af-primary text-af-on-primary">
                            <Check className="h-3 w-3 text-af-on-primary" strokeWidth={3} />
                          </span>
                        )}
                      </span>
                      <span className="mt-1 block text-xs text-af-muted">{option.description}</span>
                    </button>
                  )
                })}
              </div>

              <div className="mt-6 flex flex-col gap-3 rounded-2xl border border-af-border bg-af-surface-2/40 p-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <p className="text-sm font-semibold text-af-ink">Active theme</p>
                  <p className="text-xs text-af-muted">
                    Currently showing <span className="font-semibold text-af-primary">{resolvedTheme}</span> mode
                    {theme === 'system' ? ' (following your device)' : ''}.
                  </p>
                </div>
                <div className="flex gap-1.5">
                  <span className="h-6 w-6 rounded-lg bg-af-primary ring-1 ring-af-border" title="Primary" />
                  <span className="h-6 w-6 rounded-lg bg-af-accent ring-1 ring-af-border" title="Accent" />
                  <span className="h-6 w-6 rounded-lg bg-af-success ring-1 ring-af-border" title="Success" />
                  <span className="h-6 w-6 rounded-lg bg-af-warning ring-1 ring-af-border" title="Warning" />
                  <span className="h-6 w-6 rounded-lg bg-af-danger ring-1 ring-af-border" title="Danger" />
                </div>
              </div>

              <p className="mt-4 text-xs text-af-muted">
                Tip: you can also switch themes from the toggle in the navigation bar or account menu.
                <Link to="/dashboard" className="ml-1 font-semibold text-af-primary hover:underline">
                  Back to dashboard
                </Link>
              </p>
            </section>
          )}
        </div>
      </div>
    </div>
  )
}

export default Settings
