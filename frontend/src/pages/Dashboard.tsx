import React, { useEffect, useMemo, useState } from 'react'
import { SafeLink as Link } from '@/components/SafeLink'
import {
  Activity,
  AlertCircle,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  ClipboardList,
  Folder,
  Inbox,
  LayoutDashboard,
  Plus,
  Settings as SettingsIcon,
  Ticket as TicketIcon,
  TrendingUp,
} from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import api from '@/lib/api'
import { formatDate, priorityMeta, statusMeta, typeMeta } from '@/lib/utils'

type Ticket = {
  id: number
  title: string
  status: string
  priority: string
  ticket_type: string
  project_id: number
  created_at?: string
}

const STAT_STYLES = [
  {
    label: 'Total Tickets',
    icon: ClipboardList,
    tile: 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-300',
    accent: 'from-indigo-500 to-violet-500',
  },
  {
    label: 'Open Tickets',
    icon: TicketIcon,
    tile: 'bg-amber-500/10 text-amber-600 dark:text-amber-300',
    accent: 'from-amber-500 to-orange-500',
  },
  {
    label: 'High Priority',
    icon: AlertCircle,
    tile: 'bg-rose-500/10 text-rose-600 dark:text-rose-300',
    accent: 'from-rose-500 to-red-500',
  },
  {
    label: 'Bug Tickets',
    icon: Activity,
    tile: 'bg-cyan-500/10 text-cyan-600 dark:text-cyan-300',
    accent: 'from-cyan-500 to-sky-500',
  },
]

const QUICK_ACTIONS = [
  {
    to: '/board',
    label: 'Kanban Board',
    hint: 'Drag tickets across stages',
    icon: LayoutDashboard,
    tile: 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-300',
  },
  {
    to: '/tickets/new',
    label: 'New Ticket',
    hint: 'Log a story, incident or bug',
    icon: Plus,
    tile: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-300',
  },
  {
    to: '/projects',
    label: 'Projects',
    hint: 'Organize work by team',
    icon: Folder,
    tile: 'bg-violet-500/10 text-violet-600 dark:text-violet-300',
  },
  {
    to: '/settings',
    label: 'Settings',
    hint: 'Profile, security & theme',
    icon: SettingsIcon,
    tile: 'bg-amber-500/10 text-amber-600 dark:text-amber-300',
  },
]

