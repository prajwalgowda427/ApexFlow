import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import axios from 'axios'
import api from '@/lib/api'
import {
  PRIORITY_META,
  STATUS_META,
  STATUS_OPTIONS,
  TYPE_META,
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

const originalAdapter = api.defaults.adapter

type AdapterConfig = {
  headers: Record<string, unknown>
  url?: string
  method?: string
  data?: unknown
}

function useAdapter(responder: (config: AdapterConfig) => { status: number; data?: unknown }) {
  const calls: AdapterConfig[] = []
  api.defaults.adapter = (async (config: AdapterConfig) => {
    calls.push(config)
    const outcome = responder(config)
    const response = {
      data: outcome.data ?? {},
      status: outcome.status,
      statusText: String(outcome.status),
      headers: {},
      config,
    }
    if (outcome.status >= 400) {
      // Axios core rejects non-2xx adapter results via settle(); a hand written
      // adapter has to raise the AxiosError itself so interceptors see it.
      const error = Object.assign(new Error(`Request failed with status code ${outcome.status}`), {
        isAxiosError: true,
        config,
        response,
      })
      throw error
    }
    return response
  }) as unknown as typeof api.defaults.adapter
  return calls
}

afterEach(() => {
  api.defaults.adapter = originalAdapter
  localStorage.clear()
  vi.restoreAllMocks()
})

describe('api client configuration', () => {
  it('uses the configured API base URL', () => {
    expect(api.defaults.baseURL).toBe('http://localhost:8000')
  })

  it('sends JSON content type by default', async () => {
    const calls = useAdapter(() => ({ status: 200, data: {} }))
    await api.post('/tickets/', { title: 'Hello' })
    const headers = calls[0].headers
    expect(headers['Content-Type'] ?? headers['content-type']).toBe('application/json')
  })
})

describe('api request interceptor', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('attaches the stored JWT as a Bearer token', async () => {
    localStorage.setItem('apexflow_token', 'abc.def.ghi')
    const calls = useAdapter(() => ({ status: 200, data: { ok: true } }))
    const res = await api.get('/tickets/')
    expect(res.data).toEqual({ ok: true })
    const auth = calls[0].headers.Authorization ?? calls[0].headers.authorization
    expect(auth).toBe('Bearer abc.def.ghi')
    expect(calls[0].url).toBe('/tickets/')
    expect(calls[0].method).toBe('get')
  })

  it('does not attach Authorization when no token is stored', async () => {
    const calls = useAdapter(() => ({ status: 200, data: [] }))
    await api.get('/tickets/')
    expect(calls[0].headers.Authorization).toBeUndefined()
    expect(calls[0].headers.authorization).toBeUndefined()
  })

  it('forwards method, url and body for writes', async () => {
    const calls = useAdapter(() => ({ status: 200, data: { id: 1 } }))
    await api.post('/tickets/', { title: 'Hello' })
    expect(calls[0].method).toBe('post')
    expect(calls[0].url).toBe('/tickets/')
    expect(JSON.parse(String(calls[0].data))).toEqual({ title: 'Hello' })
  })
})

