import React from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider } from '@/context/AuthContext'
import { ThemeProvider } from '@/context/ThemeContext'
import { NewTicket } from '@/pages/NewTicket'
import Projects from '@/pages/Projects'
import { Settings } from '@/pages/Settings'
import { TicketDetail } from '@/pages/TicketDetail'
import App from '@/App'

vi.mock('@/lib/api', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import api from '@/lib/api'

const mockedGet = vi.mocked(api.get)
const mockedPost = vi.mocked(api.post)
const mockedPut = vi.mocked(api.put)
const mockedDelete = vi.mocked(api.delete)

const USER = { id: 7, name: 'Ada Lovelace', email: 'ada@example.com', role: 'ADMIN' }

function seedUser(user = USER) {
  localStorage.setItem('apexflow_token', 'tok')
  localStorage.setItem('apexflow_user', JSON.stringify(user))
}

function LocationProbe() {
  const location = useLocation()
  return <span data-testid="location">{location.pathname + location.search}</span>
}

function renderWithAuth(ui: React.ReactElement, initialEntry = '/') {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthProvider>
        <ThemeProvider>
          {ui}
          <LocationProbe />
        </ThemeProvider>
      </AuthProvider>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  // resetAllMocks() wipes the implementation setup.ts installed for matchMedia.
  vi.mocked(window.matchMedia).mockImplementation((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }))
  localStorage.clear()
  document.documentElement.className = ''
})

// ---------------------------------------------------------------------------
// NewTicket
// ---------------------------------------------------------------------------

describe('NewTicket page', () => {
  it('shows the empty state with a link to create a project when there are no projects', async () => {
    mockedGet.mockResolvedValueOnce({ data: [] })
    renderWithAuth(<NewTicket />)
    expect(await screen.findByText('Create a project first')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /New Project/i })).toHaveAttribute('href', '/projects?new=1')
    expect(screen.queryByLabelText('Title')).not.toBeInTheDocument()
  })

  it('shows a project load error inside the empty state', async () => {
    mockedGet.mockRejectedValueOnce({ response: { data: { detail: 'Projects offline' } } })
    renderWithAuth(<NewTicket />)
    expect(await screen.findByText('Projects offline')).toBeInTheDocument()
  })

  it('renders the form, projects dropdown, type radio group and triage controls', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        { id: 1, name: 'Core Platform', key: 'CORE' },
        { id: 2, name: 'Mobile App', key: 'MOB' },
      ],
    })
    renderWithAuth(<NewTicket />)
    expect(await screen.findByLabelText('Title')).toBeInTheDocument()
    expect(screen.getByLabelText('Description')).toBeInTheDocument()
    const project = await screen.findByLabelText('Project')
    expect(project).toHaveValue('1')
    expect(screen.getByRole('option', { name: /Core Platform/ })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: /Mobile App/ })).toBeInTheDocument()
    expect(screen.getByRole('radiogroup', { name: 'Ticket type' })).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: /Developer story/i })).toHaveAttribute('aria-checked', 'true')
    expect(screen.getByLabelText('Status')).toHaveValue('TODO')
    expect(screen.getByLabelText('Priority')).toHaveValue('MEDIUM')
    expect(screen.getByRole('link', { name: 'Back to board' })).toHaveAttribute('href', '/board')
  })

  it('shows severity only for bugs and hides it for other types', async () => {
    mockedGet.mockResolvedValueOnce({ data: [{ id: 1, name: 'Core', key: 'CORE' }] })
    renderWithAuth(<NewTicket />)
    await screen.findByLabelText('Title')
    expect(screen.queryByLabelText('Severity')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('radio', { name: /QA bug/i }))
    expect(screen.getByLabelText('Severity')).toHaveValue('Major')
    fireEvent.click(screen.getByRole('radio', { name: /IT incident/i }))
    expect(screen.queryByLabelText('Severity')).not.toBeInTheDocument()
  })

  it('validates an empty title before calling the API', async () => {
    mockedGet.mockResolvedValueOnce({ data: [{ id: 1, name: 'Core', key: 'CORE' }] })
    renderWithAuth(<NewTicket />)
    await screen.findByLabelText('Title')
    fireEvent.click(screen.getByRole('button', { name: /Create Ticket/i }))
    expect(screen.getByRole('alert')).toHaveTextContent('Please enter a ticket title.')
    expect(mockedPost).not.toHaveBeenCalled()
  })

  it('submits trimmed fields, severity, story points and a UTC due date', async () => {
    mockedGet.mockResolvedValueOnce({ data: [{ id: 3, name: 'Core', key: 'CORE' }] })
    mockedPost.mockResolvedValueOnce({ data: { id: 42 } })
    renderWithAuth(
      <Routes>
        <Route path="/" element={<NewTicket />} />
        <Route path="/tickets/:id" element={<div>TICKET DETAIL ROUTE</div>} />
      </Routes>,
    )
    await screen.findByLabelText('Title')
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: '  Fix login  ' } })
    fireEvent.change(screen.getByLabelText('Description'), { target: { value: '  Repro steps  ' } })
    fireEvent.click(screen.getByRole('radio', { name: /QA bug/i }))
    fireEvent.change(screen.getByLabelText('Severity'), { target: { value: 'Critical' } })
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'IN_PROGRESS' } })
    fireEvent.change(screen.getByLabelText('Priority'), { target: { value: 'HIGH' } })
    fireEvent.change(screen.getByLabelText('Story points'), { target: { value: '5' } })
    fireEvent.change(screen.getByLabelText('Due date'), { target: { value: '2026-12-31' } })
    fireEvent.click(screen.getByRole('button', { name: /Create Ticket/i }))
    expect(await screen.findByText('TICKET DETAIL ROUTE')).toBeInTheDocument()
    expect(mockedPost).toHaveBeenCalledWith('/tickets/', {
      title: 'Fix login',
      description: 'Repro steps',
      project_id: 3,
      ticket_type: 'BUG',
      status: 'IN_PROGRESS',
      priority: 'HIGH',
      severity: 'Critical',
      story_points: 5,
      due_date: '2026-12-31T00:00:00Z',
    })
  })

  it('omits optional fields that were not filled in and navigates to the board without an id', async () => {
    mockedGet.mockResolvedValueOnce({ data: [{ id: 3, name: 'Core', key: 'CORE' }] })
    mockedPost.mockResolvedValueOnce({ data: {} })
    renderWithAuth(
      <Routes>
        <Route path="/" element={<NewTicket />} />
        <Route path="/board" element={<div>BOARD ROUTE</div>} />
      </Routes>,
    )
    await screen.findByLabelText('Title')
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Plain ticket' } })
    fireEvent.click(screen.getByRole('button', { name: /Create Ticket/i }))
    expect(await screen.findByText('BOARD ROUTE')).toBeInTheDocument()
    expect(mockedPost).toHaveBeenCalledWith('/tickets/', {
      title: 'Plain ticket',
      description: null,
      project_id: 3,
      ticket_type: 'DEV',
      status: 'TODO',
      priority: 'MEDIUM',
    })
  })

  it('shows the API error and keeps the form when creation fails', async () => {
    mockedGet.mockResolvedValueOnce({ data: [{ id: 3, name: 'Core', key: 'CORE' }] })
    mockedPost.mockRejectedValueOnce({ response: { data: { detail: 'project_id: must exist' } } })
    renderWithAuth(<NewTicket />)
    await screen.findByLabelText('Title')
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Broken' } })
    fireEvent.click(screen.getByRole('button', { name: /Create Ticket/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('project_id: must exist')
  })

  it('falls back to a generic error message and shows the submitting state', async () => {
    mockedGet.mockResolvedValueOnce({ data: [{ id: 3, name: 'Core', key: 'CORE' }] })
    let rejectPost: (reason?: unknown) => void = () => {}
    mockedPost.mockReturnValueOnce(
      new Promise((_resolve, reject) => {
        rejectPost = reject
      }) as never,
    )
    renderWithAuth(<NewTicket />)
    await screen.findByLabelText('Title')
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Slow' } })
    fireEvent.click(screen.getByRole('button', { name: /Create Ticket/i }))
    expect(screen.getByRole('button', { name: /Creating ticket/i })).toBeDisabled()
    rejectPost(new Error('boom'))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Could not create the ticket. Please try again.',
    )
  })
})

