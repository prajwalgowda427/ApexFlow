import React, { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Calendar,
  Clock,
  Download,
  Flag,
  Folder,
  MessageCircle,
  Paperclip,
  Send,
  Tag,
  Trash2,
  Upload,
  User as UserIcon,
  Users,
} from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import api from '@/lib/api'
import {
  STATUS_OPTIONS,
  cn,
  formatDate,
  formatDateTime,
  formatFileSize,
  getApiError,
  initials,
  priorityMeta,
  statusMeta,
  typeMeta,
} from '@/lib/utils'

type Comment = {
  id: number
  ticket_id: number
  author_id: number
  content: string
  created_at: string
  updated_at?: string | null
}

type Attachment = {
  id: number
  ticket_id: number
  file_name: string
  file_url: string
  file_size: number
  uploaded_by_id?: number
  created_at?: string
}

type Ticket = {
  id: number
  title: string
  description: string | null
  ticket_type: string
  status: string
  priority: string
  severity: string | null
  project_id: number
  reporter_id: number
  assignee_id: number | null
  story_points?: number | null
  due_date?: string | null
  resolution?: string | null
  created_at: string
  updated_at?: string | null
  closed_at?: string | null
  comments: Comment[]
  attachments: Attachment[]
}

const selectClasses =
  'rounded-xl border border-af-border-strong bg-af-surface px-3 py-2 text-sm font-medium text-af-ink outline-none transition-all focus:border-af-primary focus:ring-4 focus:ring-af-primary/15'