// jsdom does not implement navigation, so assigning window.location.href is
// observable only through the side effects (storage cleared, state reset).
describe('api response interceptor', () => {
  beforeEach(() => {
    localStorage.clear()
    localStorage.setItem('apexflow_token', 'token')
    localStorage.setItem('apexflow_user', JSON.stringify({ id: 1, name: 'A' }))
  })

  it('returns successful responses untouched', async () => {
    useAdapter(() => ({ status: 200, data: { value: 42 } }))
    const res = await api.get('/anything')
    expect(res.status).toBe(200)
    expect(res.data).toEqual({ value: 42 })
    expect(localStorage.getItem('apexflow_token')).toBe('token')
    expect(localStorage.getItem('apexflow_user')).not.toBeNull()
  })

  it('clears stored auth on 401', async () => {
    useAdapter(() => ({ status: 401, data: { detail: 'Not authenticated' } }))
    await expect(api.get('/tickets/')).rejects.toBeTruthy()
    expect(localStorage.getItem('apexflow_token')).toBeNull()
    expect(localStorage.getItem('apexflow_user')).toBeNull()
  })

  it.each([400, 403, 404, 422, 500])('does not clear auth on %i', async (status) => {
    useAdapter(() => ({ status, data: { detail: 'nope' } }))
    await expect(api.get('/tickets/')).rejects.toBeTruthy()
    expect(localStorage.getItem('apexflow_token')).toBe('token')
    expect(localStorage.getItem('apexflow_user')).not.toBeNull()
  })

  it('rejects network errors without touching storage', async () => {
    api.defaults.adapter = async () => {
      throw new Error('Network Error')
    }
    await expect(api.get('/tickets/')).rejects.toThrow('Network Error')
    expect(localStorage.getItem('apexflow_token')).toBe('token')
  })

  it('refreshes the access token once and retries the failed request', async () => {
    localStorage.setItem('apexflow_token', 'old-token')
    localStorage.setItem('apexflow_refresh_token', 'refresh-1')
    const postSpy = vi.spyOn(axios, 'post').mockResolvedValue({
      data: { access_token: 'new-token', refresh_token: 'refresh-2' },
    })
    const calls = useAdapter((config) => {
      const auth = config.headers.Authorization ?? config.headers.authorization
      if (auth === 'Bearer old-token') return { status: 401, data: { detail: 'expired' } }
      return { status: 200, data: { ok: true } }
    })
    const res = await api.get('/tickets/')
    expect(res.data).toEqual({ ok: true })
    expect(postSpy).toHaveBeenCalledWith('http://localhost:8000/auth/refresh', {
      refresh_token: 'refresh-1',
    })
    expect(localStorage.getItem('apexflow_token')).toBe('new-token')
    expect(localStorage.getItem('apexflow_refresh_token')).toBe('refresh-2')
    expect(localStorage.getItem('apexflow_user')).not.toBeNull()
    expect(calls.length).toBe(2)
  })

  it('shares one refresh request between concurrent 401 responses', async () => {
    localStorage.setItem('apexflow_token', 'old-token')
    localStorage.setItem('apexflow_refresh_token', 'refresh-1')
    const postSpy = vi.spyOn(axios, 'post').mockResolvedValue({
      data: { access_token: 'new-token' },
    })
    const calls = useAdapter((config) => {
      const auth = config.headers.Authorization ?? config.headers.authorization
      if (auth === 'Bearer old-token') return { status: 401, data: { detail: 'expired' } }
      return { status: 200, data: { url: config.url } }
    })
    const [first, second] = await Promise.all([api.get('/tickets/'), api.get('/projects/')])
    expect(first.data.url).toBe('/tickets/')
    expect(second.data.url).toBe('/projects/')
    expect(postSpy).toHaveBeenCalledTimes(1)
    expect(calls.length).toBe(4)
    expect(localStorage.getItem('apexflow_refresh_token')).toBe('refresh-1')
  })

  it('clears the session when the refresh token is rejected', async () => {
    localStorage.setItem('apexflow_token', 'old-token')
    localStorage.setItem('apexflow_refresh_token', 'expired-refresh')
    const postSpy = vi.spyOn(axios, 'post').mockRejectedValue(new Error('invalid refresh'))
    useAdapter(() => ({ status: 401, data: { detail: 'expired' } }))
    await expect(api.get('/tickets/')).rejects.toBeTruthy()
    expect(postSpy).toHaveBeenCalledTimes(1)
    expect(localStorage.getItem('apexflow_token')).toBeNull()
    expect(localStorage.getItem('apexflow_refresh_token')).toBeNull()
    expect(localStorage.getItem('apexflow_user')).toBeNull()
  })

  it('does not try to refresh when a login request itself returns 401', async () => {
    localStorage.setItem('apexflow_refresh_token', 'refresh-1')
    const postSpy = vi.spyOn(axios, 'post')
    useAdapter(() => ({ status: 401, data: { detail: 'Bad credentials' } }))
    await expect(api.post('/auth/login', {})).rejects.toBeTruthy()
    expect(postSpy).not.toHaveBeenCalled()
    expect(localStorage.getItem('apexflow_token')).toBeNull()
    expect(localStorage.getItem('apexflow_refresh_token')).toBeNull()
  })
})