// ---------------------------------------------------------------------------
// Projects
// ---------------------------------------------------------------------------

const PROJECTS = [
  {
    id: 1,
    name: 'Core Platform',
    key: 'CORE',
    description: 'The main platform',
    owner_id: 7,
    is_archived: false,
    created_at: '2026-12-20T10:00:00Z',
  },
  {
    id: 2,
    name: 'Legacy',
    key: 'LEG',
    description: null,
    owner_id: 7,
    is_archived: true,
    created_at: '2026-01-02T10:00:00Z',
  },
]

describe('Projects page', () => {
  it('loads and renders active projects with counts and links', async () => {
    mockedGet.mockResolvedValueOnce({ data: PROJECTS })
    renderWithAuth(<Projects />)
    expect(await screen.findByText('Core Platform')).toBeInTheDocument()
    expect(screen.getByText('1 active project')).toBeInTheDocument()
    expect(screen.queryByText('Legacy')).not.toBeInTheDocument()
    expect(screen.getByText('The main platform')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Open board/i })).toHaveAttribute('href', '/board?project=1')
    expect(screen.getByRole('link', { name: /New ticket/i })).toHaveAttribute('href', '/tickets/new')
  })

  it('renders the empty state and opens the create form from it', async () => {
    mockedGet.mockResolvedValueOnce({ data: [] })
    renderWithAuth(<Projects />)
    expect(await screen.findByText('No projects yet')).toBeInTheDocument()
    const newButtons = screen.getAllByRole('button', { name: /New Project/i })
    fireEvent.click(newButtons[newButtons.length - 1])
    expect(await screen.findByText('Create a new project')).toBeInTheDocument()
  })

  it('shows the load error and retries on demand', async () => {
    mockedGet.mockRejectedValueOnce(new Error('offline'))
    mockedGet.mockResolvedValueOnce({ data: PROJECTS })
    renderWithAuth(<Projects />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load your projects.')
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByText('Core Platform')).toBeInTheDocument()
    expect(mockedGet).toHaveBeenCalledTimes(2)
  })

  it('derives a project key from the name until the key is edited manually', async () => {
    mockedGet.mockResolvedValueOnce({ data: [] })
    renderWithAuth(<Projects />)
    await screen.findByText('No projects yet')
    fireEvent.click(screen.getAllByRole('button', { name: /New Project/i })[0])
    const name = await screen.findByLabelText('Project name')
    const key = screen.getByLabelText('Key')
    fireEvent.change(name, { target: { value: 'Core Platform' } })
    expect(key).toHaveValue('CP')
    fireEvent.change(key, { target: { value: 'x1-2!y' } })
    expect(key).toHaveValue('X12Y')
    fireEvent.change(name, { target: { value: 'Something Else' } })
    expect(key).toHaveValue('X12Y')
  })

  it('validates the name length and missing key', async () => {
    mockedGet.mockResolvedValueOnce({ data: [] })
    renderWithAuth(<Projects />)
    await screen.findByText('No projects yet')
    fireEvent.click(screen.getAllByRole('button', { name: /New Project/i })[0])
    fireEvent.change(await screen.findByLabelText('Project name'), { target: { value: 'A' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create Project' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Project name must be at least 2 characters.')
    fireEvent.change(screen.getByLabelText('Project name'), { target: { value: '!!' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create Project' }))
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Project key is required (letters and numbers only).',
    )
    expect(mockedPost).not.toHaveBeenCalled()
  })

  it('creates a project, prepends it to the grid and shows the success banner', async () => {
    mockedGet.mockResolvedValueOnce({ data: PROJECTS })
    mockedPost.mockResolvedValueOnce({
      data: {
        id: 3,
        name: 'New Project',
        key: 'NP',
        description: null,
        owner_id: 7,
        is_archived: false,
        created_at: '2026-12-27T10:00:00Z',
      },
    })
    renderWithAuth(<Projects />)
    await screen.findByText('Core Platform')
    fireEvent.click(screen.getByRole('button', { name: /New Project/i }))
    fireEvent.change(screen.getByLabelText('Project name'), { target: { value: '  New Project  ' } })
    fireEvent.change(screen.getByLabelText(/Description/i), { target: { value: '  details  ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create Project' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Project "New Project" is ready.')
    expect(mockedPost).toHaveBeenCalledWith('/projects/', {
      name: 'New Project',
      key: 'NP',
      description: 'details',
    })
    expect(screen.getByRole('heading', { name: 'New Project' })).toBeInTheDocument()
    expect(screen.getByText('2 active projects')).toBeInTheDocument()
    expect(screen.queryByText('Create a new project')).not.toBeInTheDocument()
  })

  it('reloads the list when the create response has no id', async () => {
    mockedGet.mockResolvedValueOnce({ data: [] })
    mockedGet.mockResolvedValueOnce({ data: PROJECTS })
    mockedPost.mockResolvedValueOnce({ data: null })
    renderWithAuth(<Projects />)
    await screen.findByText('No projects yet')
    fireEvent.click(screen.getAllByRole('button', { name: /New Project/i })[0])
    fireEvent.change(await screen.findByLabelText('Project name'), { target: { value: 'Reloaded' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create Project' }))
    expect(await screen.findByText('Core Platform')).toBeInTheDocument()
    expect(mockedGet).toHaveBeenCalledTimes(2)
  })

  it('shows the API error when creation fails', async () => {
    mockedGet.mockResolvedValueOnce({ data: [] })
    mockedPost.mockRejectedValueOnce({ response: { data: { detail: 'Key already exists' } } })
    renderWithAuth(<Projects />)
    await screen.findByText('No projects yet')
    fireEvent.click(screen.getAllByRole('button', { name: /New Project/i })[0])
    fireEvent.change(await screen.findByLabelText('Project name'), { target: { value: 'Duplicate' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create Project' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Key already exists')
    expect(screen.getByText('Create a new project')).toBeInTheDocument()
  })

  it('opens the form for a ?new=1 deep link and removes the param when closing', async () => {
    mockedGet.mockResolvedValueOnce({ data: [] })
    renderWithAuth(<Projects />, '/projects?new=1')
    expect(await screen.findByText('Create a new project')).toBeInTheDocument()
    expect(screen.getByTestId('location')).toHaveTextContent('/projects?new=1')
    fireEvent.click(screen.getByRole('button', { name: 'Close create project form' }))
    expect(screen.queryByText('Create a new project')).not.toBeInTheDocument()
    expect(screen.getByTestId('location')).toHaveTextContent('/projects')
  })
})

// ---------------------------------------------------------------------------
// Settings
// ---------------------------------------------------------------------------

describe('Settings page', () => {
  it('renders the profile tab with the stored account details', () => {
    seedUser()
    renderWithAuth(<Settings />)
    expect(screen.getByRole('heading', { level: 1, name: 'Settings' })).toBeInTheDocument()
    expect(screen.getByLabelText('Display name')).toHaveValue('Ada Lovelace')
    const email = screen.getByLabelText('Email')
    expect(email).toHaveValue('ada@example.com')
    expect(email).toBeDisabled()
    expect(screen.getByText('ADMIN')).toBeInTheDocument()
    expect(screen.getByText('AL')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Profile/i })).toHaveAttribute('aria-current', 'page')
  })

  it('requires a non-empty display name before saving', async () => {
    seedUser()
    renderWithAuth(<Settings />)
    fireEvent.change(screen.getByLabelText('Display name'), { target: { value: '   ' } })
    fireEvent.click(screen.getByRole('button', { name: /Save Changes/i }))
    expect(screen.getByRole('alert')).toHaveTextContent('Display name cannot be empty.')
    expect(mockedPut).not.toHaveBeenCalled()
  })

  it('saves the trimmed profile name, updates auth state and shows success', async () => {
    seedUser()
    mockedPut.mockResolvedValueOnce({ data: { ...USER, name: 'Ada King' } })
    renderWithAuth(<Settings />)
    fireEvent.change(screen.getByLabelText('Display name'), { target: { value: '  Ada King  ' } })
    fireEvent.click(screen.getByRole('button', { name: /Save Changes/i }))
    expect(await screen.findByRole('status')).toHaveTextContent('Profile updated successfully.')
    expect(mockedPut).toHaveBeenCalledWith('/auth/me', { name: 'Ada King' })
    expect(JSON.parse(localStorage.getItem('apexflow_user')!).name).toBe('Ada King')
  })

  it('falls back to the local name when the profile response has no object body', async () => {
    seedUser()
    mockedPut.mockResolvedValueOnce({ data: null })
    renderWithAuth(<Settings />)
    fireEvent.change(screen.getByLabelText('Display name'), { target: { value: 'Grace' } })
    fireEvent.click(screen.getByRole('button', { name: /Save Changes/i }))
    await screen.findByRole('status')
    expect(JSON.parse(localStorage.getItem('apexflow_user')!)).toMatchObject({
      name: 'Grace',
      email: 'ada@example.com',
    })
  })

  it('shows the profile save error detail', async () => {
    seedUser()
    mockedPut.mockRejectedValueOnce({ response: { data: { detail: 'Name is invalid' } } })
    renderWithAuth(<Settings />)
    fireEvent.click(screen.getByRole('button', { name: /Save Changes/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Name is invalid')
  })

  it('validates every password rule before calling the API', async () => {
    seedUser()
    renderWithAuth(<Settings />)
    fireEvent.click(screen.getByRole('button', { name: /Security/i }))
    const submit = screen.getByRole('button', { name: /Update password/i })
    fireEvent.click(submit)
    expect(screen.getByRole('alert')).toHaveTextContent('Enter your current password.')

    fireEvent.change(screen.getByLabelText('Current password'), { target: { value: 'oldpassword' } })
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'short' } })
    fireEvent.click(submit)
    expect(screen.getByRole('alert')).toHaveTextContent('New password must be at least 8 characters.')

    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'newpassword' } })
    fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'different1' } })
    fireEvent.click(submit)
    expect(screen.getByRole('alert')).toHaveTextContent(
      'New password and confirmation do not match.',
    )

    fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'oldpassword' } })
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'oldpassword' } })
    fireEvent.click(submit)
    expect(screen.getByRole('alert')).toHaveTextContent(
      'New password must be different from the current one.',
    )
    expect(mockedPost).not.toHaveBeenCalled()
  })

  it('changes the password, clears the fields, shows success and toggles visibility', async () => {
    seedUser()
    mockedPost.mockResolvedValueOnce({ data: { message: 'ok' } })
    renderWithAuth(<Settings />)
    fireEvent.click(screen.getByRole('button', { name: /Security/i }))
    fireEvent.change(screen.getByLabelText('Current password'), { target: { value: 'oldpassword' } })
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'newpassword' } })
    fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'newpassword' } })
    const current = screen.getByLabelText('Current password')
    expect(current).toHaveAttribute('type', 'password')
    fireEvent.click(screen.getByLabelText('Show passwords'))
    expect(current).toHaveAttribute('type', 'text')
    fireEvent.click(screen.getByRole('button', { name: /Update password/i }))
    expect(await screen.findByRole('status')).toHaveTextContent('Your password has been updated.')
    expect(mockedPost).toHaveBeenCalledWith('/auth/change-password', {
      current_password: 'oldpassword',
      new_password: 'newpassword',
    })
    expect(screen.getByLabelText('Current password')).toHaveValue('')
    expect(screen.getByLabelText('New password')).toHaveValue('')
    expect(screen.getByLabelText('Confirm new password')).toHaveValue('')
    expect(screen.getByText('Not enabled')).toBeInTheDocument()
  })

  it('shows the change-password API error', async () => {
    seedUser()
    mockedPost.mockRejectedValueOnce({ response: { data: { detail: 'Current password is incorrect' } } })
    renderWithAuth(<Settings />)
    fireEvent.click(screen.getByRole('button', { name: /Security/i }))
    fireEvent.change(screen.getByLabelText('Current password'), { target: { value: 'oldpassword' } })
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'newpassword' } })
    fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'newpassword' } })
    fireEvent.click(screen.getByRole('button', { name: /Update password/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Current password is incorrect')
  })

  it('loads notification preferences from the API and saves toggles server-side', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({
      data: { assigned: true, comments: false, status: true, digest: true },
    })
    mockedPut.mockResolvedValueOnce({
      data: { assigned: true, comments: false, status: true, digest: false },
    })
    renderWithAuth(<Settings />)
    fireEvent.click(screen.getByRole('button', { name: /Notifications/i }))

    await waitFor(() =>
      expect(mockedGet).toHaveBeenCalledWith('/notifications/preferences'),
    )
    await waitFor(() => expect(screen.getByLabelText('Comment on your ticket')).not.toBeChecked())
    expect(screen.getByLabelText('Ticket assigned to you')).toBeChecked()
    expect(screen.getByLabelText('Status change on watched ticket')).toBeChecked()
    expect(screen.getByLabelText('Daily digest email')).toBeChecked()

    fireEvent.click(screen.getByLabelText('Daily digest email'))
    expect(await screen.findByText('Notification preferences saved.')).toBeInTheDocument()
    expect(mockedPut).toHaveBeenCalledWith('/notifications/preferences', { digest: false })
    expect(screen.getByLabelText('Daily digest email')).not.toBeChecked()
  })

  it('applies server defaults when preference fields are missing from the response', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: {} })
    mockedPut.mockResolvedValueOnce({ data: { status: true } })
    renderWithAuth(<Settings />)
    fireEvent.click(screen.getByRole('button', { name: /Notifications/i }))
    await waitFor(() => expect(mockedGet).toHaveBeenCalledWith('/notifications/preferences'))
    expect(screen.getByLabelText('Ticket assigned to you')).toBeChecked()
    expect(screen.getByLabelText('Comment on your ticket')).toBeChecked()
    expect(screen.getByLabelText('Status change on watched ticket')).not.toBeChecked()

    fireEvent.click(screen.getByLabelText('Status change on watched ticket'))
    await waitFor(() =>
      expect(mockedPut).toHaveBeenCalledWith('/notifications/preferences', { status: true }),
    )
  })

  it('shows errors when preferences fail to load or save and reverts the optimistic toggle', async () => {
    seedUser()
    mockedGet.mockRejectedValueOnce({ response: { data: { detail: 'Preferences unavailable' } } })
    renderWithAuth(<Settings />)
    fireEvent.click(screen.getByRole('button', { name: /Notifications/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Preferences unavailable')
    expect(screen.getByLabelText('Ticket assigned to you')).toBeChecked()

    mockedPut.mockRejectedValueOnce({ response: { data: { detail: 'Cannot save preferences' } } })
    fireEvent.click(screen.getByLabelText('Daily digest email'))
    expect(await screen.findByRole('alert')).toHaveTextContent('Cannot save preferences')
    expect(screen.getByLabelText('Daily digest email')).toBeChecked()
  })

  it('opens the notifications tab from an AppShell ?tab=notifications link', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({
      data: { assigned: true, comments: true, status: false, digest: true },
    })
    renderWithAuth(<Settings />, '/settings?tab=notifications')
    expect(await screen.findByRole('heading', { level: 2, name: 'Notifications' })).toBeInTheDocument()
    await waitFor(() => expect(mockedGet).toHaveBeenCalledWith('/notifications/preferences'))
    expect(screen.getByRole('button', { name: /Notifications/i })).toHaveAttribute('aria-current', 'page')
  })

  it('renders the appearance tab and persists a new theme choice', async () => {
    seedUser()
    renderWithAuth(<Settings />)
    fireEvent.click(screen.getByRole('button', { name: /Appearance/i }))
    const group = screen.getByRole('radiogroup', { name: 'Colour theme' })
    expect(group).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: /System/i })).toHaveAttribute('aria-checked', 'true')
    expect(screen.getByText(/following your device/i)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('radio', { name: /Dark/i }))
    await waitFor(() => expect(screen.getByRole('radio', { name: /Dark/i })).toHaveAttribute('aria-checked', 'true'))
    expect(localStorage.getItem('apexflow_theme')).toBe('dark')
    expect(screen.getByText('dark', { selector: 'span' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('radio', { name: /Light/i }))
    await waitFor(() => expect(localStorage.getItem('apexflow_theme')).toBe('light'))
    expect(screen.getByRole('link', { name: /Back to dashboard/i })).toHaveAttribute('href', '/dashboard')
  })

  it('signs out from the settings header', () => {
    seedUser()
    renderWithAuth(<Settings />)
    fireEvent.click(screen.getByRole('button', { name: /Sign out/i }))
    expect(localStorage.getItem('apexflow_token')).toBeNull()
    expect(localStorage.getItem('apexflow_user')).toBeNull()
  })

  it('renders sensible fallbacks without a stored user', () => {
    renderWithAuth(<Settings />)
    expect(screen.getByText('No email on file')).toBeInTheDocument()
    expect(screen.getByText('MEMBER')).toBeInTheDocument()
    expect(screen.getByLabelText('Display name')).toHaveValue('')
  })
})

