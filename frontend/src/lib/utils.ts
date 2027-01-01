import { type ClassValue, clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

/**
 * Normalise an Axios/FastAPI error into a human readable string.
 * FastAPI returns `detail` as a string or as a list of validation objects.
 */
export function getApiError(err: unknown, fallback: string): string {
  const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (typeof item === 'string') return item
        const msg = (item as { msg?: string })?.msg
        const loc = (item as { loc?: unknown[] })?.loc
        const field = Array.isArray(loc) ? loc[loc.length - 1] : undefined
        return msg ? (field ? `${String(field)}: ${msg}` : msg) : null
      })
      .filter(Boolean)
    if (messages.length) return messages.join('. ')
  }
  if (detail && typeof detail === 'object') {
    const msg = (detail as { msg?: string }).msg
    if (msg) return msg
  }
  return fallback
}

export function formatDate(value?: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
}

export function formatDateTime(value?: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function formatFileSize(bytes?: number | null): string {
  const value = typeof bytes === 'number' && Number.isFinite(bytes) && bytes > 0 ? bytes : 0
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / (1024 * 1024)).toFixed(1)} MB`
}

export function initials(name?: string | null, fallback = 'U'): string {
  const clean = (name || '').trim()
  if (!clean) return fallback
  const parts = clean.split(/\s+/).slice(0, 2)
  return parts.map((p) => p.charAt(0).toUpperCase()).join('') || fallback
}

/** Tailwind class sets for the ticket taxonomy (light + dark aware). */
export const STATUS_META: Record<string, { label: string; badge: string; dot: string }> = {
  TODO: { label: 'To Do', badge: 'bg-slate-500/10 text-af-body ring-slate-500/20', dot: 'bg-slate-400' },
  IN_PROGRESS: { label: 'In Progress', badge: 'bg-blue-500/10 text-blue-600 dark:text-blue-300 ring-blue-500/20', dot: 'bg-blue-500' },
  IN_REVIEW: { label: 'In Review', badge: 'bg-violet-500/10 text-violet-600 dark:text-violet-300 ring-violet-500/20', dot: 'bg-violet-500' },
  TESTING: { label: 'Testing', badge: 'bg-amber-500/10 text-amber-600 dark:text-amber-300 ring-amber-500/20', dot: 'bg-amber-500' },
  DONE: { label: 'Done', badge: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 ring-emerald-500/20', dot: 'bg-emerald-500' },
  BLOCKED: { label: 'Blocked', badge: 'bg-rose-500/10 text-rose-600 dark:text-rose-300 ring-rose-500/20', dot: 'bg-rose-500' },
  CANCELLED: { label: 'Cancelled', badge: 'bg-slate-500/10 text-af-muted ring-slate-500/20', dot: 'bg-slate-400' },
}

export const PRIORITY_META: Record<string, { label: string; badge: string; dot: string }> = {
  LOW: { label: 'Low', badge: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 ring-emerald-500/20', dot: 'bg-emerald-500' },
  MEDIUM: { label: 'Medium', badge: 'bg-sky-500/10 text-sky-600 dark:text-sky-300 ring-sky-500/20', dot: 'bg-sky-500' },
  HIGH: { label: 'High', badge: 'bg-amber-500/10 text-amber-600 dark:text-amber-300 ring-amber-500/20', dot: 'bg-amber-500' },
  CRITICAL: { label: 'Critical', badge: 'bg-rose-500/10 text-rose-600 dark:text-rose-300 ring-rose-500/20', dot: 'bg-rose-500' },
  BLOCKER: { label: 'Blocker', badge: 'bg-red-600/10 text-red-600 dark:text-red-300 ring-red-600/25', dot: 'bg-red-600' },
}

export const TYPE_META: Record<string, { label: string; badge: string }> = {
  IT: { label: 'IT', badge: 'bg-sky-500/10 text-sky-600 dark:text-sky-300 ring-sky-500/20' },
  DEV: { label: 'DEV', badge: 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-300 ring-indigo-500/20' },
  BUG: { label: 'BUG', badge: 'bg-rose-500/10 text-rose-600 dark:text-rose-300 ring-rose-500/20' },
}

export function statusMeta(status?: string) {
  return STATUS_META[status || ''] ?? { label: status || 'Unknown', badge: 'bg-slate-500/10 text-af-body ring-slate-500/20', dot: 'bg-slate-400' }
}

export function priorityMeta(priority?: string) {
  return PRIORITY_META[priority || ''] ?? { label: priority || 'None', badge: 'bg-slate-500/10 text-af-body ring-slate-500/20', dot: 'bg-slate-400' }
}

export function typeMeta(type?: string) {
  return TYPE_META[type || ''] ?? { label: type || '—', badge: 'bg-slate-500/10 text-af-body ring-slate-500/20' }
}

export const STATUS_OPTIONS = [
  { value: 'TODO', label: 'To Do' },
  { value: 'IN_PROGRESS', label: 'In Progress' },
  { value: 'IN_REVIEW', label: 'In Review' },
  { value: 'TESTING', label: 'Testing' },
  { value: 'DONE', label: 'Done' },
  { value: 'BLOCKED', label: 'Blocked' },
  { value: 'CANCELLED', label: 'Cancelled' },
]