export default function Dashboard() {
  const { user } = useAuth()
  const [tickets, setTickets] = useState<Ticket[]>([])
  const [loading, setLoading] = useState(true)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let active = true
    const fetchDashboard = async () => {
      try {
        const res = await api.get('/tickets/')
        if (active) setTickets(Array.isArray(res?.data) ? res.data : [])
      } catch (err) {
        console.error(err)
        if (active) setFailed(true)
      } finally {
        if (active) setLoading(false)
      }
    }
    fetchDashboard()
    return () => {
      active = false
    }
  }, [])

  // Single O(N) pass over the fetched tickets for every derived number.
  const summary = useMemo(() => {
    let open = 0
    let high = 0
    let bugs = 0
    const byStatus: Record<string, number> = {}
    for (const ticket of tickets) {
      if (ticket.status !== 'DONE' && ticket.status !== 'CANCELLED') open += 1
      if (ticket.priority === 'HIGH' || ticket.priority === 'CRITICAL' || ticket.priority === 'BLOCKER') high += 1
      if (ticket.ticket_type === 'BUG') bugs += 1
      byStatus[ticket.status] = (byStatus[ticket.status] || 0) + 1
    }
    const done = byStatus.DONE || 0
    const completion = tickets.length ? Math.round((done / tickets.length) * 100) : 0
    return { open, high, bugs, byStatus, done, completion }
  }, [tickets])

  const stats = [
    { ...STAT_STYLES[0], value: tickets.length, hint: 'All time' },
    { ...STAT_STYLES[1], value: summary.open, hint: 'Awaiting completion' },
    { ...STAT_STYLES[2], value: summary.high, hint: 'High, critical & blocker' },
    { ...STAT_STYLES[3], value: summary.bugs, hint: 'QA & defect tracking' },
  ]

  const recentTickets = tickets.slice(0, 6)

  const statusRows = [
    { key: 'TODO', label: 'To Do' },
    { key: 'IN_PROGRESS', label: 'In Progress' },
    { key: 'IN_REVIEW', label: 'In Review' },
    { key: 'TESTING', label: 'Testing' },
    { key: 'DONE', label: 'Done' },
  ].map((row) => {
    const count = summary.byStatus[row.key] || 0
    const total = tickets.length || 1
    return { ...row, count, pct: Math.round((count / total) * 100), meta: statusMeta(row.key) }
  })

  return (
    <div className="animate-fade-in space-y-6">
      {/* Welcome banner */}
      <section className="relative overflow-hidden rounded-3xl border border-af-border bg-af-surface p-6 shadow-af-sm sm:p-8">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-20 -top-24 h-72 w-72 rounded-full bg-af-primary/15 blur-[80px]"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-24 right-40 h-56 w-56 rounded-full bg-cyan-400/10 blur-[70px]"
        />
        <div className="relative flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <span className="eyebrow">
              <TrendingUp className="h-3.5 w-3.5" />
              Workspace overview
            </span>
            <h1 className="mt-4 text-2xl font-extrabold tracking-tight text-af-ink sm:text-3xl">
              Dashboard
            </h1>
            <p className="mt-2 max-w-xl text-sm text-af-body sm:text-base">
              Welcome back, <span className="font-semibold text-af-ink">{user?.name || 'there'}</span>.
              {' '}Here is what is moving across your projects today.
            </p>
            <div className="mt-4 flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center rounded-full bg-af-primary/10 px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wider text-af-primary ring-1 ring-af-primary/20">
                {user?.role || 'MEMBER'}
              </span>
              <span className="text-xs text-af-muted">
                {summary.done} of {tickets.length} tickets completed ({summary.completion}%)
              </span>
            </div>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <Link to="/board" className="btn-outline">
              <LayoutDashboard className="h-4 w-4" />
              View board
            </Link>
            <Link to="/projects?new=1" className="btn-primary">
              <Folder className="h-4 w-4" />
              New Project
            </Link>
          </div>
        </div>
      </section>

      {/* Stats */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((stat) => (
          <div
            key={stat.label}
            className="card group relative overflow-hidden p-5 transition-all duration-300 hover:-translate-y-0.5 hover:shadow-af-md"
          >
            <div
              aria-hidden="true"
              className={`absolute inset-x-0 top-0 h-1 bg-gradient-to-r ${stat.accent} opacity-70`}
            />
            <div className="flex items-start justify-between">
              <span className={`icon-tile !h-11 !w-11 ${stat.tile}`}>
                <stat.icon className="h-5 w-5" />
              </span>
              <span className="text-[11px] font-medium text-af-muted">{stat.hint}</span>
            </div>
            <p className="mt-4 text-3xl font-extrabold tracking-tight text-af-ink">
              {loading ? <span className="inline-block h-8 w-14 animate-pulse rounded-lg bg-af-surface-2" /> : stat.value}
            </p>
            <p className="mt-1 text-sm font-medium text-af-muted">{stat.label}</p>
          </div>
        ))}
      </section>

      {/* Quick actions */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {QUICK_ACTIONS.map((action) => (
          <Link
            key={action.label}
            to={action.to}
            className="card group flex items-center gap-4 p-4 transition-all duration-300 hover:-translate-y-0.5 hover:border-af-primary/35 hover:shadow-af-md"
          >
            <span className={`icon-tile ${action.tile}`}>
              <action.icon className="h-5 w-5" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-semibold text-af-ink">{action.label}</span>
              <span className="block truncate text-xs text-af-muted">{action.hint}</span>
            </span>
            <ArrowUpRight className="h-4 w-4 shrink-0 text-af-muted transition-all group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-af-primary" />
          </Link>
        ))}
      </section>

      <div className="grid gap-5 xl:grid-cols-3">
        {/* Recent tickets */}
        <section className="card overflow-hidden xl:col-span-2">
          <div className="flex items-center justify-between gap-3 border-b border-af-border px-5 py-4 sm:px-6">
            <div>
              <h2 className="text-base font-bold text-af-ink sm:text-lg">Recent Tickets</h2>
              <p className="text-xs text-af-muted">Latest activity across all projects</p>
            </div>
            <Link
              to="/board"
              className="inline-flex items-center gap-1 text-sm font-semibold text-af-primary hover:underline"
            >
              View all
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="border-b border-af-border bg-af-surface-2/50">
                  <th className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-af-muted sm:px-6">Ticket</th>
                  <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-af-muted">Type</th>
                  <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-af-muted">Status</th>
                  <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-af-muted">Priority</th>
                  <th className="hidden px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-af-muted md:table-cell">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-af-border">
                {loading ? (
                  Array.from({ length: 4 }).map((_, idx) => (
                    <tr key={idx}>
                      <td colSpan={5} className="px-6 py-4">
                        <div className="h-4 w-full animate-pulse rounded bg-af-surface-2" />
                      </td>
                    </tr>
                  ))
                ) : recentTickets.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-6 py-14 text-center">
                      <span className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-af-surface-2 text-af-muted">
                        <Inbox className="h-6 w-6" />
                      </span>
                      <p className="text-sm font-semibold text-af-ink">
                        {failed ? 'Unable to load tickets right now' : 'No tickets yet'}
                      </p>
                      <p className="mx-auto mt-1 max-w-xs text-xs text-af-muted">
                        {failed
                          ? 'Please refresh the page or try again in a moment.'
                          : 'Create your first ticket and it will show up here.'}
                      </p>
                      {!failed && (
                        <Link to="/tickets/new" className="btn-primary mx-auto mt-4 !px-4 !py-2 text-xs">
                          <Plus className="h-3.5 w-3.5" />
                          Create your first ticket
                        </Link>
                      )}
                    </td>
                  </tr>
                ) : (
                  recentTickets.map((ticket) => {
                    const status = statusMeta(ticket.status)
                    const priority = priorityMeta(ticket.priority)
                    const type = typeMeta(ticket.ticket_type)
                    return (
                      <tr key={ticket.id} className="group transition-colors hover:bg-af-surface-2/60">
                        <td className="max-w-[260px] px-5 py-3.5 sm:px-6">
                          <Link to={`/tickets/${ticket.id}`} className="block">
                            <span className="flex items-center gap-1.5 text-sm font-semibold text-af-ink group-hover:text-af-primary">
                              <span className="shrink-0 font-mono text-xs text-af-muted">#{ticket.id}</span>
                              <span className="truncate">{ticket.title}</span>
                            </span>
                          </Link>
                        </td>
                        <td className="px-4 py-3.5">
                          <span className={`inline-flex rounded-md px-2 py-0.5 text-[11px] font-bold ring-1 ${type.badge}`}>
                            {type.label}
                          </span>
                        </td>
                        <td className="px-4 py-3.5">
                          <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold ring-1 ${status.badge}`}>
                            <span className={`h-1.5 w-1.5 rounded-full ${status.dot}`} />
                            {status.label}
                          </span>
                        </td>
                        <td className="px-4 py-3.5">
                          <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold ring-1 ${priority.badge}`}>
                            <span className={`h-1.5 w-1.5 rounded-full ${priority.dot}`} />
                            {priority.label}
                          </span>
                        </td>
                        <td className="hidden px-4 py-3.5 text-xs text-af-muted md:table-cell">
                          {formatDate(ticket.created_at)}
                        </td>
                      </tr>
                    )
                  })
                )}
              </tbody>
            </table>
          </div>
        </section>

        {/* Status breakdown */}
        <section className="card p-5 sm:p-6">
          <div className="mb-5 flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-af-ink sm:text-lg">Workflow Overview</h2>
              <p className="text-xs text-af-muted">Tickets by stage</p>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full bg-af-success/10 px-2.5 py-1 text-[11px] font-semibold text-af-success">
              <CheckCircle2 className="h-3 w-3" />
              {summary.completion}%
            </span>
          </div>
          <div className="space-y-4">
            {statusRows.map((row) => (
              <div key={row.key}>
                <div className="mb-1.5 flex items-center justify-between text-sm">
                  <span className="flex items-center gap-2 font-medium text-af-body">
                    <span className={`h-2 w-2 rounded-full ${row.meta.dot}`} />
                    {row.label}
                  </span>
                  <span className="tabular-nums text-xs font-semibold text-af-ink">
                    {row.count}
                    <span className="ml-1 font-normal text-af-muted">({row.pct}%)</span>
                  </span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-af-surface-2">
                  <div
                    className="h-full rounded-full bg-af-grad transition-all duration-700"
                    style={{ width: `${row.pct}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
          <div className="mt-6 rounded-2xl border border-af-border bg-af-surface-2/60 p-4">
            <p className="flex items-center gap-2 text-xs font-semibold text-af-ink">
              <TrendingUp className="h-4 w-4 text-af-primary" />
              Keep the flow going
            </p>
            <p className="mt-1.5 text-xs leading-relaxed text-af-muted">
              {tickets.length === 0
                ? 'Create a project, add your first ticket and drag it across the board as work progresses.'
                : summary.open === 0
                  ? 'Every ticket is complete. Great work — time to plan the next sprint.'
                  : `${summary.open} ticket${summary.open === 1 ? '' : 's'} still open. Open the board to keep them moving.`}
            </p>
            <Link to="/board" className="btn-outline mt-3 w-full !py-2 text-xs">
              Open board
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </section>
      </div>
    </div>
  )
}
