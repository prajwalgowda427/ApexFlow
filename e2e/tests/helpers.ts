import { expect, request, type APIRequestContext, type Page } from '@playwright/test'

export const API_URL = process.env.E2E_API_URL || 'http://gateway:8000'

export type TestUser = {
  id: number
  name: string
  email: string
  password: string
  token: string
  refreshToken: string
}

export function uniqueSuffix(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

export async function newApi(): Promise<APIRequestContext> {
  return request.newContext({ baseURL: API_URL })
}

export function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` }
}

export async function signupUser(
  api: APIRequestContext,
  options: { name?: string; email?: string; password?: string } = {},
): Promise<TestUser> {
  const suffix = uniqueSuffix()
  const name = options.name || 'E2E Tester'
  const email = options.email || `e2e-${suffix}@example.com`
  const password = options.password || 'Password123!'

  const signupRes = await api.post('/auth/signup', {
    data: { name, email, password, role: 'MEMBER' },
  })
  expect(signupRes.status(), await signupRes.text()).toBe(200)
  const profile = await signupRes.json()

  const tokenRes = await api.post('/auth/login', {
    form: { username: email, password },
  })
  expect(tokenRes.status(), await tokenRes.text()).toBe(200)
  const tokens = await tokenRes.json()

  return {
    id: profile.id,
    name,
    email,
    password,
    token: tokens.access_token,
    refreshToken: tokens.refresh_token,
  }
}

export async function createProject(
  api: APIRequestContext,
  token: string,
  name = 'E2E Project',
): Promise<{ id: number; name: string; key: string }> {
  const key = `E2E${Math.random().toString(36).slice(2, 7).toUpperCase()}`
  const res = await api.post('/projects/', {
    headers: authHeaders(token),
    data: { name, key, description: 'Created by Playwright E2E tests' },
  })
  expect([200, 201]).toContain(res.status())
  return res.json()
}

export async function createTicket(
  api: APIRequestContext,
  token: string,
  projectId: number,
  data: { title: string; status?: string; priority?: string; ticket_type?: string },
): Promise<{ id: number; title: string; status: string }> {
  const res = await api.post('/tickets/', {
    headers: authHeaders(token),
    data: {
      project_id: projectId,
      title: data.title,
      description: 'Created by Playwright E2E tests',
      ticket_type: data.ticket_type || 'DEV',
      status: data.status || 'TODO',
      priority: data.priority || 'MEDIUM',
    },
  })
  expect([200, 201]).toContain(res.status())
  return res.json()
}

export async function createNotification(
  api: APIRequestContext,
  token: string,
  userId: number,
  title: string,
  message = 'E2E notification message',
): Promise<{ id: number; title: string }> {
  const res = await api.post('/notifications/', {
    headers: authHeaders(token),
    data: { user_id: userId, title, message },
  })
  expect([200, 201]).toContain(res.status())
  return res.json()
}

export async function loginViaUi(page: Page, email: string, password: string): Promise<void> {
  await page.goto('/login')
  await expect(page).toHaveTitle('ApexFlow | Login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.waitForURL('**/dashboard')
}

export async function browserToken(page: Page): Promise<string> {
  const token = await page.evaluate(() => localStorage.getItem('apexflow_token'))
  if (!token) throw new Error('No access token stored in the browser session')
  return token
}

