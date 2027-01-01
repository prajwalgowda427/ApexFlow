import { expect, test } from '@playwright/test'
import {
  authHeaders,
  createNotification,
  createProject,
  createTicket,
  newApi,
  signupUser,
  uniqueSuffix,
} from './helpers'

test.describe('API integration through the gateway', () => {
  test('gateway and every upstream service health endpoint respond', async () => {
    const api = await newApi()
    try {
      const gateway = await api.get('/health')
      expect(gateway.status()).toBe(200)
      expect(await gateway.json()).toMatchObject({ status: 'ok', service: 'gateway' })

      for (const path of [
        '/auth/health',
        '/tickets/health',
        '/projects/health',
        '/notifications/health',
      ]) {
        const res = await api.get(path)
        expect(res.status(), `${path}: ${await res.text()}`).toBe(200)
        expect(await res.json()).toMatchObject({ status: 'ok' })
      }
    } finally {
      await api.dispose()
    }
  })

  test('refresh tokens rotate, reuse revokes the session family, and logout revokes the token', async () => {
    const api = await newApi()
    try {
      const user = await signupUser(api)
      expect(user.refreshToken).toBeTruthy()

      const refreshed = await api.post('/auth/refresh', {
        data: { refresh_token: user.refreshToken },
      })
      expect(refreshed.status(), await refreshed.text()).toBe(200)
      const pair = (await refreshed.json()) as {
        access_token: string
        refresh_token: string
        expires_in: number
      }
      expect(pair.access_token).toBeTruthy()
      expect(pair.refresh_token).toBeTruthy()
      expect(pair.refresh_token).not.toBe(user.refreshToken)
      expect(pair.expires_in).toBeGreaterThan(0)

      const me = await api.get('/auth/me', { headers: authHeaders(pair.access_token) })
      expect(me.status()).toBe(200)
      expect((await me.json()).email).toBe(user.email)

      // Reusing the rotated token is detected and revokes the whole family.
      const reuse = await api.post('/auth/refresh', {
        data: { refresh_token: user.refreshToken },
      })
      expect(reuse.status()).toBe(401)
      expect((await reuse.json()).detail).toBe('Refresh token reuse detected')

      const revokedNew = await api.post('/auth/refresh', {
        data: { refresh_token: pair.refresh_token },
      })
      expect(revokedNew.status()).toBe(401)

      // A fresh login works, and logout revokes that refresh token.
      const login = await api.post('/auth/login', {
        form: { username: user.email, password: user.password },
      })
      expect(login.status()).toBe(200)
      const secondPair = (await login.json()) as { refresh_token: string; access_token: string }

      const logout = await api.post('/auth/logout', {
        data: { refresh_token: secondPair.refresh_token },
      })
      expect(logout.status()).toBe(200)
      expect((await logout.json()).message).toBe('Logged out')

      const afterLogout = await api.post('/auth/refresh', {
        data: { refresh_token: secondPair.refresh_token },
      })
      expect(afterLogout.status()).toBe(401)
    } finally {
      await api.dispose()
    }
  })

  test('OAuth endpoints reject unsupported and unconfigured providers without leaking codes', async () => {
    const api = await newApi()
    try {
      const authorize = await api.get('/auth/oauth/google/authorize', {
        params: { redirect_uri: 'http://frontend:5173/oauth/callback' },
      })
      expect(authorize.status()).toBe(503)
      expect((await authorize.json()).detail).toBe("OAuth provider 'google' is not configured")

      const unsupported = await api.get('/auth/oauth/twitter/authorize')
      expect(unsupported.status()).toBe(400)
      expect((await unsupported.json()).detail).toBe('Unsupported provider')

      const exchange = await api.post('/auth/oauth/login', {
        data: {
          provider: 'github',
          code: 'fake-code',
          redirect_uri: 'http://frontend:5173/oauth/callback',
        },
      })
      expect(exchange.status()).toBe(503)
      expect((await exchange.json()).detail).toBe("OAuth provider 'github' is not configured")

      const unsupportedExchange = await api.post('/auth/oauth/login', {
        data: {
          provider: 'twitter',
          code: 'fake-code',
          redirect_uri: 'http://frontend:5173/oauth/callback',
        },
      })
      expect(unsupportedExchange.status()).toBe(400)
      expect((await unsupportedExchange.json()).detail).toBe('Unsupported provider')
    } finally {
      await api.dispose()
    }
  })

  test('password reset request is generic and confirm rejects invalid tokens', async () => {
    const api = await newApi()
    try {
      const user = await signupUser(api)

      const known = await api.post('/auth/password-reset/request', {
        data: { email: user.email },
      })
      expect(known.status()).toBe(200)
      const knownBody = (await known.json()) as Record<string, unknown>
      expect(knownBody.message).toBe('If the email is registered, a reset link has been sent.')
      // The reset token must never be exposed in the HTTP response.
      expect(JSON.stringify(knownBody)).not.toContain('reset_token')
      expect(knownBody).not.toHaveProperty('token')

      const unknown = await api.post('/auth/password-reset/request', {
        data: { email: `missing-${uniqueSuffix()}@example.com` },
      })
      expect(unknown.status()).toBe(200)
      expect(unknownBodyMessage(await unknown.json())).toBe(
        'If the email is registered, a reset link has been sent.',
      )

      const confirm = await api.post('/auth/password-reset/confirm', {
        data: { token: 'not-a-real-token', new_password: 'NewPassword123!' },
      })
      expect(confirm.status()).toBe(400)
      expect((await confirm.json()).detail).toBe('Invalid or expired token')

      // The original password still works because no reset happened.
      const login = await api.post('/auth/login', {
        form: { username: user.email, password: user.password },
      })
      expect(login.status()).toBe(200)
    } finally {
      await api.dispose()
    }
  })

  test('notifications and preferences are scoped to the authenticated user', async () => {
    const apiA = await newApi()
    const apiB = await newApi()
    try {
      const alice = await signupUser(apiA, { name: 'Alice' })
      const bob = await signupUser(apiB, { name: 'Bob' })
      const aliceHeaders = authHeaders(alice.token)
      const bobHeaders = authHeaders(bob.token)

      // Users cannot create notifications for other users.
      const crossCreate = await apiB.post('/notifications/', {
        headers: bobHeaders,
        data: { user_id: alice.id, title: 'Spoofed', message: 'Should fail' },
      })
      expect(crossCreate.status()).toBe(403)
      expect((await crossCreate.json()).detail).toBe(
        'Cannot create notifications for another user',
      )

      const created = await createNotification(apiA, alice.token, alice.id, 'Alice unread')
      expect(created.id).toBeGreaterThan(0)

      // Listing or counting another user's notifications is forbidden.
      const crossList = await apiB.get('/notifications/', {
        headers: bobHeaders,
        params: { user_id: alice.id },
      })
      expect(crossList.status()).toBe(403)
      expect((await crossList.json()).detail).toBe("Cannot read another user's notifications")

      const crossCount = await apiB.get(`/notifications/${alice.id}/unread-count`, {
        headers: bobHeaders,
      })
      expect(crossCount.status()).toBe(403)

      const bobList = await apiB.get('/notifications/', {
        headers: bobHeaders,
        params: { user_id: bob.id },
      })
      expect(bobList.status()).toBe(200)
      expect(await bobList.json()).toEqual([])

      // Bob cannot mark Alice's notification read (404 hides its existence).
      const crossRead = await apiB.put(`/notifications/${created.id}/read`, {
        headers: bobHeaders,
      })
      expect(crossRead.status()).toBe(404)

      const aliceList = await apiA.get('/notifications/', {
        headers: aliceHeaders,
        params: { user_id: alice.id },
      })
      const aliceNotifications = (await aliceList.json()) as Array<{
        id: number
        is_read: boolean
      }>
      expect(aliceNotifications).toHaveLength(1)
      expect(aliceNotifications[0].is_read).toBe(false)

      const aliceCountBefore = await apiA.get(`/notifications/${alice.id}/unread-count`, {
        headers: aliceHeaders,
      })
      expect((await aliceCountBefore.json()).unread_count).toBe(1)

      const read = await apiA.put(`/notifications/${created.id}/read`, {
        headers: aliceHeaders,
      })
      expect(read.status()).toBe(200)
      expect((await read.json()).is_read).toBe(true)

      const aliceCountAfter = await apiA.get(`/notifications/${alice.id}/unread-count`, {
        headers: aliceHeaders,
      })
      expect((await aliceCountAfter.json()).unread_count).toBe(0)

      // Notification preferences default per user and update independently.
      const defaultA = await apiA.get('/notifications/preferences', { headers: aliceHeaders })
      expect(defaultA.status()).toBe(200)
      expect(await defaultA.json()).toEqual({
        assigned: true,
        comments: true,
        status: false,
        digest: true,
      })

      const updated = await apiA.put('/notifications/preferences', {
        headers: aliceHeaders,
        data: { digest: false, status: true },
      })
      expect(updated.status()).toBe(200)
      expect(await updated.json()).toEqual({
        assigned: true,
        comments: true,
        status: true,
        digest: false,
      })

      const defaultB = await apiB.get('/notifications/preferences', { headers: bobHeaders })
      expect(await defaultB.json()).toEqual({
        assigned: true,
        comments: true,
        status: false,
        digest: true,
      })
    } finally {
      await apiA.dispose()
      await apiB.dispose()
    }
  })

  test('ticket access follows project membership and binary attachments round-trip', async () => {
    const apiA = await newApi()
    const apiB = await newApi()
    try {
      const alice = await signupUser(apiA, { name: 'Alice Owner' })
      const bob = await signupUser(apiB, { name: 'Bob Outsider' })
      const aliceHeaders = authHeaders(alice.token)
      const bobHeaders = authHeaders(bob.token)

      const project = await createProject(apiA, alice.token, 'Membership Project')

      // Non-members cannot create tickets in the project.
      const deniedCreate = await apiB.post('/tickets/', {
        headers: bobHeaders,
        data: {
          project_id: project.id,
          title: 'Uninvited ticket',
          description: 'Should be blocked',
          ticket_type: 'DEV',
          status: 'TODO',
          priority: 'MEDIUM',
        },
      })
      expect(deniedCreate.status()).toBe(403)
      expect((await deniedCreate.json()).detail).toBe('Not a member of this project')

      const ticket = await createTicket(apiA, alice.token, project.id, {
        title: `Membership guarded ${uniqueSuffix()}`,
      })

      // Bob cannot see or open Alice's ticket.
      const bobTickets = await apiB.get('/tickets/', { headers: bobHeaders })
      expect(bobTickets.status()).toBe(200)
      expect(await bobTickets.json()).toEqual([])

      const bobTicket = await apiB.get(`/tickets/${ticket.id}`, { headers: bobHeaders })
      expect(bobTicket.status()).toBe(403)

      // Alice uploads a binary attachment.
      const content = 'gateway upload works'
      const upload = await apiA.post(`/tickets/${ticket.id}/attachments/upload`, {
        headers: aliceHeaders,
        multipart: {
          file: {
            name: 'evidence.txt',
            mimeType: 'text/plain',
            buffer: Buffer.from(content),
          },
        },
      })
      expect(upload.status(), await upload.text()).toBe(200)
      const attachment = (await upload.json()) as {
        id: number
        ticket_id: number
        file_name: string
        file_url: string
        file_size: number
      }
      expect(attachment).toMatchObject({
        ticket_id: ticket.id,
        file_name: 'evidence.txt',
        file_size: content.length,
        file_url: `/tickets/attachments/${attachment.id}/download`,
      })

      // Ticket detail embeds attachments in a single request.
      const detail = await apiA.get(`/tickets/${ticket.id}`, { headers: aliceHeaders })
      expect(detail.status()).toBe(200)
      const detailJson = (await detail.json()) as {
        attachments: Array<{ id: number; file_name: string }>
      }
      expect(detailJson.attachments).toHaveLength(1)
      expect(detailJson.attachments[0]).toMatchObject({ id: attachment.id, file_name: 'evidence.txt' })

      // Alice downloads the exact bytes; Bob is denied.
      const download = await apiA.get(`/tickets/attachments/${attachment.id}/download`, {
        headers: aliceHeaders,
      })
      expect(download.status()).toBe(200)
      expect(download.headers()['content-disposition']).toContain('evidence.txt')
      expect((await download.body()).toString()).toBe(content)

      const deniedDownload = await apiB.get(`/tickets/attachments/${attachment.id}/download`, {
        headers: bobHeaders,
      })
      expect(deniedDownload.status()).toBe(403)

      // Adding Bob as a project member grants ticket and attachment access.
      const addMember = await apiA.post(`/projects/${project.id}/members`, {
        headers: aliceHeaders,
        data: { user_id: bob.id, role: 'MEMBER' },
      })
      expect(addMember.status()).toBe(200)

      const bobTicketsAfter = await apiB.get('/tickets/', { headers: bobHeaders })
      const bobList = (await bobTicketsAfter.json()) as Array<{ id: number; attachments: unknown[] }>
      expect(bobList.map((t) => t.id)).toContain(ticket.id)
      expect(bobList[0].attachments).toHaveLength(1)

      const allowedDownload = await apiB.get(
        `/tickets/attachments/${attachment.id}/download`,
        { headers: bobHeaders },
      )
      expect(allowedDownload.status()).toBe(200)

      // Deleting the attachment removes the row and the stored file.
      const deleted = await apiA.delete(`/tickets/attachments/${attachment.id}`, {
        headers: aliceHeaders,
      })
      expect(deleted.status()).toBe(204)

      const detailAfter = await apiA.get(`/tickets/${ticket.id}`, { headers: aliceHeaders })
      expect(((await detailAfter.json()) as { attachments: unknown[] }).attachments).toEqual([])

      const goneDownload = await apiA.get(`/tickets/attachments/${attachment.id}/download`, {
        headers: aliceHeaders,
      })
      expect(goneDownload.status()).toBe(404)
    } finally {
      await apiA.dispose()
      await apiB.dispose()
    }
  })
})

function unknownBodyMessage(body: unknown): string | undefined {
  if (body && typeof body === 'object' && 'message' in body) {
    const message = (body as { message?: unknown }).message
    return typeof message === 'string' ? message : undefined
  }
  return undefined
}
