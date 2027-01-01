import { expect, test } from '@playwright/test'

test.describe('Public pages, titles and auth entry points', () => {
  test('homepage renders marketing content with the Homepage title', async ({ page }) => {
    await page.goto('/')
    await expect(page).toHaveTitle('ApexFlow | Homepage')
    await expect(
      page.getByRole('heading', { level: 1, name: /Plan, track, and ship/i }),
    ).toBeVisible()
    await expect(page.getByRole('link', { name: 'Get started' }).first()).toHaveAttribute(
      'href',
      '/register',
    )
    await expect(page.getByRole('link', { name: 'Log in' }).first()).toHaveAttribute(
      'href',
      '/login',
    )
  })

  test('features and pricing render under the public layout with their own titles', async ({
    page,
  }) => {
    await page.goto('/features')
    await expect(page).toHaveTitle('ApexFlow | Features')
    await expect(page.locator('main')).toBeVisible()

    await page.goto('/pricing')
    await expect(page).toHaveTitle('ApexFlow | Pricing')
    await expect(page.locator('main')).toBeVisible()
  })

  test('login and register pages expose OAuth providers and distinct titles', async ({ page }) => {
    await page.goto('/login')
    await expect(page).toHaveTitle('ApexFlow | Login')
    await expect(page.getByRole('heading', { level: 1, name: 'Welcome back' })).toBeVisible()
    await expect(page.getByLabel('Email')).toBeVisible()
    await expect(page.getByLabel('Password', { exact: true })).toBeVisible()
    await expect(page.getByRole('link', { name: 'Forgot password?' })).toHaveAttribute(
      'href',
      '/forgot-password',
    )
    for (const provider of ['Google', 'GitHub', 'Microsoft']) {
      await expect(page.getByRole('button', { name: `Continue with ${provider}` })).toBeVisible()
    }

    await page.goto('/register')
    await expect(page).toHaveTitle('ApexFlow | Create Account')
    await expect(page.getByRole('heading', { level: 1, name: 'Create account' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Create account' })).toBeVisible()
    for (const provider of ['Google', 'GitHub', 'Microsoft']) {
      await expect(page.getByRole('button', { name: `Continue with ${provider}` })).toBeVisible()
    }
  })

  test('starting an unconfigured OAuth provider shows a clear error on the login page', async ({
    page,
  }) => {
    await page.goto('/login')
    await page.getByRole('button', { name: 'Continue with Google' }).click()
    await expect(page.getByRole('alert')).toHaveText(
      "OAuth provider 'google' is not configured",
    )
    await expect(page).toHaveURL(/\/login$/)
    await expect(page.getByRole('button', { name: 'Continue with Google' })).toBeEnabled()
  })

  test('password, reset, OAuth callback and 404 pages have distinct titles', async ({ page }) => {
    await page.goto('/forgot-password')
    await expect(page).toHaveTitle('ApexFlow | Forgot Password')
    await expect(page.getByRole('heading', { level: 1, name: 'Forgot password?' })).toBeVisible()

    await page.goto('/reset-password')
    await expect(page).toHaveTitle('ApexFlow | Reset Password')
    await expect(page.getByRole('heading', { level: 1, name: 'Reset password' })).toBeVisible()
    await expect(page.getByRole('alert')).toContainText('This reset link is missing a token.')

    await page.goto('/oauth/callback?error=access_denied')
    await expect(page).toHaveTitle('ApexFlow | Signing In')
    await expect(page.getByRole('heading', { level: 1, name: 'Completing sign-in' })).toBeVisible()
    await expect(page.getByRole('alert')).toContainText(
      'Sign-in was cancelled or denied by the provider (access_denied).',
    )

    await page.goto('/this-route-does-not-exist')
    await expect(page).toHaveTitle('ApexFlow | Page Not Found')
    await expect(page.getByText('404', { exact: true })).toBeVisible()
    await expect(
      page.getByRole('heading', { name: 'This page took a different flow' }),
    ).toBeVisible()
  })

  test('anonymous visitors to protected routes are redirected to login', async ({ page }) => {
    await page.goto('/dashboard')
    await expect(page).toHaveURL(/\/login$/)
    await expect(page).toHaveTitle('ApexFlow | Login')
    await expect(page.getByRole('heading', { level: 1, name: 'Welcome back' })).toBeVisible()
  })
})
