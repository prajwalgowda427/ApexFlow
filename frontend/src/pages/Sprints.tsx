import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertCircle, CalendarRange, Plus, RefreshCw, Trash2 } from 'lucide-react'
import api from '@/lib/api'
import { cn, formatDate, getApiError } from '@/lib/utils'

type Project = {
  id: number
  name: string
  key: string
  description?: string | null
  is_archived?: boolean
}

type Sprint = {
  id: number
  project_id: number
  name: string
  goal?: string | null
  start_date?: string | null
  end_date?: string | null
  status?: string | null
  created_at?: string
}

const SPRINT_STATUSES = ['PLANNING', 'ACTIVE', 'CLOSED'] as const

const STATUS_STYLES: Record<string, string> = {
  PLANNING: 'bg-slate-500/10 text-af-body ring-slate-500/20',
  ACTIVE: 'bg-emerald-500/10 text-emerald-700 ring-emerald-500/25 dark:text-emerald-300',
  CLOSED: 'bg-violet-500/10 text-violet-700 ring-violet-500/25 dark:text-violet-300',
}

const selectClasses =
  'rounded-xl border border-af-border-strong bg-af-surface px-3 py-2 text-sm text-af-ink outline-none transition-all focus:border-af-primary focus:ring-4 focus:ring-af-primary/15'

function toIsoDate(value: string): string | null {
  if (!value) return null
  return `${value}T00:00:00Z`
}

function toDateInput(value?: string | null): string {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return date.toISOString().slice(0, 10)
}

