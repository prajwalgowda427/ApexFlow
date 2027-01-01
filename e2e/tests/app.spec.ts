import { expect, test, type Page } from '@playwright/test'
import {
  authHeaders,
  browserToken,
  createNotification,
  createProject,
  createTicket,
  loginViaUi,
  newApi,
  signupUser,
  uniqueSuffix,
} from './helpers'

async function expectTitle(page: Page, path: string, title: string): Promise<void> {
  await page.goto(path)
  await expect(page).toHaveTitle(title)
}

test.describe('ApexFlow workspace in the browser', () => {
  test('dashboard, board, ticket detail, comments, attachments and deletion work end to end', async ({
    page,
  }) => {
    const api = await newApi()
    try {
      const user = await signupUser(api, { name: 'Board Tester' })
      const project = await createProject(api, user.token, 'Board Project')
      const suffix = uniqueSuffix()
      const todoTitle = `Board ticket ${suffix}`
      const blockedTitle = `Blocked ticket ${suffix}`
      const todo = await createTicket(api, user.token, project.id, {
        title: todoTitle,
        status: 'TODO',
      })
      const blocked = await createTicket(api, user.token, project.id, {
        title: blockedTitle,
        status: 'BLOCKED',
      })

      await loginViaUi(page, user.email, user.password)
      await expect(page).toHaveTitle('ApexFlow | Dashboard')
      await expect(
        page.getByRole('main').getByRole('heading', { level: 1, name: 'Dashboard' }),
      ).toBeVisible()
      await expect(page.getByRole('main').getByText('Board Tester')).toBeVisible()
      await expect(page.getByRole('heading', { name: 'Recent Tickets' })).toBeVisible()
      await expect(page.getByText(todoTitle).first()).toBeVisible()
      await expect(page.getByText('Workflow Overview')).toBeVisible()

      // Board shows every workflow column, including the new Blocked/Cancelled ones.
      await page.getByRole('link', { name: 'Kanban Board', exact: true }).click()
      await expect(page).toHaveURL(/\/board$/)
      await expect(page).toHaveTitle('ApexFlow | Kanban Board')
      for (const column of [
        'To Do',
        'In Progress',
        'In Review',
        'Testing',
        'Done',
        'Blocked',
        'Cancelled',
      ]) {
        await expect(
          page.getByRole('heading', { level: 2, name: column, exact: true }),
        ).toBeVisible()
      }
      await expect(page.getByText(todoTitle)).toBeVisible()
      await expect(page.getByText(blockedTitle)).toBeVisible()
      await expect(page.getByLabel(`Move ticket #${todo.id}`)).toHaveValue('TODO')
      await expect(page.getByLabel(`Move ticket #${blocked.id}`)).toHaveValue('BLOCKED')

      // Open the ticket detail page.
      await page.getByText(todoTitle).click()
      await expect(page).toHaveURL(new RegExp(`/tickets/${todo.id}$`))
      await expect(page).toHaveTitle('ApexFlow | Ticket Details')
      await expect(page.getByRole('heading', { level: 1, name: todoTitle })).toBeVisible()

      // Move it through the status menu and confirm it survives a reload.
      const statusSelect = page.locator('#ticket-status-select')
      await expect(statusSelect).toHaveValue('TODO')
      await statusSelect.selectOption('IN_PROGRESS')
      await expect(statusSelect).toBeEnabled()
      await expect(statusSelect).toHaveValue('IN_PROGRESS')
      await page.reload()
      await expect(statusSelect).toHaveValue('IN_PROGRESS')
      await expect(page.getByRole('heading', { level: 1, name: todoTitle })).toBeVisible()

      // Add a comment and verify it is rendered.
      await page.locator('#comment-input').fill('Verified in Playwright')
      await page.getByRole('button', { name: 'Send', exact: true }).click()
      await expect(page.getByText('Verified in Playwright')).toBeVisible()
      await expect(page.getByText('Comments (1)')).toBeVisible()

      // Upload, download and delete a binary attachment.
      await expect(page.getByText('Attachments (0)')).toBeVisible()
      await expect(page.getByText('No attachments yet.')).toBeVisible()
      await page.locator('#attachment-upload').setInputFiles({
        name: 'notes.txt',
        mimeType: 'text/plain',
        buffer: Buffer.from('playwright attachment'),
      })
      await expect(page.getByText('Attachments (1)')).toBeVisible()
      await expect(page.getByText('notes.txt')).toBeVisible()
      await expect(page.getByText('21 B')).toBeVisible()

      const [download] = await Promise.all([
        page.waitForEvent('download'),
        page.getByRole('button', { name: 'Download notes.txt' }).click(),
      ])
      expect(download.suggestedFilename()).toBe('notes.txt')

      await page.getByRole('button', { name: 'Delete notes.txt' }).click()
      await expect(page.getByText('Attachments (0)')).toBeVisible()
      await expect(page.getByText('No attachments yet.')).toBeVisible()

      // Reload to confirm comment and attachment state are persisted server-side.
      await page.reload()
      await expect(page.getByText('Verified in Playwright')).toBeVisible()
      await expect(page.getByText('No attachments yet.')).toBeVisible()

      // Delete the ticket and confirm the board no longer lists it.
      await page.getByRole('button', { name: 'Delete Ticket' }).click()
      await expect(page.getByRole('dialog')).toContainText(`Delete ticket #${todo.id}?`)
      await page.getByRole('button', { name: 'Delete permanently' }).click()
      await expect(page).toHaveURL(/\/board$/)
      await expect(page.getByText(todoTitle)).toHaveCount(0)
      await expect(page.getByText(blockedTitle)).toBeVisible()
    } finally {
      await api.dispose()
    }
  })

  test('creates a ticket through the New Ticket form and shows it on the board', async ({
    page,
  }) => {
    const api = await newApi()
    try {
      const user = await signupUser(api)
      await createProject(api, user.token, 'UI Ticket Project')
      await loginViaUi(page, user.email, user.password)

      await page.getByRole('link', { name: 'New Ticket' }).first().click()
      await expect(page).toHaveURL(/\/tickets\/new$/)
      await expect(page).toHaveTitle('ApexFlow | New Ticket')

      const title = `UI created ticket ${uniqueSuffix()}`
      await page.locator('#ticket-title').fill(title)
      await page.locator('#ticket-description').fill('Created through the browser form.')
      await page.getByRole('button', { name: /Create Ticket/ }).click()

      await expect(page).toHaveURL(/\/tickets\/\d+$/)
      await expect(page.getByRole('heading', { level: 1, name: title })).toBeVisible()
      await expect(page.getByText('Created through the browser form.')).toBeVisible()

      await expectTitle(page, '/board', 'ApexFlow | Kanban Board')
      await expect(page.getByText(title)).toBeVisible()
    } finally {
      await api.dispose()
    }
  })

  test('creates a project through the Projects page', async ({ page }) => {
    const api = await newApi()
    try {
      const user = await signupUser(api)
      await loginViaUi(page, user.email, user.password)

      await page.getByRole('link', { name: 'Projects', exact: true }).click()
      await expect(page).toHaveURL(/\/projects$/)
      await expect(page).toHaveTitle('ApexFlow | Projects')
      await expect(
        page.getByRole('main').getByRole('heading', { level: 1, name: 'Projects' }),
      ).toBeVisible()

      const name = `UI Project ${uniqueSuffix()}`
      const key = `UI${Math.random().toString(36).slice(2, 6).toUpperCase()}`
      await page.getByRole('button', { name: 'New Project' }).first().click()
      await page.locator('#project-name').fill(name)
      await page.locator('#project-key').fill(key)
      await page.locator('#project-description').fill('Created in Playwright')
      await page.getByRole('button', { name: /Create Project/ }).click()

      await expect(page.getByRole('heading', { name: 'Create a new project' })).toHaveCount(0)
      await expect(page.getByText(name).first()).toBeVisible()
      await expect(page.getByText(key).first()).toBeVisible()
    } finally {
      await api.dispose()
    }
  })

  test('creates, updates and deletes a sprint on the Sprints page', async ({ page }) => {
    const api = await newApi()
    try {
      const user = await signupUser(api)
      await createProject(api, user.token, 'Sprint Project')
      await loginViaUi(page, user.email, user.password)

      await page.getByRole('link', { name: 'Sprints', exact: true }).click()
      await expect(page).toHaveURL(/\/sprints$/)
      await expect(page).toHaveTitle('ApexFlow | Sprints')
      await expect(
        page.getByRole('main').getByRole('heading', { level: 1, name: 'Sprints' }),
      ).toBeVisible()
      await expect(page.getByText('No sprints yet')).toBeVisible()

      // Client-side validation.
      await page.getByRole('button', { name: 'Create sprint' }).click()
      await expect(page.getByRole('alert')).toHaveText('Sprint name is required.')

      const name = `Sprint ${uniqueSuffix().slice(-5)}`
      await page.locator('#sprint-name').fill(name)
      await page.locator('#sprint-goal').fill('Ship the Playwright verified UI')
      await page.locator('#sprint-start').fill('2026-12-20')
      await page.locator('#sprint-end').fill('2026-12-31')
      await page.locator('#sprint-status').selectOption('PLANNING')
      await page.getByRole('button', { name: 'Create sprint' }).click()

      await expect(page.getByRole('status')).toHaveText(`Sprint "${name}" created.`)
      await expect(page.getByRole('heading', { level: 3, name })).toBeVisible()
      await expect(page.getByText('Ship the Playwright verified UI')).toBeVisible()
      await expect(page.getByText('1 sprint', { exact: true })).toBeVisible()
      await expect(page.locator('#sprint-name')).toHaveValue('')

      // Update the status and confirm it persists after reload.
      const statusSelect = page.getByLabel(`Status for ${name}`)
      await expect(statusSelect).toHaveValue('PLANNING')
      await statusSelect.selectOption('ACTIVE')
      await expect(statusSelect).toBeEnabled()
      await page.reload()
      await expect(page.getByRole('heading', { level: 3, name })).toBeVisible()
      await expect(page.getByLabel(`Status for ${name}`)).toHaveValue('ACTIVE')
      await expect(page.getByText('active', { exact: true })).toBeVisible()

      // Delete the sprint.
      await page.getByRole('button', { name: `Delete ${name}` }).click()
      await expect(page.getByRole('status')).toHaveText(`Sprint "${name}" deleted.`)
      await expect(page.getByRole('heading', { level: 3, name })).toHaveCount(0)
      await expect(page.getByText('No sprints yet')).toBeVisible()
    } finally {
      await api.dispose()
    }
  })

  test('notification bell and server-side notification preferences work together', async ({
    page,
  }) => {
    const api = await newApi()
    try {
      const user = await signupUser(api, { name: 'Notify Tester' })
      const suffix = uniqueSuffix()
      await createNotification(api, user.token, user.id, `Unread ${suffix}`, 'First notification')
      await createNotification(api, user.token, user.id, `Read ${suffix}`, 'Second notification')
      // Mark the second notification read through the API so only one is unread.
      const listRes = await api.get('/notifications/', {
        headers: authHeaders(user.token),
        params: { user_id: user.id },
      })
      const notifications = (await listRes.json()) as Array<{ id: number; title: string }>
      const toRead = notifications.find((n) => n.title === `Read ${suffix}`)!
      expect(
        (await api.put(`/notifications/${toRead.id}/read`, { headers: authHeaders(user.token) }))
          .status(),
      ).toBe(200)

      await loginViaUi(page, user.email, user.password)
      const bell = page.getByRole('button', { name: 'Notifications, 1 unread' })
      await expect(bell).toBeVisible()
      await bell.click()

      const panel = page.getByRole('dialog', { name: 'Notifications panel' })
      await expect(panel.getByText(`Unread ${suffix}`, { exact: true })).toBeVisible()
      await expect(panel.getByText(`Read ${suffix}`, { exact: true })).toBeVisible()
      await expect(panel.getByText('First notification', { exact: true })).toBeVisible()

      // Marking the unread notification as read clears the badge.
      await panel.getByRole('button', { name: new RegExp(`Unread ${suffix}`) }).click()
      await expect(page.getByRole('button', { name: 'Notifications', exact: true })).toBeVisible()
      await expect(panel.getByRole('button', { name: 'Mark all as read' })).toBeDisabled()

      // The footer link opens the Settings notifications tab.
      await panel.getByRole('link', { name: 'Notification preferences' }).click()
      await expect(page).toHaveURL(/\/settings\?tab=notifications$/)
      await expect(page.getByRole('heading', { level: 2, name: 'Notifications' })).toBeVisible()
      const digestToggle = page.getByLabel('Daily digest email')
      const statusToggle = page.getByLabel('Status change on watched ticket')
      await expect(page.getByLabel('Ticket assigned to you')).toBeChecked()
      await expect(page.getByLabel('Comment on your ticket')).toBeChecked()
      await expect(statusToggle).not.toBeChecked()
      await expect(digestToggle).toBeChecked()

      await digestToggle.uncheck()
      await expect(page.getByText('Notification preferences saved.')).toBeVisible()
      await expect(digestToggle).not.toBeChecked()

      // Preferences are stored on the server and survive a reload.
      await page.reload()
      await expect(page.getByRole('heading', { level: 2, name: 'Notifications' })).toBeVisible()
      await expect(page.getByLabel('Daily digest email')).not.toBeChecked()
      await expect(page.getByLabel('Ticket assigned to you')).toBeChecked()
      await expect(page.getByLabel('Comment on your ticket')).toBeChecked()
      await expect(page.getByLabel('Status change on watched ticket')).not.toBeChecked()

      const token = await browserToken(page)
      const prefsRes = await api.get('/notifications/preferences', {
        headers: authHeaders(token),
      })
      expect(await prefsRes.json()).toEqual({
        assigned: true,
        comments: true,
        status: false,
        digest: false,
      })
    } finally {
      await api.dispose()
    }
  })

  test('every workspace route updates the browser tab title', async ({ page }) => {
    const api = await newApi()
    try {
      const user = await signupUser(api)
      await loginViaUi(page, user.email, user.password)

      const routes: Array<[string, string]> = [
        ['/dashboard', 'ApexFlow | Dashboard'],
        ['/board', 'ApexFlow | Kanban Board'],
        ['/tickets/new', 'ApexFlow | New Ticket'],
        ['/tickets/424242', 'ApexFlow | Ticket Details'],
        ['/projects', 'ApexFlow | Projects'],
        ['/sprints', 'ApexFlow | Sprints'],
        ['/settings', 'ApexFlow | Settings'],
        ['/not-a-real-page', 'ApexFlow | Page Not Found'],
      ]
      for (const [path, title] of routes) {
        await expectTitle(page, path, title)
      }
      await expect(page.getByText('404', { exact: true })).toBeVisible()
    } finally {
      await api.dispose()
    }
  })
})
