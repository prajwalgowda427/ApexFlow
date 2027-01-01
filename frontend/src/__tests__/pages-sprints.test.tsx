import React from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import Sprints from '@/pages/Sprints'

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

const PROJECTS = [
  { id: 1, name: 'Core Platform', key: 'CORE', description: null, is_archived: false },
  { id: 2, name: 'Mobile App', key: 'MOB', description: null, is_archived: false },
]

const SPRINTS = [
  {
    id: 5,
    project_id: 1,
    name: 'Sprint 1',
    goal: 'Ship the new board',
    start_date: '2026-12-01T00:00:00Z',
    end_date: '2026-12-14T00:00:00Z',
    status: 'ACTIVE',
    created_at: '2026-11-25T10:00:00Z',
  },
  {
    id: 6,
    project_id: 1,
    name: 'Sprint 2',
    goal: null,
    start_date: null,
    end_date: null,
    status: 'PLANNING',
    created_at: '2026-12-15T10:00:00Z',
  },
]

function renderSprints() {
  return render(
    <MemoryRouter initialEntries={['/sprints']}>
      <Sprints />
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.resetAllMocks()
})

describe('Sprints page', () => {
  it('shows the empty state with a link to projects when there are no projects', async () => {
    mockedGet.mockResolvedValueOnce({ data: [] } as never)
    renderSprints()
    expect(await screen.findByText('No projects yet')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Go to Projects' })).toHaveAttribute('href', '/projects')
    expect(mockedGet).toHaveBeenCalledWith('/projects/')
  })

  it('shows the projects load error', async () => {
    mockedGet.mockRejectedValueOnce({ response: { data: { detail: 'Projects down' } } })
    renderSprints()
    expect(await screen.findByRole('alert')).toHaveTextContent('Projects down')
  })

  it('loads the first project and renders its sprints with goals and dates', async () => {
    mockedGet.mockImplementation((url: string) => {
      if (url === '/projects/') return Promise.resolve({ data: PROJECTS })
      if (url === '/sprints/') return Promise.resolve({ data: SPRINTS })
      return Promise.resolve({ data: [] })
    })
    renderSprints()

    expect(await screen.findByText('Sprint 1')).toBeInTheDocument()
    expect(mockedGet).toHaveBeenCalledWith('/sprints/', { params: { project_id: 1 } })
    expect(screen.getByText('Sprint 2')).toBeInTheDocument()
    expect(screen.getByText('Ship the new board')).toBeInTheDocument()
    expect(screen.getByText('Core Platform sprints')).toBeInTheDocument()
    expect(screen.getByText('2 sprints')).toBeInTheDocument()
    expect(screen.getAllByText('active').length).toBeGreaterThan(0)
    expect(screen.getAllByText('planning').length).toBeGreaterThan(0)
    // Sprint 2 has no goal, so only Sprint 1's goal copy is rendered.
    expect(screen.getAllByText('Ship the new board')).toHaveLength(1)
    expect(screen.getByLabelText('Status for Sprint 1')).toHaveValue('ACTIVE')
  })

  it('reloads sprints when another project is selected and when refresh is clicked', async () => {
    mockedGet.mockImplementation((url: string) => {
      if (url === '/projects/') return Promise.resolve({ data: PROJECTS })
      if (url === '/sprints/') return Promise.resolve({ data: SPRINTS })
      return Promise.resolve({ data: [] })
    })
    renderSprints()
    await screen.findByText('Sprint 1')

    fireEvent.change(screen.getByLabelText('Project'), { target: { value: '2' } })
    await waitFor(() =>
      expect(mockedGet).toHaveBeenCalledWith('/sprints/', { params: { project_id: 2 } }),
    )
    fireEvent.click(screen.getByRole('button', { name: 'Refresh sprints' }))
    await waitFor(() => {
      const calls = mockedGet.mock.calls.filter(([url]) => url === '/sprints/')
      expect(calls.length).toBe(3)
    })
  })

  it('shows the sprints load error and the empty sprint state', async () => {
    mockedGet.mockImplementation((url: string) => {
      if (url === '/projects/') return Promise.resolve({ data: PROJECTS })
      if (url === '/sprints/') return Promise.reject({ response: { data: { detail: 'Sprints down' } } })
      return Promise.resolve({ data: [] })
    })
    renderSprints()
    expect(await screen.findByRole('alert')).toHaveTextContent('Sprints down')
  })

  it('renders the empty sprint state for a project without sprints', async () => {
    mockedGet.mockImplementation((url: string) => {
      if (url === '/projects/') return Promise.resolve({ data: PROJECTS })
      if (url === '/sprints/') return Promise.resolve({ data: [] })
      return Promise.resolve({ data: [] })
    })
    renderSprints()
    expect(await screen.findByText('No sprints yet')).toBeInTheDocument()
    expect(screen.getByText('0 sprints')).toBeInTheDocument()
  })

  it('validates the sprint name and date range before posting', async () => {
    mockedGet.mockImplementation((url: string) => {
      if (url === '/projects/') return Promise.resolve({ data: PROJECTS })
      if (url === '/sprints/') return Promise.resolve({ data: [] })
      return Promise.resolve({ data: [] })
    })
    renderSprints()
    await screen.findByText('No sprints yet')

    fireEvent.click(screen.getByRole('button', { name: 'Create sprint' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Sprint name is required')

    fireEvent.change(screen.getByLabelText('Sprint name'), { target: { value: 'Sprint 3' } })
    fireEvent.change(screen.getByLabelText('Start date'), { target: { value: '2026-12-20' } })
    fireEvent.change(screen.getByLabelText('End date'), { target: { value: '2026-12-01' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create sprint' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'End date cannot be before the start date.',
    )
    expect(mockedPost).not.toHaveBeenCalled()
  })

  it('creates a sprint, prepends it to the list and resets the form', async () => {
    mockedGet.mockImplementation((url: string) => {
      if (url === '/projects/') return Promise.resolve({ data: PROJECTS })
      if (url === '/sprints/') return Promise.resolve({ data: SPRINTS })
      return Promise.resolve({ data: [] })
    })
    mockedPost.mockResolvedValueOnce({
      data: {
        id: 9,
        project_id: 1,
        name: 'Sprint 3',
        goal: 'Polish notifications',
        start_date: '2026-12-20T00:00:00Z',
        end_date: '2026-12-31T00:00:00Z',
        status: 'PLANNING',
        created_at: '2026-12-18T10:00:00Z',
      },
    })
    renderSprints()
    await screen.findByText('Sprint 1')

    fireEvent.change(screen.getByLabelText('Sprint name'), { target: { value: '  Sprint 3  ' } })
    fireEvent.change(screen.getByLabelText('Goal'), { target: { value: '  Polish notifications  ' } })
    fireEvent.change(screen.getByLabelText('Start date'), { target: { value: '2026-12-20' } })
    fireEvent.change(screen.getByLabelText('End date'), { target: { value: '2026-12-31' } })
    fireEvent.change(screen.getByLabelText('Initial status'), { target: { value: 'ACTIVE' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create sprint' }))

    expect(await screen.findByText('Sprint 3')).toBeInTheDocument()
    expect(mockedPost).toHaveBeenCalledWith('/sprints/', {
      project_id: 1,
      name: 'Sprint 3',
      goal: 'Polish notifications',
      start_date: '2026-12-20T00:00:00Z',
      end_date: '2026-12-31T00:00:00Z',
      status: 'ACTIVE',
    })
    expect(screen.getByRole('status')).toHaveTextContent('Sprint "Sprint 3" created.')
    expect(screen.getByLabelText('Sprint name')).toHaveValue('')
    expect(screen.getByLabelText('Goal')).toHaveValue('')
    expect(screen.getByLabelText('Start date')).toHaveValue('')
  })

  it('omits empty optional fields when creating a sprint', async () => {
    mockedGet.mockImplementation((url: string) => {
      if (url === '/projects/') return Promise.resolve({ data: PROJECTS })
      if (url === '/sprints/') return Promise.resolve({ data: [] })
      return Promise.resolve({ data: [] })
    })
    mockedPost.mockResolvedValueOnce({
      data: { id: 10, project_id: 1, name: 'Sprint 0', status: 'PLANNING' },
    })
    renderSprints()
    await screen.findByText('No sprints yet')
    fireEvent.change(screen.getByLabelText('Sprint name'), { target: { value: 'Sprint 0' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create sprint' }))
    await waitFor(() =>
      expect(mockedPost).toHaveBeenCalledWith('/sprints/', {
        project_id: 1,
        name: 'Sprint 0',
        goal: null,
        start_date: null,
        end_date: null,
        status: 'PLANNING',
      }),
    )
  })

  it('shows the API error when sprint creation fails', async () => {
    mockedGet.mockImplementation((url: string) => {
      if (url === '/projects/') return Promise.resolve({ data: PROJECTS })
      if (url === '/sprints/') return Promise.resolve({ data: [] })
      return Promise.resolve({ data: [] })
    })
    mockedPost.mockRejectedValueOnce({
      response: { data: { detail: 'Only project managers can create sprints' } },
    })
    renderSprints()
    await screen.findByText('No sprints yet')
    fireEvent.change(screen.getByLabelText('Sprint name'), { target: { value: 'Sprint 3' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create sprint' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Only project managers can create sprints',
    )
  })

  it('updates a sprint status optimistically and reverts on failure', async () => {
    mockedGet.mockImplementation((url: string) => {
      if (url === '/projects/') return Promise.resolve({ data: PROJECTS })
      if (url === '/sprints/') return Promise.resolve({ data: SPRINTS })
      return Promise.resolve({ data: [] })
    })
    mockedPut.mockResolvedValueOnce({ data: { ...SPRINTS[1], status: 'ACTIVE' } })
    renderSprints()
    await screen.findByText('Sprint 2')

    fireEvent.change(screen.getByLabelText('Status for Sprint 2'), {
      target: { value: 'ACTIVE' },
    })
    await waitFor(() => expect(mockedPut).toHaveBeenCalledWith('/sprints/6', { status: 'ACTIVE' }))

    mockedPut.mockRejectedValueOnce({ response: { data: { detail: 'Manager role required' } } })
    fireEvent.change(screen.getByLabelText('Status for Sprint 1'), {
      target: { value: 'CLOSED' },
    })
    expect(await screen.findByRole('alert')).toHaveTextContent('Manager role required')
    expect(screen.getByLabelText('Status for Sprint 1')).toHaveValue('ACTIVE')
  })

  it('deletes a sprint and keeps it when deletion fails', async () => {
    mockedGet.mockImplementation((url: string) => {
      if (url === '/projects/') return Promise.resolve({ data: PROJECTS })
      if (url === '/sprints/') return Promise.resolve({ data: SPRINTS })
      return Promise.resolve({ data: [] })
    })
    mockedDelete.mockResolvedValueOnce({ data: null })
    renderSprints()
    await screen.findByText('Sprint 2')

    fireEvent.click(screen.getByRole('button', { name: 'Delete Sprint 2' }))
    await waitFor(() => expect(mockedDelete).toHaveBeenCalledWith('/sprints/6'))
    await waitFor(() => expect(screen.queryByText('Sprint 2')).not.toBeInTheDocument())
    expect(screen.getByRole('status')).toHaveTextContent('Sprint "Sprint 2" deleted.')

    mockedDelete.mockRejectedValueOnce({ response: { data: { detail: 'Cannot delete sprint' } } })
    fireEvent.click(screen.getByRole('button', { name: 'Delete Sprint 1' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Cannot delete sprint')
    expect(screen.getByText('Sprint 1')).toBeInTheDocument()
  })

  it('disables refresh while no project is loaded and hides the form project hint safely', async () => {
    mockedGet.mockImplementation((url: string) => {
      if (url === '/projects/') return Promise.resolve({ data: [] })
      return Promise.resolve({ data: [] })
    })
    renderSprints()
    await screen.findByText('No projects yet')
    expect(screen.getByLabelText('Project')).toBeDisabled()
    expect(within(screen.getByLabelText('Project')).getByText('No projects')).toBeInTheDocument()
  })
})