export function Sprints() {
  const [projects, setProjects] = useState<Project[]>([])
  const [projectId, setProjectId] = useState<number | null>(null)
  const [sprints, setSprints] = useState<Sprint[]>([])
  const [loadingProjects, setLoadingProjects] = useState(true)
  const [loadingSprints, setLoadingSprints] = useState(false)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [actionMessage, setActionMessage] = useState('')

  // Create form
  const [name, setName] = useState('')
  const [goal, setGoal] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [status, setStatus] = useState<string>('PLANNING')
  const [creating, setCreating] = useState(false)
  const [busyId, setBusyId] = useState<number | null>(null)
  const requestSeq = useRef(0)

  useEffect(() => {
    let cancelled = false
    const loadProjects = async () => {
      try {
        const res = await api.get('/projects/')
        if (cancelled) return
        const list: Project[] = Array.isArray(res?.data) ? res.data : []
        setProjects(list)
        setProjectId((current) => {
          if (current && list.some((p) => p.id === current)) return current
          const requested = Number(new URLSearchParams(window.location.search).get('project'))
          if (requested && list.some((p) => p.id === requested)) return requested
          return list[0]?.id ?? null
        })
        setError('')
      } catch (err) {
        if (!cancelled) setError(getApiError(err, 'Could not load projects.'))
      } finally {
        if (!cancelled) setLoadingProjects(false)
      }
    }
    loadProjects()
    return () => {
      cancelled = true
    }
  }, [])

  const loadSprints = useCallback(async (selectedProjectId: number, showSpinner = false) => {
    const seq = ++requestSeq.current
    if (showSpinner) setLoadingSprints(true)
    try {
      const res = await api.get('/sprints/', { params: { project_id: selectedProjectId } })
      if (seq !== requestSeq.current) return
      setSprints(Array.isArray(res?.data) ? res.data : [])
    } catch (err) {
      if (seq === requestSeq.current) {
        setSprints([])
        setError(getApiError(err, 'Could not load sprints.'))
      }
    } finally {
      if (seq === requestSeq.current) setLoadingSprints(false)
    }
  }, [])

  useEffect(() => {
    if (!projectId) {
      setSprints([])
      return
    }
    setLoadingSprints(true)
    loadSprints(projectId)
  }, [projectId, loadSprints])

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    setActionError('')
    setActionMessage('')
    if (!projectId) {
      setActionError('Select a project first.')
      return
    }
    if (!name.trim()) {
      setActionError('Sprint name is required.')
      return
    }
    if (startDate && endDate && endDate < startDate) {
      setActionError('End date cannot be before the start date.')
      return
    }
    setCreating(true)
    try {
      const res = await api.post('/sprints/', {
        project_id: projectId,
        name: name.trim(),
        goal: goal.trim() || null,
        start_date: toIsoDate(startDate),
        end_date: toIsoDate(endDate),
        status,
      })
      const created: Sprint = res.data
      setSprints((current) => [created, ...current])
      setName('')
      setGoal('')
      setStartDate('')
      setEndDate('')
      setStatus('PLANNING')
      setActionMessage(`Sprint "${created.name}" created.`)
    } catch (err) {
      setActionError(getApiError(err, 'Could not create the sprint.'))
    } finally {
      setCreating(false)
    }
  }

  const updateSprintStatus = async (sprint: Sprint, nextStatus: string) => {
    if (nextStatus === sprint.status) return
    const previous = sprints
    setActionError('')
    setActionMessage('')
    setSprints((current) =>
      current.map((item) => (item.id === sprint.id ? { ...item, status: nextStatus } : item)),
    )
    setBusyId(sprint.id)
    try {
      const res = await api.put(`/sprints/${sprint.id}`, { status: nextStatus })
      if (res?.data && typeof res.data === 'object') {
        setSprints((current) =>
          current.map((item) => (item.id === sprint.id ? { ...item, ...res.data } : item)),
        )
      }
    } catch (err) {
      setSprints(previous)
      setActionError(getApiError(err, 'Could not update the sprint.'))
    } finally {
      setBusyId(null)
    }
  }

  const deleteSprint = async (sprint: Sprint) => {
    setActionError('')
    setActionMessage('')
    setBusyId(sprint.id)
    try {
      await api.delete(`/sprints/${sprint.id}`)
      setSprints((current) => current.filter((item) => item.id !== sprint.id))
      setActionMessage(`Sprint "${sprint.name}" deleted.`)
    } catch (err) {
      setActionError(getApiError(err, 'Could not delete the sprint.'))
    } finally {
      setBusyId(null)
    }
  }

  const selectedProject = projects.find((project) => project.id === projectId) || null

  return (
    <div className="mx-auto max-w-6xl animate-fade-in space-y-6">
      <section className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-af-ink">Sprints</h1>
          <p className="mt-1 text-sm text-af-body">
            Plan time-boxed iterations for your projects and track their status.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <div className="space-y-1">
            <label htmlFor="sprint-project" className="block text-[11px] font-semibold uppercase tracking-wider text-af-muted">
              Project
            </label>
            <select
              id="sprint-project"
              value={projectId ?? ''}
              onChange={(e) => setProjectId(e.target.value ? Number(e.target.value) : null)}
              className={cn(selectClasses, 'min-w-[200px]')}
              disabled={projects.length === 0}
            >
              {projects.length === 0 && <option value="">No projects</option>}
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name} ({project.key})
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            onClick={() => projectId && loadSprints(projectId, true)}
            disabled={!projectId || loadingSprints}
            className="btn-outline !px-3.5 !py-2"
            aria-label="Refresh sprints"
          >
            <RefreshCw className={cn('h-4 w-4', loadingSprints && 'animate-spin')} />
            <span className="hidden sm:inline">Refresh</span>
          </button>
        </div>
      </section>

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300"
        >
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {loadingProjects ? (
        <div className="card h-40 animate-pulse" />
      ) : projects.length === 0 ? (
        <section className="card flex flex-col items-center px-6 py-12 text-center">
          <span className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-af-primary/10 text-af-primary">
            <CalendarRange className="h-7 w-7" />
          </span>
          <h2 className="text-lg font-bold text-af-ink">No projects yet</h2>
          <p className="mt-1.5 max-w-md text-sm text-af-body">
            Create a project first, then come back to plan its sprints.
          </p>
          <Link to="/projects" className="btn-primary mt-5 !px-4 !py-2 text-sm">
            Go to Projects
          </Link>
        </section>
      ) : (
        <div className="grid gap-5 lg:grid-cols-[360px_1fr]">
          <section className="card h-fit p-5 sm:p-6">
            <h2 className="flex items-center gap-2 text-base font-bold text-af-ink">
              <Plus className="h-4 w-4 text-af-primary" />
              New sprint
            </h2>
            <p className="mt-1 text-xs text-af-muted">
              {selectedProject ? `Creating in ${selectedProject.name}.` : 'Select a project to add a sprint.'}
            </p>

            <form onSubmit={handleCreate} noValidate className="mt-4 space-y-4">
              {actionError && (
                <p
                  role="alert"
                  className="flex items-start gap-2 rounded-xl border border-rose-500/25 bg-rose-500/10 px-3 py-2.5 text-xs text-rose-700 dark:text-rose-300"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  {actionError}
                </p>
              )}
              {actionMessage && (
                <p
                  role="status"
                  className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-3 py-2.5 text-xs font-medium text-emerald-700 dark:text-emerald-300"
                >
                  {actionMessage}
                </p>
              )}

              <div className="space-y-1.5">
                <label htmlFor="sprint-name" className="label">
                  Sprint name
                </label>
                <input
                  id="sprint-name"
                  type="text"
                  maxLength={100}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Sprint 1"
                  className="input !py-2.5 text-sm"
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="sprint-goal" className="label">
                  Goal
                </label>
                <textarea
                  id="sprint-goal"
                  rows={3}
                  maxLength={2000}
                  value={goal}
                  onChange={(e) => setGoal(e.target.value)}
                  placeholder="What should this sprint achieve?"
                  className="input resize-none !py-2.5 text-sm"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label htmlFor="sprint-start" className="label">
                    Start date
                  </label>
                  <input
                    id="sprint-start"
                    type="date"
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    className="input !py-2.5 text-sm"
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="sprint-end" className="label">
                    End date
                  </label>
                  <input
                    id="sprint-end"
                    type="date"
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    className="input !py-2.5 text-sm"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="sprint-status" className="label">
                  Initial status
                </label>
                <select
                  id="sprint-status"
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                  className={cn(selectClasses, 'w-full')}
                >
                  {SPRINT_STATUSES.map((option) => (
                    <option key={option} value={option}>
                      {option.charAt(0) + option.slice(1).toLowerCase()}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="submit"
                disabled={creating || !projectId}
                className="btn-primary w-full !py-2.5 text-sm"
              >
                {creating ? 'Creating...' : 'Create sprint'}
              </button>
              <p className="text-[11px] text-af-muted">
                Creating, updating and deleting sprints requires a project manager/admin role.
              </p>
            </form>
          </section>

          <section className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-bold text-af-ink">
                {selectedProject ? `${selectedProject.name} sprints` : 'Sprints'}
              </h2>
              <span className="text-xs text-af-muted">
                {sprints.length} sprint{sprints.length === 1 ? '' : 's'}
              </span>
            </div>

            {loadingSprints ? (
              <div className="card h-32 animate-pulse" />
            ) : sprints.length === 0 ? (
              <div className="card flex flex-col items-center px-6 py-10 text-center">
                <CalendarRange className="mb-3 h-7 w-7 text-af-muted/70" />
                <p className="text-sm font-semibold text-af-ink">No sprints yet</p>
                <p className="mt-1 text-xs text-af-muted">
                  Create the first sprint for {selectedProject?.name || 'this project'} using the form.
                </p>
              </div>
            ) : (
              <ul className="space-y-3">
                {sprints.map((sprint) => {
                  const badgeClass =
                    STATUS_STYLES[sprint.status || 'PLANNING'] || STATUS_STYLES.PLANNING
                  const busy = busyId === sprint.id
                  return (
                    <li key={sprint.id} className="card p-4 sm:p-5">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="text-base font-bold text-af-ink">{sprint.name}</h3>
                            <span
                              className={cn(
                                'inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide ring-1',
                                badgeClass,
                              )}
                            >
                              {(sprint.status || 'PLANNING').toLowerCase()}
                            </span>
                          </div>
                          {sprint.goal && (
                            <p className="mt-1.5 text-sm leading-relaxed text-af-body">{sprint.goal}</p>
                          )}
                          <p className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-af-muted">
                            <span className="inline-flex items-center gap-1.5">
                              <CalendarRange className="h-3.5 w-3.5" />
                              {sprint.start_date ? formatDate(sprint.start_date) : 'No start date'}
                              {' → '}
                              {sprint.end_date ? formatDate(sprint.end_date) : 'No end date'}
                            </span>
                            <span className="font-mono">Sprint #{sprint.id}</span>
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <label htmlFor={`sprint-status-${sprint.id}`} className="sr-only">
                            Status for {sprint.name}
                          </label>
                          <select
                            id={`sprint-status-${sprint.id}`}
                            value={sprint.status || 'PLANNING'}
                            disabled={busy}
                            onChange={(e) => updateSprintStatus(sprint, e.target.value)}
                            className="rounded-lg border border-af-border bg-af-surface px-2 py-1.5 text-xs font-medium text-af-body outline-none focus:border-af-primary disabled:opacity-60"
                          >
                            {SPRINT_STATUSES.map((option) => (
                              <option key={option} value={option}>
                                {option.charAt(0) + option.slice(1).toLowerCase()}
                              </option>
                            ))}
                          </select>
                          <button
                            type="button"
                            onClick={() => deleteSprint(sprint)}
                            disabled={busy}
                            aria-label={`Delete ${sprint.name}`}
                            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-rose-500/25 bg-rose-500/5 text-rose-600 transition-colors hover:bg-rose-500/10 disabled:opacity-60 dark:text-rose-300"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                    </li>
                  )
                })}
              </ul>
            )}
          </section>
        </div>
      )}
    </div>
  )
}

export default Sprints