describe('formatFileSize', () => {
  it.each([
    [0, '0 B'],
    [512, '512 B'],
    [2048, '2.0 KB'],
    [1536 * 1024, '1.5 MB'],
    [undefined, '0 B'],
    [Number.NaN, '0 B'],
  ])('formats %j bytes as %s', (bytes, expected) => {
    expect(formatFileSize(bytes as number | undefined)).toBe(expected)
  })
})

describe('getApiError', () => {
  it('returns a non-empty string detail from FastAPI', () => {
    const err = { response: { data: { detail: 'Incorrect email or password' } } }
    expect(getApiError(err, 'fallback')).toBe('Incorrect email or password')
  })

  it('returns a usable string detail unchanged', () => {
    expect(getApiError({ response: { data: { detail: '  spaced  ' } } }, 'fallback')).toBe('  spaced  ')
  })

  it.each([
    ['', 'fallback'],
    ['   ', 'fallback'],
    [null, 'fallback'],
    [undefined, 'fallback'],
    [42, 'fallback'],
  ])('falls back for non-usable detail %j', (detail, expected) => {
    expect(getApiError({ response: { data: { detail } } }, expected)).toBe(expected)
  })

  it('formats an array of validation errors with field names', () => {
    const err = {
      response: {
        data: {
          detail: [
            { loc: ['body', 'email'], msg: 'value is not a valid email address', type: 'value_error' },
            { loc: ['body', 'password'], msg: 'String should have at least 8 characters', type: 'string_too_short' },
          ],
        },
      },
    }
    expect(getApiError(err, 'fallback')).toBe(
      'email: value is not a valid email address. password: String should have at least 8 characters',
    )
  })

  it('handles array items that are plain strings or missing msg', () => {
    expect(getApiError({ response: { data: { detail: ['first', 'second'] } } }, 'fb')).toBe('first. second')
    expect(
      getApiError(
        { response: { data: { detail: [{ msg: 'No location here' }, { type: 'nothing' }, null] } } },
        'fb',
      ),
    ).toBe('No location here')
  })

  it('falls back when the detail array has no usable messages', () => {
    expect(getApiError({ response: { data: { detail: [] } } }, 'fb')).toBe('fb')
    expect(getApiError({ response: { data: { detail: [{ type: 'missing msg' }] } } }, 'fb')).toBe('fb')
  })

  it('formats object detail with msg', () => {
    expect(getApiError({ response: { data: { detail: { msg: 'Object message' } } } }, 'fb')).toBe(
      'Object message',
    )
    expect(getApiError({ response: { data: { detail: { code: 1 } } } }, 'fb')).toBe('fb')
  })

  it('falls back for arbitrary errors and non-error inputs', () => {
    expect(getApiError(new Error('boom'), 'Something went wrong')).toBe('Something went wrong')
    expect(getApiError(null, 'fallback')).toBe('fallback')
    expect(getApiError(undefined, 'fallback')).toBe('fallback')
    expect(getApiError('string error', 'fallback')).toBe('fallback')
    expect(getApiError({ response: {} }, 'fallback')).toBe('fallback')
  })
})

describe('date formatting', () => {
  const EMPTY = '\u2014'

  it('returns the placeholder for empty or invalid values', () => {
    expect(formatDate(null)).toBe(EMPTY)
    expect(formatDate(undefined)).toBe(EMPTY)
    expect(formatDate('')).toBe(EMPTY)
    expect(formatDate('not-a-date')).toBe(EMPTY)
    expect(formatDateTime(null)).toBe(EMPTY)
    expect(formatDateTime(undefined)).toBe(EMPTY)
    expect(formatDateTime('')).toBe(EMPTY)
    expect(formatDateTime('not-a-date')).toBe(EMPTY)
  })

  it('formats valid ISO dates with short month, day and year', () => {
    const iso = '2026-12-27T12:30:00Z'
    const expected = new Date(iso).toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    })
    expect(formatDate(iso)).toBe(expected)
    expect(formatDate(iso)).toContain('2026')
    expect(formatDate(iso)).toMatch(/Dec/)
  })

  it('formats date-times with short month, day, hour and minute', () => {
    const iso = '2026-12-27T12:30:00Z'
    const expected = new Date(iso).toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
    expect(formatDateTime(iso)).toBe(expected)
    expect(formatDateTime(iso)).toMatch(/Dec/)
  })
})

