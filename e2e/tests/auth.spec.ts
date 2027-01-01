import { expect, test } from '@playwright/test'
import { browserToken, loginViaUi, newApi, signupUser, uniqueSuffix } from './helpers'

test.describe('Browser authentication flows', () => {
  test('registers through the UI, keeps the session on reload, logs out and logs back in', async ({
    page,
  }) => {
    const suffix = uniqueSuffix()
    const email = `ui-${suffix}@example.com`
    const password = 'Password123!'

    await page.goto('/register')
    await expect(page).toHaveTitle('ApexFlow | Create Account')
    await page.getByLabel('Full name').fill('UI Tester')
    await page.getByLabel('Email').fill(email)
    await page.getByLabel('Password', { exact: true }).fill(password)
    await page.getByRole('button', { name: 'Create account' }).click()

    await expect(page).toHaveURL(/\/dashboard$/)
    await expect(page).toHaveTitle('ApexFlow | Dashboard')
    await expect(page.getByRole('main').getByText('Welcome back,')).toBeVisible()
    await expect(page.getByRole('main').getByText('UI Tester')).toBeVisible()
    expect(await browserToken(page)).toBeTruthy()
    expect(
      await page.evaluate(() => localStorage.getItem('apexflow_refresh_token')),
    ).toBeTruthy()

    await page.reload()
    await expect(page).toHaveURL(/\/dashboard$/)
    await expect(page.getByRole('main').getByText('UI Tester')).toBeVisible()

    await page.getByRole('button', { name: 'Sign out' }).click()
    await expect(page).toHaveURL(/\/login$/)
    await expect(page).toHaveTitle('ApexFlow | Login')
    expect(await page.evaluate(() => localStorage.getItem('apexflow_token'))).toBeNull()
    expect(
      await page.evaluate(() => localStorage.getItem('apexflow_refresh_token')),
    ).toBeNull()

    // Wrong password surfaces the API error and keeps the user on the login page.
    await page.getByLabel('Email').fill(email)
    await page.getByLabel('Password', { exact: true }).fill('WrongPassword1!')
    await page.getByRole('button', { name: 'Sign in', exact: true }).click()
    await expect(page.getByRole('alert')).toContainText('Incorrect email or password')
    await expect(page).toHaveURL(/\/login$/)

    // Correct password logs back in.
    await page.getByLabel('Password', { exact: true }).fill(password)
    await page.getByRole('button', { name: 'Sign in', exact: true }).click()
    await expect(page).toHaveURL(/\/dashboard$/)
    await expect(page.getByRole('main').getByText('UI Tester')).toBeVisible()
  })

  test('register validates the password length on the client', async ({ page }) => {
    await page.goto('/register')
    await page.getByLabel('Full name').fill('Short Pass')
    await page.getByLabel('Email').fill(`short-${uniqueSuffix()}@example.com`)
    await page.getByLabel('Password', { exact: true }).fill('short')
    await page.getByRole('button', { name: 'Create account' }).click()

    await expect(page.getByRole('alert')).toHaveText('Password must be at least 8 characters.')
    await expect(page).toHaveURL(/\/register$/)
    expect(await page.evaluate(() => localStorage.getItem('apexflow_token'))).toBeNull()
  })

  test('forgot password always returns a generic confirmation', async ({ page }) => {
    const api = await newApi()
    try {
      const user = await signupUser(api)
      await page.goto('/forgot-password')
      await expect(page).toHaveTitle('ApexFlow | Forgot Password')

      await page.getByLabel('Email').fill(user.email)
      await page.getByRole('button', { name: 'Send reset link' }).click()
      await expect(page.getByRole('status')).toHaveText(
        'If the email is registered, a reset link has been sent.',
      )

      await page.getByLabel('Email').fill(`missing-${uniqueSuffix()}@example.com`)
      await page.getByRole('button', { name: 'Send reset link' }).click()
      await expect(page.getByRole('status')).toHaveText(
        'If the email is registered, a reset link has been sent.',
      )
    } finally {
      await api.dispose()
    }
  })

  test('reset password validates input and rejects an invalid token', async ({ page }) => {
    await page.goto('/reset-password?token=not-a-real-token')
    await expect(page).toHaveTitle('ApexFlow | Reset Password')

    await page.getByLabel('New password', { exact: true }).fill('newpassword')
    await page.getByLabel('Confirm new password', { exact: true }).fill('different-password')
    await page.getByRole('button', { name: 'Reset password' }).click()
    await expect(page.getByRole('alert')).toHaveText('Passwords do not match.')

    await page.getByLabel('New password', { exact: true }).fill('short')
    await page.getByLabel('Confirm new password', { exact: true }).fill('short')
    await page.getByRole('button', { name: 'Reset password' }).click()
    await expect(page.getByRole('alert')).toHaveText('Password must be at least 8 characters.')

    await page.getByLabel('New password', { exact: true }).fill('newpassword')
    await page.getByLabel('Confirm new password', { exact: true }).fill('newpassword')
    await page.getByRole('button', { name: 'Reset password' }).click()
    await expect(page.getByRole('alert')).toContainText('Invalid or expired token')
  })

  test('OAuth callback reports provider errors, missing parameters and unconfigured providers', async ({
    page,
  }) => {
    await page.goto('/oauth/callback?error=access_denied')
    await expect(page.getByRole('alert')).toContainText(
      'Sign-in was cancelled or denied by the provider (access_denied).',
    )
    await expect(page.getByRole('link', { name: /Back to sign in/i })).toHaveAttribute(
      'href',
      '/login',
    )

    await page.goto('/oauth/callback?provider=github')
    await expect(page.getByRole('alert')).toContainText(
      'OAuth sign-in is missing the provider or authorization code.',
    )

    await page.goto('/oauth/callback?provider=google&code=fake-code')
    await expect(page.getByRole('alert')).toContainText("OAuth provider 'google' is not configured")
    expect(await page.evaluate(() => localStorage.getItem('apexflow_token'))).toBeNull()
  })

  test('an expired access token is refreshed transparently on the next API call', async ({
    page,
  }) => {
    const api = await newApi()
    try {
      const user = await signupUser(api)
      await loginViaUi(page, user.email, user.password)
      await expect(page.getByRole('main').getByText(user.name)).toBeVisible()

      await page.evaluate(() => localStorage.setItem('apexflow_token', 'expired.invalid.token'))
      await page.reload()

      await expect(page).toHaveURL(/\/dashboard$/)
      await expect(page.getByRole('main').getByText(user.name)).toBeVisible()
      await expect
        .poll(() => page.evaluate(() => localStorage.getItem('apexflow_token')))
        .not.toBe('expired.invalid.token')
      await expect
        .poll(() => page.evaluate(() => localStorage.getItem('apexflow_refresh_token')))
        .not.toBe(user.refreshToken)
      expect(
        await page.evaluate(() => localStorage.getItem('apexflow_refresh_token')),
      ).toBeTruthy()
    } finally {
      await api.dispose()
    }
  })

  test('a rejected refresh token clears the session and returns to login', async ({ page }) => {
    const api = await newApi()
    try {
      const user = await signupUser(api)
      await loginViaUi(page, user.email, user.password)
      await page.evaluate(() => {
        localStorage.setItem('apexflow_token', 'expired.invalid.token')
        localStorage.setItem('apexflow_refresh_token', 'invalid-refresh-token')
      })
      await page.reload()

      await expect(page).toHaveURL(/\/login$/)
      await expect(page.getByRole('heading', { level: 1, name: 'Welcome back' })).toBeVisible()
      expect(await page.evaluate(() => localStorage.getItem('apexflow_token'))).toBeNull()
      expect(
        await page.evaluate(() => localStorage.getItem('apexflow_refresh_token')),
      ).toBeNull()
      expect(await page.evaluate(() => localStorage.getItem('apexflow_user'))).toBeNull()
    } finally {
      await api.dispose()
    }
  })
})