// ---------------------------------------------------------------------------
// TicketDetail
// ---------------------------------------------------------------------------

function makeTicket(overrides: Record<string, unknown> = {}) {
  return {
    id: 42,
    title: 'Fix checkout crash',
    description: 'Steps to reproduce',
    ticket_type: 'BUG',
    status: 'IN_PROGRESS',
    priority: 'HIGH',
    severity: 'Major',
    project_id: 3,
    reporter_id: 7,
    assignee_id: 7,
    story_points: 5,
    due_date: '2026-12-31T00:00:00Z',
    resolution: null,
    created_at: '2026-12-20T10:00:00Z',
    updated_at: '2026-12-21T10:00:00Z',
    closed_at: null,
    attachments: [],
    comments: [
      {
        id: 1,
        ticket_id: 42,
        author_id: 7,
        content: 'Looking into it',
        created_at: '2026-12-21T10:00:00Z',
      },
      {
        id: 2,
        ticket_id: 42,
        author_id: 9,
        content: 'Thanks!',
        created_at: '2026-12-22T10:00:00Z',
      },
    ],
    ...overrides,
  }
}

function renderTicketDetail(ticketId = '42') {
  return renderWithAuth(
    <Routes>
      <Route path="/tickets/:id" element={<TicketDetail />} />
      <Route path="/board" element={<div>BOARD ROUTE</div>} />
    </Routes>,
    `/tickets/${ticketId}`,
  )
}

