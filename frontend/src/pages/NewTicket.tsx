import React, { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertCircle, ArrowLeft, Bug, Folder, Send, Ticket } from 'lucide-react'
import api from '@/lib/api'
import { STATUS_OPTIONS, cn, getApiError } from '@/lib/utils'

type Project = {
  id: number
  name: string
  key: string
}

const TYPE_OPTIONS = [
  { value: 'DEV', label: 'Developer story', hint: 'Feature, task or enhancement' },
  { value: 'IT', label: 'IT incident', hint: 'Service request or outage' },
  { value: 'BUG', label: 'QA bug', hint: 'Defect with severity' },
]

const PRIORITY_OPTIONS = [
  { value: 'LOW', label: 'Low' },
  { value: 'MEDIUM', label: 'Medium' },
  { value: 'HIGH', label: 'High' },
  { value: 'CRITICAL', label: 'Critical' },
  { value: 'BLOCKER', label: 'Blocker' },
]

const SEVERITY_OPTIONS = ['Trivial', 'Minor', 'Major', 'Critical', 'Blocker']

const fieldClasses = 'input !py-2.5 text-sm'

export function NewTicket() {
  const navigate = useNavigate()
  const [projects, setProjects] = useState<Project[]>([])
  const [loadingProjects, setLoadingProjects] = useState(true)
  const [projectsError, setProjectsError] = useState('')

  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [projectId, setProjectId] = useState('')
  const [ticketType, setTicketType] = useState('DEV')
  const [status, setStatus] = useState('TODO')
  const [priority, setPriority] = useState('MEDIUM')
  const [severity, setSeverity] = useState('Major')
  const [storyPoints, setStoryPoints] = useState('')
  const [dueDate, setDueDate] = useState('')

  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    let active = true
    const loadProjects = async () => {
      try {
        const res = await api.get('/projects/')
        const list: Project[] = Array.isArray(res?.data) ? res.data : []
        if (!active) return
        setProjects(list)
        if (list.length > 0) setProjectId((current) => current || String(list[0].id))
      } catch (err) {
        if (active) setProjectsError(getApiError(err, 'Could not load your projects.'))
      } finally {
        if (active) setLoadingProjects(false)
      }
    }
    loadProjects()
    return () => {
      active = false
    }
  }, [])

  const selectedProject = useMemo(
    () => projects.find((project) => String(project.id) === projectId),
    [projects, projectId],
  )

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!title.trim()) {
      setError('Please enter a ticket title.')
      return
    }
    if (!projectId) {
      setError('Please choose a project for this ticket.')
      return
    }
    setSubmitting(true)
    try {
      const payload: Record<string, unknown> = {
        title: title.trim(),
        description: description.trim() || null,
        project_id: Number(projectId),
        ticket_type: ticketType,
        status,
        priority,
      }
      if (ticketType === 'BUG') payload.severity = severity
      if (storyPoints !== '') payload.story_points = Number(storyPoints)
      if (dueDate) payload.due_date = `${dueDate}T00:00:00Z`

      const res = await api.post('/tickets/', payload)
      const createdId = res?.data?.id
      navigate(createdId ? `/tickets/${createdId}` : '/board', { replace: true })
    } catch (err) {
      setError(getApiError(err, 'Could not create the ticket. Please try again.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-5xl animate-fade-in space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link
            to="/board"
            className="mb-3 inline-flex items-center gap-1.5 text-xs font-semibold text-af-muted transition-colors hover:text-af-primary"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to board
          </Link>
          <h1 className="text-2xl font-extrabold tracking-tight text-af-ink">New Ticket</h1>
          <p className="mt-1 text-sm text-af-body">
            Capture an IT incident, developer story or QA bug and route it to the right project.
          </p>
        </div>
        {selectedProject && (
          <span className="inline-flex w-fit items-center gap-2 rounded-full border border-af-border bg-af-surface px-3.5 py-1.5 text-xs font-semibold text-af-body shadow-af-sm">
            <Folder className="h-3.5 w-3.5 text-af-primary" />
            {selectedProject.key}
            <span className="font-normal text-af-muted">· {selectedProject.name}</span>
          </span>
        )}
      </div>

      {!loadingProjects && projects.length === 0 && (
        <div className="card flex flex-col items-center px-6 py-12 text-center">
          <span className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-af-primary/10 text-af-primary">
            <Folder className="h-7 w-7" />
          </span>
          <h2 className="text-lg font-bold text-af-ink">Create a project first</h2>
          <p className="mt-1.5 max-w-md text-sm text-af-body">
            Tickets belong to a project. Set one up in a few seconds, then come back to add your first ticket.
          </p>
          {projectsError && <p className="mt-2 text-xs text-rose-500">{projectsError}</p>}
          <Link to="/projects?new=1" className="btn-primary mt-5">
            <Folder className="h-4 w-4" />
            New Project
          </Link>
        </div>
      )}

      {(loadingProjects || projects.length > 0) && (
        <form onSubmit={handleSubmit} noValidate className="grid gap-6 lg:grid-cols-3">
          {/* Main fields */}
          <div className="space-y-6 lg:col-span-2">
            <section className="card space-y-5 p-5 sm:p-6">
              <div className="flex items-center gap-2.5">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-af-primary/10 text-af-primary">
                  <Ticket className="h-4 w-4" />
                </span>
                <h2 className="text-base font-bold text-af-ink">Ticket details</h2>
              </div>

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
                <label htmlFor="ticket-title" className="label">
                  Title
                </label>
                <input
                  id="ticket-title"
                  name="title"
                  type="text"
                  required
                  maxLength={200}
                  placeholder="e.g. Checkout total is wrong when retrying a card payment"
                  className={fieldClasses}
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                />
                <p className="text-xs text-af-muted">{title.length}/200 characters</p>
              </div>

              <div className="space-y-2">
                <label htmlFor="ticket-description" className="label">
                  Description
                </label>
                <textarea
                  id="ticket-description"
                  name="description"
                  rows={6}
                  maxLength={5000}
                  placeholder="Add context, steps to reproduce, acceptance criteria or links…"
                  className="input resize-y !py-3 text-sm"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </div>

              <div className="space-y-2">
                <label htmlFor="ticket-project" className="label">
                  Project
                </label>
                {loadingProjects ? (
                  <div className="h-11 w-full animate-pulse rounded-xl bg-af-surface-2" />
                ) : (
                  <select
                    id="ticket-project"
                    name="project"
                    required
                    className={fieldClasses}
                    value={projectId}
                    onChange={(e) => setProjectId(e.target.value)}
                  >
                    {projects.map((project) => (
                      <option key={project.id} value={project.id}>
                        {project.key} · {project.name}
                      </option>
                    ))}
                  </select>
                )}
              </div>
            </section>

            <section className="card space-y-4 p-5 sm:p-6">
              <div className="flex items-center gap-2.5">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-af-primary/10 text-af-primary">
                  <Bug className="h-4 w-4" />
                </span>
                <h2 className="text-base font-bold text-af-ink">Ticket type</h2>
              </div>
              <div className="grid gap-3 sm:grid-cols-3" role="radiogroup" aria-label="Ticket type">
                {TYPE_OPTIONS.map((option) => {
                  const active = ticketType === option.value
                  return (
                    <button
                      key={option.value}
                      type="button"
                      role="radio"
                      aria-checked={active}
                      onClick={() => setTicketType(option.value)}
                      className={cn(
                        'rounded-2xl border p-4 text-left transition-all',
                        active
                          ? 'border-af-primary bg-af-primary/5 shadow-af-sm ring-2 ring-af-primary/20'
                          : 'border-af-border bg-af-surface hover:border-af-primary/35 hover:bg-af-surface-2/60',
                      )}
                    >
                      <span className="flex items-center justify-between">
                        <span className={cn('text-sm font-bold', active ? 'text-af-primary' : 'text-af-ink')}>
                          {option.label}
                        </span>
                        <span
                          className={cn(
                            'flex h-4 w-4 items-center justify-center rounded-full border-2',
                            active ? 'border-af-primary' : 'border-af-border-strong',
                          )}
                        >
                          {active && <span className="h-2 w-2 rounded-full bg-af-primary" />}
                        </span>
                      </span>
                      <span className="mt-1 block text-xs text-af-muted">{option.hint}</span>
                    </button>
                  )
                })}
              </div>
              {ticketType === 'BUG' && (
                <div className="space-y-2 border-t border-af-border pt-4">
                  <label htmlFor="ticket-severity" className="label">
                    Severity
                  </label>
                  <select
                    id="ticket-severity"
                    name="severity"
                    className={fieldClasses}
                    value={severity}
                    onChange={(e) => setSeverity(e.target.value)}
                  >
                    {SEVERITY_OPTIONS.map((option) => (
                      <option key={option} value={option}>{option}</option>
                    ))}
                  </select>
                </div>
              )}
            </section>
          </div>

          {/* Sidebar fields */}
          <div className="space-y-6">
            <section className="card space-y-4 p-5">
              <h2 className="text-base font-bold text-af-ink">Triage</h2>

              <div className="space-y-2">
                <label htmlFor="ticket-status" className="label">
                  Status
                </label>
                <select
                  id="ticket-status"
                  name="status"
                  className={fieldClasses}
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                >
                  {STATUS_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>{option.label}</option>
                  ))}
                </select>
              </div>

              <div className="space-y-2">
                <label htmlFor="ticket-priority" className="label">
                  Priority
                </label>
                <select
                  id="ticket-priority"
                  name="priority"
                  className={fieldClasses}
                  value={priority}
                  onChange={(e) => setPriority(e.target.value)}
                >
                  {PRIORITY_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>{option.label}</option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-2">
                  <label htmlFor="ticket-points" className="label">
                    Story points
                  </label>
                  <input
                    id="ticket-points"
                    name="story_points"
                    type="number"
                    min={0}
                    max={100}
                    step={1}
                    placeholder="e.g. 3"
                    className={fieldClasses}
                    value={storyPoints}
                    onChange={(e) => setStoryPoints(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <label htmlFor="ticket-due" className="label">
                    Due date
                  </label>
                  <input
                    id="ticket-due"
                    name="due_date"
                    type="date"
                    className={fieldClasses}
                    value={dueDate}
                    onChange={(e) => setDueDate(e.target.value)}
                  />
                </div>
              </div>
            </section>

            <section className="card space-y-3 p-5">
              <button type="submit" disabled={submitting || loadingProjects} className="btn-primary w-full !py-3">
                {submitting ? (
                  <>
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                    Creating ticket...
                  </>
                ) : (
                  <>
                    <Send className="h-4 w-4" />
                    Create Ticket
                  </>
                )}
              </button>
              <Link to="/board" className="btn-outline w-full">
                Cancel
              </Link>
              <p className="text-center text-xs text-af-muted">
                Your ticket will appear in the To Do column of the board.
              </p>
            </section>
          </div>
        </form>
      )}
    </div>
  )
}

export default NewTicket