export function TicketDetail() {
  const { id } = useParams<{ id: string }>()
  const { user } = useAuth()
  const navigate = useNavigate()

  const [ticket, setTicket] = useState<Ticket | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')

  const [commentText, setCommentText] = useState('')
  const [commentError, setCommentError] = useState('')
  const [postingComment, setPostingComment] = useState(false)

  const [updatingStatus, setUpdatingStatus] = useState(false)
  const [actionError, setActionError] = useState('')

  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)

  const [attachmentError, setAttachmentError] = useState('')
  const [uploading, setUploading] = useState(false)
  const [downloadingId, setDownloadingId] = useState<number | null>(null)
  const [deletingAttachmentId, setDeletingAttachmentId] = useState<number | null>(null)

  const loadTicket = useCallback(async () => {
    if (!id) return
    try {
      const res = await api.get(`/tickets/${id}`)
      const data: Ticket = {
        ...res.data,
        comments: Array.isArray(res.data?.comments) ? res.data.comments : [],
        attachments: Array.isArray(res.data?.attachments) ? res.data.attachments : [],
      }
      // Older API builds do not embed comments in the ticket payload.
      if (!Array.isArray(res.data?.comments)) {
        try {
          const commentsRes = await api.get(`/tickets/${id}/comments`)
          data.comments = Array.isArray(commentsRes?.data) ? commentsRes.data : []
        } catch {
          data.comments = []
        }
      }
      // Older API builds do not embed attachments in the ticket payload.
      if (!Array.isArray(res.data?.attachments)) {
        try {
          const attachmentsRes = await api.get(`/tickets/${id}/attachments`)
          data.attachments = Array.isArray(attachmentsRes?.data) ? attachmentsRes.data : []
        } catch {
          data.attachments = []
        }
      }
      setTicket(data)
      setLoadError('')
    } catch (err) {
      console.error(err)
      const status = (err as { response?: { status?: number } })?.response?.status
      if (status === 404) {
        navigate('/board', { replace: true })
      } else {
        setLoadError(getApiError(err, 'Could not load this ticket.'))
      }
    } finally {
      setLoading(false)
    }
  }, [id, navigate])

  useEffect(() => {
    setLoading(true)
    setTicket(null)
    setConfirmDelete(false)
    setActionError('')
    setAttachmentError('')
    setCommentError('')
    loadTicket()
  }, [loadTicket])

  const addComment = async (e: React.FormEvent) => {
    e.preventDefault()
    const content = commentText.trim()
    if (!content || !id) return
    setPostingComment(true)
    setCommentError('')
    try {
      await api.post(`/tickets/${id}/comments`, { content })
      setCommentText('')
      await loadTicket()
    } catch (err) {
      setCommentError(getApiError(err, 'Could not post your comment. Please try again.'))
    } finally {
      setPostingComment(false)
    }
  }

  const updateStatus = async (newStatus: string) => {
    if (!ticket || !id || newStatus === ticket.status) return
    const previous = ticket
    setTicket({ ...ticket, status: newStatus })
    setUpdatingStatus(true)
    setActionError('')
    try {
      const res = await api.put(`/tickets/${id}`, { status: newStatus })
      const fresh: Ticket = { ...previous, ...res.data, comments: previous.comments, attachments: previous.attachments }
      setTicket({
        ...fresh,
        comments: Array.isArray(res.data?.comments) ? res.data.comments : previous.comments,
        attachments: Array.isArray(res.data?.attachments) ? res.data.attachments : previous.attachments,
      })
    } catch (err) {
      setTicket(previous)
      setActionError(getApiError(err, 'Could not update the status.'))
    } finally {
      setUpdatingStatus(false)
    }
  }

  const deleteTicket = async () => {
    if (!id) return
    setDeleting(true)
    setActionError('')
    try {
      await api.delete(`/tickets/${id}`)
      navigate('/board', { replace: true })
    } catch (err) {
      setActionError(getApiError(err, 'Could not delete the ticket.'))
      setDeleting(false)
      setConfirmDelete(false)
    }
  }

  const uploadAttachment = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file || !id) return
    setUploading(true)
    setAttachmentError('')
    try {
      const form = new FormData()
      form.append('file', file)
      const res = await api.post(`/tickets/${id}/attachments/upload`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      const uploaded: Attachment | undefined = res?.data
      if (uploaded) {
        setTicket((current) =>
          current
            ? { ...current, attachments: [...current.attachments.filter((a) => a.id !== uploaded.id), uploaded] }
            : current,
        )
      }
    } catch (err) {
      setAttachmentError(getApiError(err, 'Could not upload the attachment.'))
    } finally {
      setUploading(false)
    }
  }

  const downloadAttachment = async (attachment: Attachment) => {
    setDownloadingId(attachment.id)
    setAttachmentError('')
    try {
      const res = await api.get(`/tickets/attachments/${attachment.id}/download`, {
        responseType: 'blob',
      })
      const blob = res.data as Blob
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = attachment.file_name
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    } catch (err) {
      setAttachmentError(getApiError(err, 'Could not download the attachment.'))
    } finally {
      setDownloadingId(null)
    }
  }

  const deleteAttachment = async (attachment: Attachment) => {
    setDeletingAttachmentId(attachment.id)
    setAttachmentError('')
    try {
      await api.delete(`/tickets/attachments/${attachment.id}`)
      setTicket((current) =>
        current
          ? { ...current, attachments: current.attachments.filter((a) => a.id !== attachment.id) }
          : current,
      )
    } catch (err) {
      setAttachmentError(getApiError(err, 'Could not delete the attachment.'))
    } finally {
      setDeletingAttachmentId(null)
    }
  }

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl space-y-5">
        <div className="h-4 w-32 animate-pulse rounded bg-af-surface-2" />
        <div className="card h-52 animate-pulse p-6" />
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="card h-72 animate-pulse lg:col-span-2" />
          <div className="card h-72 animate-pulse" />
        </div>
      </div>
    )
  }

  if (!ticket) {
    return (
      <div className="card mx-auto flex max-w-lg flex-col items-center px-6 py-14 text-center">
        <span className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-rose-500/10 text-rose-500">
          <AlertCircle className="h-7 w-7" />
        </span>
        <h1 className="text-lg font-bold text-af-ink">Ticket unavailable</h1>
        <p className="mt-1.5 text-sm text-af-body">{loadError || 'This ticket could not be loaded.'}</p>
        <div className="mt-5 flex gap-2">
          <button type="button" onClick={() => loadTicket()} className="btn-outline !px-4 !py-2">
            Try again
          </button>
          <Link to="/board" className="btn-primary !px-4 !py-2">
            Back to Board
          </Link>
        </div>
      </div>
    )
  }

  const type = typeMeta(ticket.ticket_type)
  const priority = priorityMeta(ticket.priority)
  const status = statusMeta(ticket.status)
  const isReporter = user?.id === ticket.reporter_id
  const isAssignee = user?.id === ticket.assignee_id

  return (
    <div className="mx-auto max-w-6xl animate-fade-in space-y-5">
      <Link
        to="/board"
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-af-muted transition-colors hover:text-af-primary"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to Board
      </Link>

      {actionError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          {actionError}
        </div>
      )}

      {/* Header card */}
      <section className="card relative overflow-hidden p-5 sm:p-7">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-16 -top-20 h-56 w-56 rounded-full bg-af-primary/10 blur-[70px]"
        />
        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-semibold text-af-muted">#{ticket.id}</span>
              <span className={cn('inline-flex rounded-md px-2 py-0.5 text-[11px] font-bold ring-1', type.badge)}>
                {type.label}
              </span>
              <span className={cn('inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1', priority.badge)}>
                <span className={cn('h-1.5 w-1.5 rounded-full', priority.dot)} />
                {priority.label} priority
              </span>
              {ticket.severity && (
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-amber-700 ring-1 ring-amber-500/25 dark:text-amber-300">
                  <Flag className="h-3 w-3" />
                  {ticket.severity}
                </span>
              )}
              {ticket.resolution && (
                <span className="inline-flex rounded-full bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700 ring-1 ring-emerald-500/25 dark:text-emerald-300">
                  {ticket.resolution}
                </span>
              )}
            </div>
            <h1 className="mt-3 text-2xl font-extrabold leading-tight tracking-tight text-af-ink sm:text-3xl">
              {ticket.title}
            </h1>
            <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-af-body sm:text-base">
              {ticket.description || 'No description added yet.'}
            </p>
          </div>

          <div className="flex shrink-0 flex-col gap-2.5 sm:flex-row lg:flex-col">
            <div className="space-y-1.5">
              <label htmlFor="ticket-status-select" className="block text-[11px] font-semibold uppercase tracking-wider text-af-muted">
                Status
              </label>
              <div className="relative">
                <select
                  id="ticket-status-select"
                  value={ticket.status}
                  disabled={updatingStatus}
                  onChange={(e) => updateStatus(e.target.value)}
                  className={cn(selectClasses, 'w-full min-w-[170px] pr-8 disabled:opacity-60')}
                >
                  {STATUS_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setConfirmDelete(true)}
              className="mt-auto inline-flex items-center justify-center gap-2 rounded-xl border border-rose-500/25 bg-rose-500/5 px-4 py-2 text-sm font-semibold text-rose-600 transition-colors hover:bg-rose-500/10 dark:text-rose-300"
            >
              <Trash2 className="h-4 w-4" />
              Delete Ticket
            </button>
          </div>
        </div>

        {/* Status progress indicator */}
        <div className="relative mt-6 border-t border-af-border pt-5">
          <div className="flex items-center gap-1.5 sm:gap-2">
            {['TODO', 'IN_PROGRESS', 'IN_REVIEW', 'TESTING', 'DONE'].map((step) => {
              const order = ['TODO', 'IN_PROGRESS', 'IN_REVIEW', 'TESTING', 'DONE']
              const currentIndex = order.indexOf(ticket.status)
              const stepIndex = order.indexOf(step)
              const reached = currentIndex >= stepIndex && currentIndex !== -1
              return (
                <div key={step} className="flex flex-1 flex-col gap-1.5">
                  <span
                    className={cn(
                      'h-1.5 rounded-full transition-colors',
                      reached ? 'bg-af-grad' : 'bg-af-surface-2',
                    )}
                  />
                  <span className={cn('hidden text-[11px] font-medium sm:block', reached ? 'text-af-ink' : 'text-af-muted')}>
                    {statusMeta(step).label}
                  </span>
                </div>
              )
            })}
          </div>
        </div>
      </section>

      <div className="grid gap-5 lg:grid-cols-3">
        {/* Comments */}
        <section className="card overflow-hidden lg:col-span-2">
          <div className="flex items-center justify-between border-b border-af-border px-5 py-4 sm:px-6">
            <h2 className="flex items-center gap-2 text-base font-bold text-af-ink sm:text-lg">
              <MessageCircle className="h-[18px] w-[18px] text-af-primary" />
              Comments ({ticket.comments.length})
            </h2>
          </div>
          <div className="space-y-5 p-5 sm:p-6">
            {ticket.comments.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-af-border-strong/70 px-4 py-10 text-center">
                <MessageCircle className="mx-auto mb-2.5 h-7 w-7 text-af-muted/70" />
                <p className="text-sm font-medium text-af-body">No comments yet. Start the discussion!</p>
                <p className="mt-1 text-xs text-af-muted">Share updates, findings or questions with your team.</p>
              </div>
            ) : (
              <ul className="space-y-4">
                {ticket.comments.map((comment) => {
                  const mine = comment.author_id === user?.id
                  return (
                    <li key={comment.id} className="flex gap-3">
                      <span
                        className={cn(
                          'flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-[11px] font-bold text-white shadow-af-sm',
                          mine ? 'bg-af-grad' : 'bg-gradient-to-br from-slate-500 to-slate-700',
                        )}
                      >
                        {mine ? initials(user?.name, 'U') : `U${comment.author_id}`}
                      </span>
                      <div className="min-w-0 flex-1 rounded-2xl rounded-tl-md border border-af-border bg-af-surface-2/50 px-4 py-3">
                        <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                          <span className="text-sm font-semibold text-af-ink">
                            {mine ? `${user?.name || 'You'} (you)` : `User #${comment.author_id}`}
                          </span>
                          <span className="text-[11px] text-af-muted">{formatDateTime(comment.created_at)}</span>
                        </div>
                        <p className="whitespace-pre-wrap text-sm leading-relaxed text-af-body">
                          {comment.content}
                        </p>
                      </div>
                    </li>
                  )
                })}
              </ul>
            )}

            <form onSubmit={addComment} className="border-t border-af-border pt-5">
              {commentError && (
                <p role="alert" className="mb-2 text-xs font-medium text-rose-500">
                  {commentError}
                </p>
              )}
              <label htmlFor="comment-input" className="sr-only">
                Write a comment
              </label>
              <div className="relative">
                <textarea
                  id="comment-input"
                  rows={3}
                  maxLength={2000}
                  placeholder="Write a comment..."
                  value={commentText}
                  onChange={(e) => setCommentText(e.target.value)}
                  className="input resize-none !pb-12 text-sm"
                />
                <div className="absolute inset-x-3 bottom-3 flex items-center justify-between">
                  <span className="text-[11px] text-af-muted">{commentText.length}/2000</span>
                  <button
                    type="submit"
                    disabled={!commentText.trim() || postingComment}
                    className="btn-primary !px-3.5 !py-1.5 text-xs"
                  >
                    {postingComment ? (
                      'Sending...'
                    ) : (
                      <>
                        <Send className="h-3.5 w-3.5" />
                        Send
                      </>
                    )}
                  </button>
                </div>
              </div>
            </form>
          </div>
        </section>

        {/* Details sidebar */}
        <aside className="space-y-5">
          <section className="card p-5 sm:p-6">
            <h2 className="mb-4 flex items-center gap-2 text-base font-bold text-af-ink">
              <Tag className="h-4 w-4 text-af-primary" />
              Details
            </h2>
            <dl className="space-y-3.5 text-sm">
              <div className="flex items-center justify-between gap-3">
                <dt className="flex items-center gap-2 text-af-muted">
                  <Folder className="h-4 w-4" />
                  Project
                </dt>
                <dd>
                  <Link
                    to={`/board?project=${ticket.project_id}`}
                    className="font-semibold text-af-primary hover:underline"
                  >
                    Project #{ticket.project_id}
                  </Link>
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="flex items-center gap-2 text-af-muted">
                  <UserIcon className="h-4 w-4" />
                  Reporter
                </dt>
                <dd className="font-semibold text-af-ink">
                  {isReporter ? 'You' : `User #${ticket.reporter_id}`}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="flex items-center gap-2 text-af-muted">
                  <Users className="h-4 w-4" />
                  Assignee
                </dt>
                <dd className="font-semibold text-af-ink">
                  {ticket.assignee_id
                    ? isAssignee
                      ? 'You'
                      : `User #${ticket.assignee_id}`
                    : 'Unassigned'}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="flex items-center gap-2 text-af-muted">
                  <span className="h-4 w-4" />
                  Priority
                </dt>
                <dd>
                  <span className={cn('inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1', priority.badge)}>
                    <span className={cn('h-1.5 w-1.5 rounded-full', priority.dot)} />
                    {priority.label}
                  </span>
                </dd>
              </div>
              {ticket.story_points !== null && ticket.story_points !== undefined && (
                <div className="flex items-center justify-between gap-3">
                  <dt className="flex items-center gap-2 text-af-muted">
                    <span className="h-4 w-4" />
                    Story points
                  </dt>
                  <dd className="font-semibold text-af-ink">{ticket.story_points}</dd>
                </div>
              )}
              <div className="flex items-center justify-between gap-3">
                <dt className="flex items-center gap-2 text-af-muted">
                  <Calendar className="h-4 w-4" />
                  Created
                </dt>
                <dd className="font-medium text-af-body">{formatDate(ticket.created_at)}</dd>
              </div>
              {ticket.due_date && (
                <div className="flex items-center justify-between gap-3">
                  <dt className="flex items-center gap-2 text-af-muted">
                    <Clock className="h-4 w-4" />
                    Due
                  </dt>
                  <dd className="font-medium text-af-body">{formatDate(ticket.due_date)}</dd>
                </div>
              )}
              {ticket.closed_at && (
                <div className="flex items-center justify-between gap-3">
                  <dt className="flex items-center gap-2 text-af-muted">
                    <Clock className="h-4 w-4" />
                    Closed
                  </dt>
                  <dd className="font-medium text-af-body">{formatDate(ticket.closed_at)}</dd>
                </div>
              )}
            </dl>
          </section>

          <section className="card p-5 sm:p-6">
            <h2 className="mb-4 flex items-center gap-2 text-base font-bold text-af-ink">
              <Paperclip className="h-4 w-4 text-af-primary" />
              Attachments ({ticket.attachments?.length ?? 0})
            </h2>

            {attachmentError && (
              <p
                role="alert"
                className="mb-3 flex items-start gap-2 rounded-xl border border-rose-500/25 bg-rose-500/10 px-3 py-2 text-xs text-rose-700 dark:text-rose-300"
              >
                <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                {attachmentError}
              </p>
            )}

            {(ticket.attachments?.length ?? 0) === 0 ? (
              <p className="rounded-xl border border-dashed border-af-border-strong/70 px-3 py-4 text-center text-xs text-af-muted">
                No attachments yet.
              </p>
            ) : (
              <ul className="space-y-2">
                {(ticket.attachments || []).map((attachment) => (
                  <li
                    key={attachment.id}
                    className="flex items-center justify-between gap-2 rounded-xl border border-af-border bg-af-surface-2/40 px-3 py-2.5"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-af-ink" title={attachment.file_name}>
                        {attachment.file_name}
                      </p>
                      <p className="text-[11px] text-af-muted">{formatFileSize(attachment.file_size)}</p>
                    </div>
                    <div className="flex shrink-0 items-center gap-1">
                      <button
                        type="button"
                        onClick={() => downloadAttachment(attachment)}
                        disabled={downloadingId === attachment.id}
                        aria-label={`Download ${attachment.file_name}`}
                        className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-af-border bg-af-surface text-af-body transition-colors hover:border-af-primary/40 hover:text-af-primary disabled:opacity-60"
                      >
                        <Download className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => deleteAttachment(attachment)}
                        disabled={deletingAttachmentId === attachment.id}
                        aria-label={`Delete ${attachment.file_name}`}
                        className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-rose-500/25 bg-rose-500/5 text-rose-600 transition-colors hover:bg-rose-500/10 disabled:opacity-60 dark:text-rose-300"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}

            <label
              htmlFor="attachment-upload"
              className={cn(
                'mt-4 flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-af-border-strong px-3 py-2.5 text-xs font-semibold text-af-body transition-colors hover:border-af-primary/50 hover:text-af-primary',
                uploading && 'cursor-wait opacity-60',
              )}
            >
              <Upload className="h-3.5 w-3.5" />
              {uploading ? 'Uploading...' : 'Upload attachment'}
            </label>
            <input
              id="attachment-upload"
              type="file"
              onChange={uploadAttachment}
              disabled={uploading}
              className="sr-only"
            />
            <p className="mt-2 text-[11px] text-af-muted">Maximum file size: 10 MB.</p>
          </section>

          <section className="card p-5 sm:p-6">
            <h2 className="mb-3 text-base font-bold text-af-ink">Current stage</h2>
            <div className="flex items-center gap-3 rounded-2xl border border-af-border bg-af-surface-2/60 p-4">
              <span className={cn('flex h-10 w-10 items-center justify-center rounded-xl ring-1', status.badge)}>
                <span className={cn('h-2.5 w-2.5 rounded-full', status.dot)} />
              </span>
              <div>
                <p className="text-sm font-semibold text-af-ink">{status.label}</p>
                <p className="text-xs text-af-muted">
                  {ticket.status === 'DONE'
                    ? 'This ticket is complete.'
                    : 'Use the status menu above to move it forward.'}
                </p>
              </div>
            </div>
            {ticket.status === 'DONE' && (
              <p className="mt-3 flex items-center gap-1.5 text-xs font-medium text-af-success">
                <span className="h-1.5 w-1.5 rounded-full bg-af-success" />
                Completed on {formatDate(ticket.closed_at || ticket.updated_at)}
              </p>
            )}
          </section>
        </aside>
      </div>

      {/* Delete confirmation dialog */}
      {confirmDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-labelledby="delete-dialog-title">
          <div
            className="absolute inset-0 bg-slate-950/50 backdrop-blur-sm"
            onClick={() => !deleting && setConfirmDelete(false)}
            aria-hidden="true"
          />
          <div className="relative w-full max-w-md animate-fade-in rounded-3xl border border-af-border bg-af-surface p-6 shadow-af-lg">
            <span className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-rose-500/10 text-rose-500">
              <AlertTriangle className="h-6 w-6" />
            </span>
            <h2 id="delete-dialog-title" className="text-lg font-bold text-af-ink">
              Delete ticket #{ticket.id}?
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-af-body">
              This permanently removes “{ticket.title}”, its comments and attachments. This action cannot be undone.
            </p>
            <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
              <button
                type="button"
                disabled={deleting}
                onClick={() => setConfirmDelete(false)}
                className="btn-outline !px-4 !py-2"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={deleting}
                onClick={deleteTicket}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-sm font-semibold text-white shadow-lg shadow-rose-600/25 transition-all hover:bg-rose-700 disabled:opacity-60"
              >
                {deleting ? (
                  <>
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
                    Deleting...
                  </>
                ) : (
                  <>
                    <Trash2 className="h-4 w-4" />
                    Delete permanently
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default TicketDetail
