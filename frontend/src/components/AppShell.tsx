import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  Bell,
  Check,
  Folder,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  Settings as SettingsIcon,
  Ticket as TicketIcon,
  X,
} from 'lucide-react'
import { Logo } from '@/components/Logo'
import { ThemeToggle } from '@/components/ThemeToggle'
import { useAuth } from '@/context/AuthContext'
import api from '@/lib/api'
import { cn, formatDateTime, initials } from '@/lib/utils'

type Notification = {
  id: number
  user_id: number
  title: string
  message?: string | null
  is_read: boolean
  created_at: string
}

const navItems = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/board', label: 'Kanban Board', icon: TicketIcon },
  { to: '/tickets/new', label: 'New Ticket', icon: Plus },
  { to: '/projects', label: 'Projects', icon: Folder },
  { to: '/sprints', label: 'Sprints', icon: Layers },
  { to: '/settings', label: 'Settings', icon: SettingsIcon },
]

const PAGE_TITLES: Record<string, string> = {
  '/dashboard': 'Dashboard',
  '/board': 'Kanban Board',
  '/tickets/new': 'New Ticket',
  '/projects': 'Projects',
  '/sprints': 'Sprints',
  '/settings': 'Settings',
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const { user, logout } = useAuth()

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center border-b border-af-border px-5">
        <Link
          to="/dashboard"
          onClick={onNavigate}
          aria-label="ApexFlow dashboard"
          className="rounded-xl focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-af-primary/20"
        >
          <Logo size={32} />
        </Link>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto p-3" aria-label="Main navigation">
        <p className="px-3 pb-2 pt-3 text-[11px] font-semibold uppercase tracking-wider text-af-muted">
          Workspace
        </p>
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/tickets/new' || item.to === '/sprints'}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                'group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all',
                isActive
                  ? 'bg-af-primary/10 text-af-primary shadow-af-sm ring-1 ring-af-primary/15'
                  : 'text-af-body hover:bg-af-surface-2 hover:text-af-ink',
              )
            }
          >
            {({ isActive }) => (
              <>
                <item.icon className={cn('h-[18px] w-[18px]', isActive ? 'text-af-primary' : 'text-af-muted group-hover:text-af-ink')} />
                {item.label}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-af-border p-3">
        <div className="mb-2 flex items-center gap-3 rounded-xl bg-af-surface-2/70 p-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-af-grad text-xs font-bold text-white shadow-af-sm">
            {initials(user?.name, 'U')}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-af-ink">{user?.name || 'ApexFlow user'}</p>
            <p className="truncate text-[11px] font-medium uppercase tracking-wider text-af-primary">
              {user?.role || 'MEMBER'}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={logout}
            className="btn-ghost flex-1 justify-start !px-3 text-rose-600 hover:bg-rose-500/10 hover:text-rose-600 dark:text-rose-400 dark:hover:text-rose-300"
          >
            <LogOut className="h-4 w-4" />
            Sign out
          </button>
          <ThemeToggle />
        </div>
      </div>
    </div>
  )
}

