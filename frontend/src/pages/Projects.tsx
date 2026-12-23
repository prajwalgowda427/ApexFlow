import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  ArrowUpRight,
  CheckCircle2,
  Folder,
  Plus,
  RefreshCw,
  Users,
  X,
} from 'lucide-react'
import api from '@/lib/api'
import { formatDate, getApiError } from '@/lib/utils'

type Project = {
  id: number
  name: string
  key: string
  description: string | null
  owner_id: number
  is_archived: boolean
  created_at: string
  updated_at?: string | null
}

const fieldClasses = 'input !py-2.5 text-sm'

function deriveKey(name: string): string {
  const words = name
    .toUpperCase()
    .replace(/[^A-Z0-9 ]/g, ' ')
    .trim()
    .split(/\s+/)
    .filter(Boolean)
  let key = words.length > 1 ? words.map((word) => word[0]).join('') : (words[0] || '')
  key = key.replace(/[^A-Z0-9]/g, '').slice(0, 6)
  return key || ''
}

export default function Projects() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [projects, setProjects] = useState<Project[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')

  const [showForm, setShowForm] = useState(searchParams.get('new') === '1')
  const [name, setName] = useState('')
  const [key, setKey] = useState('')
  const [keyTouched, setKeyTouched] = useState(false)
  const [description, setDescription] = useState('')
  const [formError, setFormError] = useState('')
  const [success, setSuccess] = useState('')
  const [creating, setCreating] = useState(false)
  const nameInputRef = useRef<HTMLInputElement>(null)

  const loadProjects = useCallback(async () => {
    try {
      const res = await api.get('/projects/')
      setProjects(Array.isArray(res?.data) ? res.data : [])
      setLoadError('')
    } catch (err) {
      console.error(err)
      setLoadError(getApiError(err, 'Could not load your projects.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadProjects()
  }, [loadProjects])

  // Deep link /projects?new=1 opens and focuses the create form.
  useEffect(() => {
    if (searchParams.get('new') === '1') {
      setShowForm(true)
      const timer = window.setTimeout(() => {
        nameInputRef.current?.focus()
        nameInputRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
      }, 60)
      return () => window.clearTimeout(timer)
    }
  }, [searchParams])

  useEffect(() => {
    if (!success) return
    const timer = window.setTimeout(() => setSuccess(''), 3500)
    return () => window.clearTimeout(timer)
  }, [success])

  const openCreateForm = () => {
    setShowForm(true)
    setFormError('')
    setSuccess('')
    window.setTimeout(() => nameInputRef.current?.focus(), 30)
  }

  const closeCreateForm = () => {
    setShowForm(false)
    setFormError('')
    if (searchParams.get('new') === '1') {
      const next = new URLSearchParams(searchParams)
      next.delete('new')
      setSearchParams(next, { replace: true })
    }
  }

  const handleNameChange = (value: string) => {
    setName(value)
    if (!keyTouched) setKey(deriveKey(value))
  }

  const createProject = async (e: React.FormEvent) => {
    e.preventDefault()
    setFormError('')
    setSuccess('')
    const cleanName = name.trim()
    const cleanKey = (key || deriveKey(name)).toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 10)
    if (cleanName.length < 2) {
      setFormError('Project name must be at least 2 characters.')
      return
    }
    if (!cleanKey) {
      setFormError('Project key is required (letters and numbers only).')
      return
    }
    setCreating(true)
    try {
      const res = await api.post('/projects/', {
        name: cleanName,
        key: cleanKey,
        description: description.trim() || null,
      })
      const created: Project | undefined = res?.data
      if (created && created.id) {
        setProjects((current) => [created, ...current.filter((project) => project.id !== created.id)])
      } else {
        await loadProjects()
      }
      setName('')
      setKey('')
      setKeyTouched(false)
      setDescription('')
      setShowForm(false)
      setSuccess(`Project "${cleanName}" is ready.`)
      if (searchParams.get('new') === '1') {
        const next = new URLSearchParams(searchParams)
        next.delete('new')
        setSearchParams(next, { replace: true })
      }
    } catch (err) {
      setFormError(getApiError(err, 'Failed to create project'))
    } finally {
      setCreating(false)
    }
  }

  const activeProjects = projects.filter((project) => !project.is_archived)

  return (
    <div className="animate-fade-in space-y-6">
      {/* Header */}
      <section className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-af-ink">Projects</h1>
          <p className="mt-1 text-sm text-af-body">
            Manage your projects and teams. Every ticket lives inside a project.
          </p>
          <p className="mt-2 text-xs text-af-muted">
            {activeProjects.length} active project{activeProjects.length === 1 ? '' : 's'}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => loadProjects()}
            className="btn-outline !px-3.5 !py-2"
            aria-label="Refresh projects"
          >
            <RefreshCw className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={openCreateForm}
            className="btn-primary !px-4 !py-2"
          >
            <Plus className="h-4 w-4" />
            New Project
          </button>
        </div>
      </section>

      {success && (
        <div
          role="status"
          className="flex items-center gap-2.5 rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3 text-sm font-medium text-emerald-700 dark:text-emerald-300"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {success}
        </div>
      )}

      {loadError && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300"
        >
          <span className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4" />
            {loadError}
          </span>
          <button type="button" onClick={() => loadProjects()} className="text-xs font-semibold underline">
            Retry
          </button>
        </div>
      )}

      {/* Create form */}
      {showForm && (
        <form onSubmit={createProject} noValidate className="card animate-fade-in p-5 sm:p-6">
          <div className="mb-5 flex items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-af-primary/10 text-af-primary">
                <Folder className="h-5 w-5" />
              </span>
              <div>
                <h2 className="text-base font-bold text-af-ink">Create a new project</h2>
                <p className="text-xs text-af-muted">Projects group tickets, sprints and team members.</p>
              </div>
            </div>
            <button
              type="button"
              onClick={closeCreateForm}
              aria-label="Close create project form"
              className="btn-ghost !p-2"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {formError && (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2.5 rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              {formError}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-2 sm:col-span-2">
              <label htmlFor="project-name" className="label">
                Project name
              </label>
              <input
                ref={nameInputRef}
                id="project-name"
                name="name"
                type="text"
                required
                maxLength={100}
                placeholder="e.g. Core Platform"
                className={fieldClasses}
                value={name}
                onChange={(e) => handleNameChange(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <label htmlFor="project-key" className="label">
                Key
              </label>
              <input
                id="project-key"
                name="key"
                type="text"
                required
                maxLength={10}
                placeholder="CORE"
                className={`${fieldClasses} font-mono uppercase tracking-wider`}
                value={key}
                onChange={(e) => {
                  setKeyTouched(true)
                  setKey(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ''))
                }}
              />
              <p className="text-xs text-af-muted">Uppercase letters and numbers, max 10.</p>
            </div>
            <div className="space-y-2 sm:col-span-3">
              <label htmlFor="project-description" className="label">
                Description <span className="font-normal text-af-muted">(optional)</span>
              </label>
              <textarea
                id="project-description"
                name="description"
                rows={2}
                maxLength={1000}
                placeholder="What is this project about?"
                className="input resize-y !py-2.5 text-sm"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-end gap-2">
            <button type="button" onClick={closeCreateForm} className="btn-outline !px-4 !py-2">
              Cancel
            </button>
            <button type="submit" disabled={creating} className="btn-primary !px-4 !py-2">
              {creating ? (
                <>
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                  Creating...
                </>
              ) : (
                <>
                  <Plus className="h-4 w-4" />
                  Create Project
                </>
              )}
            </button>
          </div>
        </form>
      )}

      {/* Project grid */}
      {loading ? (
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((idx) => (
            <div key={idx} className="card h-48 animate-pulse p-6">
              <div className="h-10 w-10 rounded-xl bg-af-surface-2" />
              <div className="mt-4 h-4 w-2/3 rounded bg-af-surface-2" />
              <div className="mt-2 h-3 w-1/3 rounded bg-af-surface-2" />
              <div className="mt-4 h-3 w-full rounded bg-af-surface-2" />
            </div>
          ))}
        </div>
      ) : activeProjects.length === 0 ? (
        <div className="card flex flex-col items-center px-6 py-16 text-center">
          <span className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-af-primary/10 text-af-primary">
            <Folder className="h-8 w-8" />
          </span>
          <h2 className="text-lg font-bold text-af-ink">No projects yet</h2>
          <p className="mt-1.5 max-w-md text-sm text-af-body">
            Create your first project to start organizing tickets, tracking sprints and collaborating with your team.
          </p>
          <button type="button" onClick={openCreateForm} className="btn-primary mt-5">
            <Plus className="h-4 w-4" />
            New Project
          </button>
        </div>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
          {activeProjects.map((project) => (
            <article
              key={project.id}
              className="card group flex flex-col p-5 transition-all duration-300 hover:-translate-y-0.5 hover:border-af-primary/35 hover:shadow-af-md"
            >
              <div className="mb-4 flex items-start justify-between gap-3">
                <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-af-grad font-mono text-sm font-bold text-white shadow-af-sm">
                  {project.key.slice(0, 2)}
                </span>
                <span className="rounded-full bg-af-surface-2 px-2.5 py-1 font-mono text-[11px] font-semibold text-af-body ring-1 ring-af-border">
                  {project.key}
                </span>
              </div>
              <h3 className="text-lg font-bold text-af-ink transition-colors group-hover:text-af-primary">
                {project.name}
              </h3>
              <p className="mt-1.5 line-clamp-2 flex-1 text-sm leading-relaxed text-af-body">
                {project.description || 'No description provided.'}
              </p>
              <div className="mt-5 flex items-center justify-between gap-2 border-t border-af-border pt-4 text-xs text-af-muted">
                <span className="inline-flex items-center gap-1.5">
                  <Users className="h-3.5 w-3.5" />
                  Team project
                </span>
                <span>Created {formatDate(project.created_at)}</span>
              </div>
              <div className="mt-4 flex gap-2">
                <Link
                  to={`/board?project=${project.id}`}
                  className="btn-primary flex-1 !px-3 !py-2 text-xs"
                >
                  Open board
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Link>
                <Link to="/tickets/new" className="btn-outline flex-1 !px-3 !py-2 text-xs">
                  New ticket
                </Link>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