describe('initials', () => {
  it('takes the first letter of the first two words in uppercase', () => {
    expect(initials('John Doe')).toBe('JD')
    expect(initials('jane van doe')).toBe('JV')
    expect(initials('  ada   lovelace  ')).toBe('AL')
  })

  it('handles single names', () => {
    expect(initials('prince')).toBe('P')
  })

  it('returns the fallback for missing or blank names', () => {
    expect(initials(null)).toBe('U')
    expect(initials(undefined)).toBe('U')
    expect(initials('')).toBe('U')
    expect(initials('   ')).toBe('U')
    expect(initials('', 'X')).toBe('X')
    expect(initials('   ', 'AB')).toBe('AB')
  })
})

describe('cn', () => {
  it('joins class names and resolves tailwind conflicts', () => {
    expect(cn('px-2 py-1', 'px-4')).toBe('py-1 px-4')
    expect(cn('btn', false && 'hidden', undefined, null, 'active')).toBe('btn active')
    expect(cn(['a', 'b'], { c: true, d: false })).toBe('a b c')
  })
})

describe('ticket taxonomy metadata', () => {
  it('defines metadata for every status, priority and type used by the API', () => {
    expect(Object.keys(STATUS_META)).toEqual([
      'TODO',
      'IN_PROGRESS',
      'IN_REVIEW',
      'TESTING',
      'DONE',
      'BLOCKED',
      'CANCELLED',
    ])
    expect(Object.keys(PRIORITY_META)).toEqual(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL', 'BLOCKER'])
    expect(Object.keys(TYPE_META)).toEqual(['IT', 'DEV', 'BUG'])
  })

  it('exposes human labels for each status', () => {
    expect(STATUS_OPTIONS).toEqual([
      { value: 'TODO', label: 'To Do' },
      { value: 'IN_PROGRESS', label: 'In Progress' },
      { value: 'IN_REVIEW', label: 'In Review' },
      { value: 'TESTING', label: 'Testing' },
      { value: 'DONE', label: 'Done' },
      { value: 'BLOCKED', label: 'Blocked' },
      { value: 'CANCELLED', label: 'Cancelled' },
    ])
    expect(statusMeta('TODO').label).toBe('To Do')
    expect(statusMeta('IN_PROGRESS').label).toBe('In Progress')
    expect(statusMeta('IN_REVIEW').label).toBe('In Review')
    expect(statusMeta('TESTING').label).toBe('Testing')
    expect(statusMeta('DONE').label).toBe('Done')
    expect(statusMeta('BLOCKED').label).toBe('Blocked')
    expect(statusMeta('CANCELLED').label).toBe('Cancelled')
  })

  it.each(Object.entries(PRIORITY_META))('priorityMeta(%s) returns its label', (key, meta) => {
    expect(priorityMeta(key)).toBe(meta)
    expect(priorityMeta(key).label).toBeTruthy()
    expect(priorityMeta(key).badge).toContain('ring-')
    expect(priorityMeta(key).dot).toContain('bg-')
  })

  it('falls back for unknown status values by echoing the raw value', () => {
    expect(statusMeta('ARCHIVED').label).toBe('ARCHIVED')
    expect(statusMeta('ARCHIVED').badge).toContain('bg-slate-500/10')
    expect(statusMeta().label).toBe('Unknown')
    expect(statusMeta('').label).toBe('Unknown')
    expect(statusMeta(undefined).dot).toBe('bg-slate-400')
  })

  it('falls back for unknown priorities', () => {
    expect(priorityMeta('URGENT').label).toBe('URGENT')
    expect(priorityMeta().label).toBe('None')
    expect(priorityMeta(undefined).label).toBe('None')
    expect(priorityMeta('URGENT').dot).toBe('bg-slate-400')
  })

  it('falls back for unknown or missing ticket types', () => {
    expect(typeMeta('DEV')).toEqual({ label: 'DEV', badge: TYPE_META.DEV.badge })
    expect(typeMeta('TASK').label).toBe('TASK')
    expect(typeMeta().label).toBe('\u2014')
    expect(typeMeta(undefined).label).toBe('\u2014')
    expect(typeMeta('TASK').badge).toContain('bg-slate-500/10')
  })
})