describe('TicketDetail page', () => {
  it('loads the ticket and renders header, metadata, comments and details', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket() })
    renderTicketDetail()
    expect(await screen.findByRole('heading', { name: 'Fix checkout crash' })).toBeInTheDocument()
    expect(screen.getByText('#42')).toBeInTheDocument()
    expect(screen.getByText('BUG')).toBeInTheDocument()
    expect(screen.getByText(/HIGH priority/i)).toBeInTheDocument()
    expect(screen.getByText('Major')).toBeInTheDocument()
    expect(screen.getByText('Steps to reproduce')).toBeInTheDocument()
    expect(screen.getByText('Comments (2)')).toBeInTheDocument()
    expect(screen.getByText('Looking into it')).toBeInTheDocument()
    expect(screen.getByText('Ada Lovelace (you)')).toBeInTheDocument()
    expect(screen.getByText('User #9')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Project #3' })).toHaveAttribute('href', '/board?project=3')
    // Both reporter and assignee are the signed-in user.
    expect(screen.getAllByText('You', { selector: 'dd' })).toHaveLength(2)
    expect(screen.getByText('5')).toBeInTheDocument()
    expect(screen.getByText('In Progress', { selector: 'p' })).toBeInTheDocument()
    expect(mockedGet).toHaveBeenCalledWith('/tickets/42')
    expect(mockedGet).toHaveBeenCalledTimes(1)
  })

  it('fetches comments separately when the ticket payload does not embed them', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket({ comments: undefined }) })
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 5,
          ticket_id: 42,
          author_id: 9,
          content: 'Separate comment',
          created_at: '2026-12-22T10:00:00Z',
        },
      ],
    })
    renderTicketDetail()
    expect(await screen.findByText('Separate comment')).toBeInTheDocument()
    expect(mockedGet).toHaveBeenCalledWith('/tickets/42/comments')
    expect(screen.getByText('Comments (1)')).toBeInTheDocument()
  })

  it('degrades to no comments when the separate comment request fails', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket({ comments: undefined }) })
    mockedGet.mockRejectedValueOnce(new Error('comments down'))
    renderTicketDetail()
    expect(await screen.findByText('No comments yet. Start the discussion!')).toBeInTheDocument()
    expect(screen.getByText('Comments (0)')).toBeInTheDocument()
  })

  it('redirects to the board when the ticket is not found', async () => {
    seedUser()
    mockedGet.mockRejectedValueOnce({ response: { status: 404 } })
    renderTicketDetail()
    expect(await screen.findByText('BOARD ROUTE')).toBeInTheDocument()
  })

  it('shows the unavailable card for other load errors and retries', async () => {
    seedUser()
    mockedGet.mockRejectedValueOnce({ response: { status: 500, data: { detail: 'Server exploded' } } })
    mockedGet.mockResolvedValueOnce({ data: makeTicket() })
    renderTicketDetail()
    expect(await screen.findByRole('heading', { name: 'Ticket unavailable' })).toBeInTheDocument()
    expect(screen.getByText('Server exploded')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByRole('heading', { name: 'Fix checkout crash' })).toBeInTheDocument()
  })

  it('shows a loading skeleton before the ticket arrives', () => {
    seedUser()
    mockedGet.mockReturnValueOnce(new Promise(() => {}) as never)
    const { container } = renderTicketDetail()
    expect(container.querySelector('.animate-pulse')).not.toBeNull()
    expect(screen.queryByText('Fix checkout crash')).not.toBeInTheDocument()
  })

  it('renders fallback copy for an empty description, unassigned ticket and missing user', async () => {
    mockedGet.mockResolvedValueOnce({
      data: makeTicket({
        description: null,
        assignee_id: null,
        reporter_id: 99,
        severity: null,
        story_points: null,
        due_date: null,
        comments: [],
      }),
    })
    renderTicketDetail()
    expect(await screen.findByText('No description added yet.')).toBeInTheDocument()
    expect(screen.getByText('Unassigned')).toBeInTheDocument()
    expect(screen.getByText('User #99')).toBeInTheDocument()
    expect(screen.getByText('No comments yet. Start the discussion!')).toBeInTheDocument()
    expect(screen.queryByText('Story points')).not.toBeInTheDocument()
    expect(screen.queryByText('Due')).not.toBeInTheDocument()
  })

  it('posts a new comment and reloads the ticket', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket() })
    mockedPost.mockResolvedValueOnce({ data: { id: 3 } })
    mockedGet.mockResolvedValueOnce({
      data: makeTicket({
        comments: [
          ...makeTicket().comments,
          {
            id: 3,
            ticket_id: 42,
            author_id: 7,
            content: 'Fixed in #123',
            created_at: '2026-12-23T10:00:00Z',
          },
        ],
      }),
    })
    renderTicketDetail()
    await screen.findByRole('heading', { name: 'Fix checkout crash' })
    const send = screen.getByRole('button', { name: /Send/i })
    expect(send).toBeDisabled()
    fireEvent.change(screen.getByLabelText('Write a comment'), { target: { value: '  Fixed in #123  ' } })
    expect(send).toBeEnabled()
    fireEvent.click(send)
    expect(await screen.findByText('Fixed in #123')).toBeInTheDocument()
    expect(mockedPost).toHaveBeenCalledWith('/tickets/42/comments', { content: 'Fixed in #123' })
    expect(mockedGet).toHaveBeenCalledTimes(2)
    expect(screen.getByLabelText('Write a comment')).toHaveValue('')
  })

  it('shows the comment error without clearing the draft', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket() })
    mockedPost.mockRejectedValueOnce({ response: { data: { detail: 'Comment is too long' } } })
    renderTicketDetail()
    await screen.findByRole('heading', { name: 'Fix checkout crash' })
    fireEvent.change(screen.getByLabelText('Write a comment'), { target: { value: 'Draft' } })
    fireEvent.click(screen.getByRole('button', { name: /Send/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Comment is too long')
    expect(screen.getByLabelText('Write a comment')).toHaveValue('Draft')
  })

  it('updates the ticket status and reflects the DONE state', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket() })
    mockedPut.mockResolvedValueOnce({
      data: { id: 42, status: 'DONE', closed_at: '2026-12-24T10:00:00Z' },
    })
    renderTicketDetail()
    await screen.findByRole('heading', { name: 'Fix checkout crash' })
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'DONE' } })
    await waitFor(() =>
      expect(mockedPut).toHaveBeenCalledWith('/tickets/42', { status: 'DONE' }),
    )
    expect(await screen.findByText('This ticket is complete.')).toBeInTheDocument()
    expect(screen.getByText(/Completed on/)).toBeInTheDocument()
    expect(screen.getByText('Closed')).toBeInTheDocument()
  })

  it('reverts the optimistic status change and shows the API error', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket() })
    mockedPut.mockRejectedValueOnce({ response: { data: { detail: 'Transition not allowed' } } })
    renderTicketDetail()
    await screen.findByRole('heading', { name: 'Fix checkout crash' })
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'DONE' } })
    expect(await screen.findByRole('alert')).toHaveTextContent('Transition not allowed')
    expect(screen.getByLabelText('Status')).toHaveValue('IN_PROGRESS')
    expect(screen.getByText('In Progress', { selector: 'p' })).toBeInTheDocument()
  })

  it('ignores selection of the current status', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket() })
    renderTicketDetail()
    await screen.findByRole('heading', { name: 'Fix checkout crash' })
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'IN_PROGRESS' } })
    expect(mockedPut).not.toHaveBeenCalled()
  })

  it('confirms, cancels and completes deletion', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket() })
    renderTicketDetail()
    await screen.findByRole('heading', { name: 'Fix checkout crash' })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Delete Ticket/i }))
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    expect(screen.getByText('Delete ticket #42?')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Delete Ticket/i }))
    mockedDelete.mockResolvedValueOnce({ data: null })
    fireEvent.click(screen.getByRole('button', { name: /Delete permanently/i }))
    expect(await screen.findByText('BOARD ROUTE')).toBeInTheDocument()
    expect(mockedDelete).toHaveBeenCalledWith('/tickets/42')
  })

  it('keeps the ticket and reports the error when deletion fails', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket() })
    mockedDelete.mockRejectedValueOnce({ response: { data: { detail: 'Cannot delete ticket' } } })
    renderTicketDetail()
    await screen.findByRole('heading', { name: 'Fix checkout crash' })
    fireEvent.click(screen.getByRole('button', { name: /Delete Ticket/i }))
    fireEvent.click(screen.getByRole('button', { name: /Delete permanently/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Cannot delete ticket')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Fix checkout crash' })).toBeInTheDocument()
  })

  it('lists embedded attachments with human-readable sizes', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({
      data: makeTicket({
        attachments: [
          {
            id: 11,
            ticket_id: 42,
            file_name: 'error-log.txt',
            file_url: '/tickets/attachments/11/download',
            file_size: 2048,
            uploaded_by_id: 7,
            created_at: '2026-12-22T10:00:00Z',
          },
        ],
      }),
    })
    renderTicketDetail()
    expect(await screen.findByText('Attachments (1)')).toBeInTheDocument()
    expect(screen.getByText('error-log.txt')).toBeInTheDocument()
    expect(screen.getByText('2.0 KB')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Download error-log.txt' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Delete error-log.txt' })).toBeInTheDocument()
  })

  it('fetches attachments separately when the ticket payload does not embed them', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket({ attachments: undefined }) })
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 12,
          ticket_id: 42,
          file_name: 'screenshot.png',
          file_url: '/tickets/attachments/12/download',
          file_size: 1024,
          uploaded_by_id: 7,
          created_at: '2026-12-22T10:00:00Z',
        },
      ],
    })
    renderTicketDetail()
    expect(await screen.findByText('screenshot.png')).toBeInTheDocument()
    expect(mockedGet).toHaveBeenCalledWith('/tickets/42/attachments')
    expect(screen.getByText('Attachments (1)')).toBeInTheDocument()
  })

  it('degrades to no attachments when the fallback request fails', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket({ comments: [], attachments: undefined }) })
    mockedGet.mockRejectedValueOnce(new Error('attachments down'))
    renderTicketDetail()
    expect(await screen.findByText('No attachments yet.')).toBeInTheDocument()
    expect(screen.getByText('Attachments (0)')).toBeInTheDocument()
  })

  it('uploads an attachment as multipart form data and appends it to the list', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket() })
    mockedPost.mockResolvedValueOnce({
      data: {
        id: 21,
        ticket_id: 42,
        file_name: 'notes.pdf',
        file_url: '/tickets/attachments/21/download',
        file_size: 3040,
        uploaded_by_id: 7,
        created_at: '2026-12-23T10:00:00Z',
      },
    })
    renderTicketDetail()
    await screen.findByRole('heading', { name: 'Fix checkout crash' })
    const file = new File(['hello'], 'notes.pdf', { type: 'application/pdf' })
    fireEvent.change(screen.getByLabelText('Upload attachment'), { target: { files: [file] } })
    expect(await screen.findByText('notes.pdf')).toBeInTheDocument()
    expect(mockedPost).toHaveBeenCalledWith(
      '/tickets/42/attachments/upload',
      expect.any(FormData),
      { headers: { 'Content-Type': 'multipart/form-data' } },
    )
    expect(screen.getByText('Attachments (1)')).toBeInTheDocument()
    expect(screen.getByText('3.0 KB')).toBeInTheDocument()
  })

  it('shows the API error when an attachment upload fails', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({ data: makeTicket() })
    mockedPost.mockRejectedValueOnce({ response: { data: { detail: 'Attachment exceeds 10485760 bytes' } } })
    renderTicketDetail()
    await screen.findByRole('heading', { name: 'Fix checkout crash' })
    const file = new File(['x'], 'huge.bin', { type: 'application/octet-stream' })
    fireEvent.change(screen.getByLabelText('Upload attachment'), { target: { files: [file] } })
    expect(await screen.findByRole('alert')).toHaveTextContent('Attachment exceeds 10485760 bytes')
    expect(screen.getByText('Attachments (0)')).toBeInTheDocument()
  })

  it('downloads an attachment as a blob and revokes the object URL', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({
      data: makeTicket({
        attachments: [
          {
            id: 11,
            ticket_id: 42,
            file_name: 'error-log.txt',
            file_url: '/tickets/attachments/11/download',
            file_size: 2048,
          },
        ],
      }),
    })
    mockedGet.mockResolvedValueOnce({ data: new Blob(['log'], { type: 'text/plain' }) })
    const createObjectURL = vi.fn(() => 'blob:mock-url')
    const revokeObjectURL = vi.fn()
    Object.defineProperty(URL, 'createObjectURL', { value: createObjectURL, configurable: true })
    Object.defineProperty(URL, 'revokeObjectURL', { value: revokeObjectURL, configurable: true })
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    renderTicketDetail()
    await screen.findByText('error-log.txt')
    fireEvent.click(screen.getByRole('button', { name: 'Download error-log.txt' }))
    await waitFor(() =>
      expect(mockedGet).toHaveBeenCalledWith('/tickets/attachments/11/download', {
        responseType: 'blob',
      }),
    )
    await waitFor(() => expect(clickSpy).toHaveBeenCalled())
    expect(createObjectURL).toHaveBeenCalled()
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:mock-url')
    clickSpy.mockRestore()
  })

  it('reports the download error when the attachment request fails', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({
      data: makeTicket({
        attachments: [
          {
            id: 11,
            ticket_id: 42,
            file_name: 'error-log.txt',
            file_url: '/tickets/attachments/11/download',
            file_size: 2048,
          },
        ],
      }),
    })
    mockedGet.mockRejectedValueOnce({ response: { data: { detail: 'Attachment file not found' } } })
    renderTicketDetail()
    await screen.findByText('error-log.txt')
    fireEvent.click(screen.getByRole('button', { name: 'Download error-log.txt' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Attachment file not found')
  })

  it('deletes an attachment and removes it from the list', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({
      data: makeTicket({
        attachments: [
          {
            id: 11,
            ticket_id: 42,
            file_name: 'error-log.txt',
            file_url: '/tickets/attachments/11/download',
            file_size: 2048,
          },
        ],
      }),
    })
    mockedDelete.mockResolvedValueOnce({ data: null })
    renderTicketDetail()
    await screen.findByText('error-log.txt')
    fireEvent.click(screen.getByRole('button', { name: 'Delete error-log.txt' }))
    await waitFor(() => expect(mockedDelete).toHaveBeenCalledWith('/tickets/attachments/11'))
    expect(screen.queryByText('error-log.txt')).not.toBeInTheDocument()
    expect(screen.getByText('No attachments yet.')).toBeInTheDocument()
  })

  it('keeps the attachment and reports the API error when deletion fails', async () => {
    seedUser()
    mockedGet.mockResolvedValueOnce({
      data: makeTicket({
        attachments: [
          {
            id: 11,
            ticket_id: 42,
            file_name: 'error-log.txt',
            file_url: '/tickets/attachments/11/download',
            file_size: 2048,
          },
        ],
      }),
    })
    mockedDelete.mockRejectedValueOnce({ response: { data: { detail: 'Not allowed' } } })
    renderTicketDetail()
    await screen.findByText('error-log.txt')
    fireEvent.click(screen.getByRole('button', { name: 'Delete error-log.txt' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Not allowed')
    expect(screen.getByText('error-log.txt')).toBeInTheDocument()
  })
})

// ---------------------------------------------------------------------------
// App routing
// ---------------------------------------------------------------------------

describe('App routing', () => {
  function renderApp(path: string) {
    window.history.pushState({}, '', path)
    return render(
      <ThemeProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ThemeProvider>,
    )
  }

  it('renders the marketing landing page at the root', () => {
    renderApp('/')
    expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument()
    expect(screen.getAllByText(/ApexFlow/i).length).toBeGreaterThan(0)
    expect(screen.getByRole('link', { name: /Log in/i })).toHaveAttribute('href', '/login')
  })

  it('redirects unauthenticated users from protected routes to /login', async () => {
    renderApp('/dashboard')
    expect(await screen.findByRole('heading', { level: 1, name: 'Welcome back' })).toBeInTheDocument()
    expect(window.location.pathname).toBe('/login')
  })

  it('redirects authenticated users away from /login to /dashboard', async () => {
    seedUser()
    mockedGet.mockResolvedValue({ data: [] })
    renderApp('/login')
    expect(await screen.findByText('Total Tickets')).toBeInTheDocument()
    expect(window.location.pathname).toBe('/dashboard')
  })

  it('renders the dashboard inside the app shell for authenticated users', async () => {
    seedUser()
    mockedGet.mockResolvedValue({ data: [] })
    renderApp('/dashboard')
    expect(await screen.findByText('Total Tickets')).toBeInTheDocument()
    // "Dashboard" is both the shell page title and the page heading.
    expect(screen.getAllByRole('heading', { level: 1, name: 'Dashboard' }).length).toBeGreaterThan(0)
    expect(screen.getByRole('navigation', { name: 'Main navigation' })).toBeInTheDocument()
    expect(screen.getByText('Total Tickets')).toBeInTheDocument()
  })

  it('renders the board route and legacy /tickets redirect', async () => {
    seedUser()
    mockedGet.mockResolvedValue({ data: [] })
    renderApp('/tickets')
    expect(await screen.findByRole('navigation', { name: 'Main navigation' })).toBeInTheDocument()
    expect(window.location.pathname).toBe('/board')
    expect(screen.getAllByText('Kanban Board', { selector: 'h1' }).length).toBeGreaterThan(0)
  })

  it('renders the projects route inside the app shell', async () => {
    seedUser()
    mockedGet.mockResolvedValue({ data: [] })
    renderApp('/projects')
    expect(await screen.findByText('No projects yet')).toBeInTheDocument()
  })

  it('shows the 404 page for unknown routes', () => {
    renderApp('/does-not-exist')
    expect(screen.getByText('404')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'This page took a different flow' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to home' })).toHaveAttribute('href', '/')
  })

  it('renders the public features and pricing routes', () => {
    const { unmount } = renderApp('/pricing')
    expect(screen.getByRole('navigation')).toBeInTheDocument()
    expect(document.title).toBe('ApexFlow | Pricing')
    unmount()
    renderApp('/features')
    expect(screen.getByRole('navigation')).toBeInTheDocument()
    expect(document.title).toBe('ApexFlow | Features')
  })

  it('renders the sprints route inside the app shell', async () => {
    seedUser()
    mockedGet.mockResolvedValue({ data: [] })
    renderApp('/sprints')
    expect(await screen.findByText('No projects yet')).toBeInTheDocument()
    expect(document.title).toBe('ApexFlow | Sprints')
    expect(screen.getByRole('navigation', { name: 'Main navigation' })).toBeInTheDocument()
  })

  it('renders the forgot-password and reset-password routes', async () => {
    const forgot = renderApp('/forgot-password')
    expect(screen.getByRole('heading', { level: 1, name: 'Forgot password?' })).toBeInTheDocument()
    expect(document.title).toBe('ApexFlow | Forgot Password')
    forgot.unmount()

    renderApp('/reset-password?token=abc')
    expect(screen.getByRole('heading', { level: 1, name: 'Reset password' })).toBeInTheDocument()
    expect(document.title).toBe('ApexFlow | Reset Password')
  })

  it('renders the OAuth callback route', async () => {
    window.history.pushState({}, '', '/oauth/callback?error=access_denied')
    render(
      <ThemeProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ThemeProvider>,
    )
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Sign-in was cancelled or denied by the provider (access_denied).',
    )
    expect(document.title).toBe('ApexFlow | Signing In')
  })

  it('sets a distinct ApexFlow browser title for every main route', async () => {
    const publicTitles: [string, string][] = [
      ['/', 'ApexFlow | Homepage'],
      ['/login', 'ApexFlow | Login'],
      ['/register', 'ApexFlow | Create Account'],
    ]
    for (const [path, title] of publicTitles) {
      window.history.pushState({}, '', path)
      const view = render(
        <ThemeProvider>
          <AuthProvider>
            <App />
          </AuthProvider>
        </ThemeProvider>,
      )
      await waitFor(() => expect(document.title).toBe(title))
      view.unmount()
    }

    seedUser()
    mockedGet.mockResolvedValue({ data: [] })
    const privateTitles: [string, string][] = [
      ['/dashboard', 'ApexFlow | Dashboard'],
      ['/board', 'ApexFlow | Kanban Board'],
      ['/tickets/new', 'ApexFlow | New Ticket'],
      ['/tickets/42', 'ApexFlow | Ticket Details'],
      ['/projects', 'ApexFlow | Projects'],
      ['/settings', 'ApexFlow | Settings'],
      ['/does-not-exist', 'ApexFlow | Page Not Found'],
    ]
    for (const [path, title] of privateTitles) {
      window.history.pushState({}, '', path)
      const view = render(
        <ThemeProvider>
          <AuthProvider>
            <App />
          </AuthProvider>
        </ThemeProvider>,
      )
      await waitFor(() => expect(document.title).toBe(title))
      view.unmount()
    }
  })
})
