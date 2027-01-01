import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  // The Vite dev server inside Docker Desktop can take 10-15 s for a cold
  // navigation; full browser journeys need more than the default 60 s.
  timeout: 240_000,
  expect: { timeout: 30_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: process.env.E2E_BASE_URL || 'http://frontend:5173',
    browserName: 'chromium',
    headless: true,
    // Tracing is disabled by default: on a low-memory Docker Desktop host the
    // retain-on-failure recorder itself can exhaust the container and mask the
    // real assertion. Screenshots are still captured for any failure.
    trace: 'off',
    screenshot: 'only-on-failure',
  },
})