function NotificationBell() {
  const { user } = useAuth()
  const [notifications, setNotifications] = useState<Notification[]>([])
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const mounted = useRef(true)
  // Ids marked read by this session that a still-in-flight list refresh must not
  // flip back to unread when it resolves after the optimistic update.
  const locallyRead = useRef<Set<number>>(new Set())

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
    }
  }, [])

  const loadNotifications = useCallback(async () => {
    if (!user?.id) {
      setNotifications([])
      return
    }
    setLoading(true)
    try {
      const res = await api.get('/notifications/', { params: { user_id: user.id } })
      if (!mounted.current) return
      const fetched: Notification[] = Array.isArray(res?.data) ? res.data : []
      setNotifications(
        fetched.map((item) =>
          locallyRead.current.has(item.id) && !item.is_read ? { ...item, is_read: true } : item,
        ),
      )
      setError('')
    } catch {
      if (mounted.current) setError('Could not load notifications.')
    } finally {
      if (mounted.current) setLoading(false)
    }
  }, [user?.id])

  useEffect(() => {
    loadNotifications()
  }, [loadNotifications])

  const unreadCount = notifications.filter((item) => !item.is_read).length

  const toggleOpen = () => {
    const next = !open
    setOpen(next)
    if (next) loadNotifications()
  }

  const markRead = async (notification: Notification) => {
    if (notification.is_read) return
    const previous = notifications
    locallyRead.current.add(notification.id)
    setNotifications((current) =>
      current.map((item) => (item.id === notification.id ? { ...item, is_read: true } : item)),
    )
    setError('')
    try {
      await api.put(`/notifications/${notification.id}/read`)
    } catch {
      locallyRead.current.delete(notification.id)
      if (mounted.current) {
        setNotifications(previous)
        setError('Could not update the notification.')
      }
    }
  }

  const markAllRead = async () => {
    const unread = notifications.filter((item) => !item.is_read)
    if (unread.length === 0) return
    const previous = notifications
    unread.forEach((item) => locallyRead.current.add(item.id))
    setNotifications((current) => current.map((item) => ({ ...item, is_read: true })))
    setError('')
    try {
      await Promise.all(unread.map((item) => api.put(`/notifications/${item.id}/read`)))
    } catch {
      unread.forEach((item) => locallyRead.current.delete(item.id))
      if (mounted.current) {
        setNotifications(previous)
        setError('Could not mark all notifications as read.')
      }
    }
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={toggleOpen}
        aria-label={unreadCount > 0 ? `Notifications, ${unreadCount} unread` : 'Notifications'}
        aria-expanded={open}
        aria-haspopup="true"
        className="relative inline-flex h-9 w-9 items-center justify-center rounded-xl border border-af-border bg-af-surface text-af-body transition-colors hover:bg-af-surface-2 hover:text-af-ink"
      >
        <Bell className="h-[18px] w-[18px]" />
        {unreadCount > 0 && (
          <span className="absolute -right-1 -top-1 inline-flex min-w-[18px] items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold leading-[18px] text-white">
            {unreadCount > 9 ? '9+' : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Notifications panel"
          className="absolute right-0 top-11 z-50 w-[min(22rem,calc(100vw-2rem))] overflow-hidden rounded-2xl border border-af-border bg-af-surface shadow-af-lg"
        >
          <div className="flex items-center justify-between gap-2 border-b border-af-border px-4 py-3">
            <h2 className="text-sm font-bold text-af-ink">Notifications</h2>
            <button
              type="button"
              onClick={markAllRead}
              disabled={unreadCount === 0}
              className="text-[11px] font-semibold text-af-primary hover:underline disabled:cursor-default disabled:opacity-50"
            >
              Mark all as read
            </button>
          </div>

          {error && (
            <p role="alert" className="border-b border-rose-500/20 bg-rose-500/10 px-4 py-2 text-xs text-rose-700 dark:text-rose-300">
              {error}
            </p>
          )}

          <div className="max-h-80 overflow-y-auto">
            {loading && notifications.length === 0 ? (
              <p className="px-4 py-6 text-center text-xs text-af-muted">Loading notifications...</p>
            ) : notifications.length === 0 ? (
              <p className="px-4 py-6 text-center text-xs text-af-muted">You are all caught up.</p>
            ) : (
              <ul className="divide-y divide-af-border">
                {notifications.map((notification) => (
                  <li key={notification.id}>
                    <button
                      type="button"
                      onClick={() => markRead(notification)}
                      className={cn(
                        'flex w-full items-start gap-3 px-4 py-3 text-left transition-colors hover:bg-af-surface-2',
                        !notification.is_read && 'bg-af-primary/[0.04]',
                      )}
                    >
                      <span
                        className={cn(
                          'mt-1 flex h-5 w-5 shrink-0 items-center justify-center rounded-full',
                          notification.is_read
                            ? 'bg-af-surface-2 text-af-muted'
                            : 'bg-af-primary/15 text-af-primary',
                        )}
                      >
                        {notification.is_read ? <Check className="h-3 w-3" /> : <Bell className="h-3 w-3" />}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span
                          className={cn(
                            'block truncate text-sm',
                            notification.is_read ? 'font-medium text-af-body' : 'font-semibold text-af-ink',
                          )}
                        >
                          {notification.title}
                        </span>
                        {notification.message && (
                          <span className="mt-0.5 line-clamp-2 block text-xs text-af-muted">
                            {notification.message}
                          </span>
                        )}
                        <span className="mt-1 block text-[11px] text-af-muted">
                          {formatDateTime(notification.created_at)}
                        </span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="border-t border-af-border px-3 py-2">
            <Link
              to="/settings?tab=notifications"
              onClick={() => setOpen(false)}
              className="flex items-center justify-center rounded-lg px-3 py-2 text-xs font-semibold text-af-primary hover:bg-af-primary/5"
            >
              Notification preferences
            </Link>
          </div>
        </div>
      )}
    </div>
  )
}

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const { user } = useAuth()
  const location = useLocation()

  useEffect(() => {
    setMobileOpen(false)
  }, [location.pathname])

  const title = location.pathname.startsWith('/tickets/') && location.pathname !== '/tickets/new'
    ? 'Ticket details'
    : location.pathname.startsWith('/projects')
      ? 'Projects'
      : PAGE_TITLES[location.pathname] || 'ApexFlow'

  return (
    <div className="min-h-screen bg-af-bg text-af-ink">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 border-r border-af-border bg-af-surface lg:block">
        <SidebarContent />
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-slate-950/50 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="absolute inset-y-0 left-0 w-72 max-w-[85vw] border-r border-af-border bg-af-surface shadow-af-lg animate-fade-in">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation"
              className="absolute right-3 top-4 inline-flex h-9 w-9 items-center justify-center rounded-xl text-af-muted hover:bg-af-surface-2 hover:text-af-ink"
            >
              <X className="h-5 w-5" />
            </button>
            <SidebarContent onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <div className="lg:pl-64">
        {/* Top bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-af-border bg-af-surface/80 px-4 backdrop-blur-xl sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
              className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-af-border bg-af-surface text-af-ink lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="text-base font-semibold text-af-ink lg:text-lg">{title}</h1>
          </div>
          <div className="flex items-center gap-2 sm:gap-3">
            <NotificationBell key={location.pathname} />
            <Link to="/tickets/new" className="btn-primary !px-3.5 !py-2 text-xs sm:text-sm">
              <Plus className="h-4 w-4" />
              <span className="hidden sm:inline">New Ticket</span>
            </Link>
            <ThemeToggle className="lg:hidden" />
            <span
              className="hidden h-9 w-9 items-center justify-center rounded-full bg-af-grad text-xs font-bold text-white shadow-af-sm sm:inline-flex"
              title={user?.name || 'Account'}
            >
              {initials(user?.name, 'U')}
            </span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

export default AppShell
