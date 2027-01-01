import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useInRouterContext, useLocation, useNavigate } from 'react-router-dom'
import { SafeLink as Link } from '@/components/SafeLink'
import {
  Filter,
  Inbox,
  Plus,
  RefreshCw,
  Search,
  X,
} from 'lucide-react'
import api from '@/lib/api'
import {
  PRIORITY_META,
  STATUS_OPTIONS,
  TYPE_META,
  cn,
  getApiError,
  priorityMeta,
  statusMeta,
  typeMeta,
} from '@/lib/utils'

type Ticket = {
  id: number
  title: string
  status: string
  priority: string
  ticket_type: string
  assignee_id: number | null
  reporter_id: number
  project_id?: number
}

const COLUMNS = [
  { id: 'TODO', title: 'To Do', dot: 'bg-slate-400', header: 'bg-slate-500/10 text-af-body', ring: 'ring-slate-500/20' },
  { id: 'IN_PROGRESS', title: 'In Progress', dot: 'bg-blue-500', header: 'bg-blue-500/10 text-blue-700 dark:text-blue-300', ring: 'ring-blue-500/25' },
  { id: 'IN_REVIEW', title: 'In Review', dot: 'bg-violet-500', header: 'bg-violet-500/10 text-violet-700 dark:text-violet-300', ring: 'ring-violet-500/25' },
  { id: 'TESTING', title: 'Testing', dot: 'bg-amber-500', header: 'bg-amber-500/10 text-amber-700 dark:text-amber-300', ring: 'ring-amber-500/25' },
  { id: 'DONE', title: 'Done', dot: 'bg-emerald-500', header: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300', ring: 'ring-emerald-500/25' },
  { id: 'BLOCKED', title: 'Blocked', dot: 'bg-rose-500', header: 'bg-rose-500/10 text-rose-700 dark:text-rose-300', ring: 'ring-rose-500/25' },
  { id: 'CANCELLED', title: 'Cancelled', dot: 'bg-slate-400', header: 'bg-slate-500/10 text-af-muted', ring: 'ring-slate-500/20' },
]

const selectClasses =
  'rounded-xl border border-af-border-strong bg-af-surface px-3 py-2 text-sm text-af-ink outline-none transition-all focus:border-af-primary focus:ring-4 focus:ring-af-primary/15'

/**
 * Router hooks throw when a page is rendered outside a Router (e.g. isolated
 * unit tests). These tiny wrappers fall back to plain browser navigation.
 * `inRouter` never changes for a mounted component, so hook order is stable.
 */
function useSafeNavigate() {
  const inRouter = useInRouterContext()
  const navigate = inRouter ? useNavigate() : null
  return useCallback(
    (to: string, options?: { replace?: boolean }) => {
      if (navigate) {
        navigate(to, options)
      } else if (typeof window !== 'undefined') {
        window.location.assign(to)
      }
    },
    [navigate],
  )
}

function useSafeSearch(): string {
  const inRouter = useInRouterContext()
  const location = inRouter ? useLocation() : null
  if (location) return location.search
  return typeof window !== 'undefined' ? window.location.search : ''
}

export default function Board() {
  const navigate = useSafeNavigate()
  const locationSearch = useSafeSearch()
  const projectFilter = useMemo(() => new URLSearchParams(locationSearch).get('project'), [locationSearch])
  const projectId = projectFilter ? Number(projectFilter) : null

  const [tickets, setTickets] = useState<Ticket[]>([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [typeFilter, setTypeFilter] = useState('ALL')
  const [priorityFilter, setPriorityFilter] = useState('ALL')
  const [showFilters, setShowFilters] = useState(false)
  const [dragOverColumn, setDragOverColumn] = useState<string | null>(null)
  const [draggingId, setDraggingId] = useState<number | null>(null)
  const requestSeq = useRef(0)

  const loadTickets = useCallback(async (showSpinner = false) => {
    const seq = ++requestSeq.current
    if (showSpinner) setRefreshing(true)
    try {
      const res = await api.get('/tickets/', {
        params: projectId && Number.isFinite(projectId) ? { project_id: projectId } : undefined,
      })
      if (seq !== requestSeq.current) return
      setTickets(Array.isArray(res?.data) ? res.data : [])
      setError('')
    } catch (err) {
      console.error(err)
      if (seq === requestSeq.current) setError(getApiError(err, 'Could not load tickets.'))
    } finally {
      if (seq === requestSeq.current) {
        setLoading(false)
        setRefreshing(false)
      }
    }
  }, [projectId])

  useEffect(() => {
    setLoading(true)
    loadTickets()
  }, [loadTickets])

  const clearProjectFilter = () => {
    navigate('/board', { replace: true })
  }

  const filteredTickets = useMemo(() => {
    const query = search.trim().toLowerCase()
    return tickets.filter((ticket) => {
      if (typeFilter !== 'ALL' && ticket.ticket_type !== typeFilter) return false
      if (priorityFilter !== 'ALL' && ticket.priority !== priorityFilter) return false
      if (query && !`${ticket.title} ${ticket.id}`.toLowerCase().includes(query)) return false
      return true
    })
  }, [tickets, search, typeFilter, priorityFilter])

  const columns = useMemo(
    () =>
      COLUMNS.map((column) => ({
        ...column,
        tickets: filteredTickets
          .filter((ticket) => ticket.status === column.id)
          .sort((a, b) => b.id - a.id),
      })),
    [filteredTickets],
  )

  const hasActiveFilters = search.trim() !== '' || typeFilter !== 'ALL' || priorityFilter !== 'ALL'

  const handleStatusChange = async (ticketId: number, newStatus: string) => {
    const previous = tickets
    const target = tickets.find((t) => t.id === ticketId)
    if (!target || target.status === newStatus) return

    // Optimistic update keeps drag-and-drop instant (O(N) array map).
    setTickets((current) =>
      current.map((t) => (t.id === ticketId ? { ...t, status: newStatus } : t)),
    )
    setError('')
    try {
      await api.put(`/tickets/${ticketId}`, { status: newStatus })
    } catch (err) {
      setTickets(previous)
      setError(getApiError(err, 'Could not move the ticket. Please try again.'))
    }
  }

  const resetFilters = () => {
    setSearch('')
    setTypeFilter('ALL')
    setPriorityFilter('ALL')
  }

  const totalVisible = filteredTickets.length

  return (
    <div className="animate-fade-in space-y-5">
      {/* Header */}
      <section className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-af-ink">Kanban Board</h1>
          <p className="mt-1 text-sm text-af-body">
            Drag tickets between stages or use the status menu on each card.
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-af-muted">
            <span>{tickets.length} ticket{tickets.length === 1 ? '' : 's'} in total</span>
            {hasActiveFilters && <span>· {totalVisible} shown</span>}
            {projectId && Number.isFinite(projectId) && (
              <span className="inline-flex items-center gap-1 rounded-full bg-af-primary/10 px-2.5 py-0.5 font-semibold text-af-primary ring-1 ring-af-primary/20">
                Project #{projectId}
                <button type="button" onClick={clearProjectFilter} aria-label="Clear project filter">
                  <X className="h-3 w-3" />
                </button>
              </span>
            )}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => loadTickets(true)}
            className="btn-outline !px-3.5 !py-2"
            aria-label="Refresh tickets"
          >
            <RefreshCw className={cn('h-4 w-4', refreshing && 'animate-spin')} />
            <span className="hidden sm:inline">Refresh</span>
          </button>
          <button
            type="button"
            onClick={() => setShowFilters((open) => !open)}
            className={cn('btn-outline !px-3.5 !py-2', showFilters && '!border-af-primary/50 !text-af-primary')}
            aria-expanded={showFilters}
          >
            <Filter className="h-4 w-4" />
            Filter
            {hasActiveFilters && <span className="h-1.5 w-1.5 rounded-full bg-af-primary" />}
          </button>
          <button
            type="button"
            onClick={() => navigate('/tickets/new')}
            className="btn-primary !px-4 !py-2"
          >
            <Plus className="h-4 w-4" />
            Add Ticket
          </button>
        </div>
      </section>

      {/* Filters */}
      {showFilters && (
        <section className="card grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative sm:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-af-muted" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by title or ticket ID…"
              aria-label="Search tickets"
              className="input !py-2 !pl-9 text-sm"
            />
          </div>
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            aria-label="Filter by type"
            className={selectClasses}
          >
            <option value="ALL">All types</option>
            {Object.entries(TYPE_META).map(([value, meta]) => (
              <option key={value} value={value}>{meta.label}</option>
            ))}
          </select>
          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            aria-label="Filter by priority"
            className={selectClasses}
          >
            <option value="ALL">All priorities</option>
            {Object.entries(PRIORITY_META).map(([value, meta]) => (
              <option key={value} value={value}>{meta.label}</option>
            ))}
          </select>
          {hasActiveFilters && (
            <div className="sm:col-span-2 lg:col-span-4">
              <button type="button" onClick={resetFilters} className="btn-ghost !px-2 text-xs text-af-primary">
                <X className="h-3.5 w-3.5" />
                Clear filters
              </button>
            </div>
          )}
        </section>
      )}

      {/* Feedback */}
      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300"
        >
          <span className="flex items-center gap-2">
            <X className="h-4 w-4" />
            {error}
          </span>
          <button type="button" onClick={() => loadTickets(true)} className="text-xs font-semibold underline">
            Retry
          </button>
        </div>
      )}

      {/* Global empty state: rendered once so the board never feels abandoned. */}
      {tickets.length === 0 && (
        <section className="card flex flex-col items-center justify-center px-6 py-10 text-center">
          <span className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-af-primary/10 text-af-primary">
            <Inbox className="h-7 w-7" />
          </span>
          <h2 className="text-lg font-bold text-af-ink">No tickets yet</h2>
          <p className="mt-1.5 max-w-md text-sm text-af-body">
            {loading
              ? 'Loading your board…'
              : 'Your board is ready. Create your first ticket and drag it through the stages as work progresses.'}
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-2">
            <Link to="/tickets/new" className="btn-primary !px-4 !py-2 text-sm">
              <Plus className="h-4 w-4" />
              Create your first ticket
            </Link>
            <Link to="/projects" className="btn-outline !px-4 !py-2 text-sm">
              Manage projects
            </Link>
          </div>
        </section>
      )}

      {/* Board columns */}
      <section className="flex gap-4 overflow-x-auto pb-3 hide-scrollbar" aria-label="Kanban columns">
        {columns.map((column) => (
          <div
            key={column.id}
            onDragOver={(e) => {
              e.preventDefault()
              setDragOverColumn(column.id)
            }}
            onDragLeave={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget as Node)) {
                setDragOverColumn((current) => (current === column.id ? null : current))
              }
            }}
            onDrop={(e) => {
              e.preventDefault()
              setDragOverColumn(null)
              const droppedId = Number(e.dataTransfer.getData('text/plain')) || draggingId
              setDraggingId(null)
              if (droppedId) handleStatusChange(droppedId, column.id)
            }}
            className={cn(
              'flex min-h-[440px] w-[300px] shrink-0 flex-col rounded-2xl border bg-af-surface-2/50 transition-all duration-200 sm:w-[320px]',
              dragOverColumn === column.id
                ? 'border-af-primary/60 bg-af-primary/5 shadow-af-glow'
                : 'border-af-border',
            )}
          >
            <div className="flex items-center justify-between gap-2 border-b border-af-border p-3">
              <div className="flex items-center gap-2.5">
                <span className={cn('flex h-8 w-8 items-center justify-center rounded-xl ring-1', column.header, column.ring)}>
                  <span className={cn('h-2 w-2 rounded-full', column.dot)} />
                </span>
                <h2 className="text-sm font-bold text-af-ink">{column.title}</h2>
              </div>
              <span className="inline-flex min-w-[28px] items-center justify-center rounded-full bg-af-surface px-2 py-0.5 text-xs font-semibold text-af-body ring-1 ring-af-border">
                {column.tickets.length}
              </span>
            </div>

            <div className="flex flex-1 flex-col gap-3 p-3">
              {column.tickets.length === 0 ? (
                <div className="flex flex-1 items-center justify-center rounded-xl border border-dashed border-af-border-strong/70 px-3 py-8 text-center text-xs text-af-muted">
                  Nothing here yet
                </div>
              ) : (
                column.tickets.map((ticket) => {
                  const type = typeMeta(ticket.ticket_type)
                  const priority = priorityMeta(ticket.priority)
                  return (
                    <article
                      key={ticket.id}
                      draggable
                      onDragStart={(e) => {
                        e.dataTransfer.setData('text/plain', String(ticket.id))
                        e.dataTransfer.effectAllowed = 'move'
                        setDraggingId(ticket.id)
                      }}
                      onDragEnd={() => {
                        setDraggingId(null)
                        setDragOverColumn(null)
                      }}
                      onClick={() => navigate(`/tickets/${ticket.id}`)}
                      className={cn(
                        'group cursor-grab rounded-xl border border-af-border bg-af-surface p-3.5 shadow-af-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-af-primary/35 hover:shadow-af-md active:cursor-grabbing',
                        draggingId === ticket.id && 'opacity-50',
                      )}
                    >
                      <div className="mb-2.5 flex items-center justify-between gap-2">
                        <span className={cn('inline-flex rounded-md px-2 py-0.5 text-[10px] font-bold ring-1', type.badge)}>
                          {type.label}
                        </span>
                        <span className={cn('inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1', priority.badge)}>
                          <span className={cn('h-1.5 w-1.5 rounded-full', priority.dot)} />
                          {priority.label}
                        </span>
                      </div>
                      <h3 className="mb-3 line-clamp-2 text-sm font-semibold leading-snug text-af-ink transition-colors group-hover:text-af-primary">
                        {ticket.title}
                      </h3>
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 font-mono text-[11px] text-af-muted">
                          <span className={cn('h-1.5 w-1.5 rounded-full', statusMeta(ticket.status).dot)} />
                          #{ticket.id}
                        </span>
                        <select
                          value={ticket.status}
                          onClick={(e) => e.stopPropagation()}
                          onChange={(e) => handleStatusChange(ticket.id, e.target.value)}
                          aria-label={`Move ticket #${ticket.id}`}
                          className="max-w-[110px] rounded-lg border border-af-border bg-af-surface-2/60 px-2 py-1 text-[11px] font-medium text-af-body outline-none transition-colors hover:border-af-primary/40 focus:border-af-primary"
                        >
                          {STATUS_OPTIONS.map((option) => (
                            <option key={option.value} value={option.value}>
                              {option.label}
                            </option>
                          ))}
                        </select>
                      </div>
                    </article>
                  )
                })
              )}
            </div>
          </div>
        ))}
      </section>
    </div>
  )
}
