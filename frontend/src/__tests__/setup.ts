import { vi } from 'vitest'
import { configure } from '@testing-library/react'
import '@testing-library/jest-dom'

// Docker Desktop on Windows can starve jsdom while images build or other
// containers run. Keep the default 1 s findBy/waitFor timeout from turning
// ordinary async rendering into flaky failures inside the test container.
configure({ asyncUtilTimeout: 5000 })

Object.defineProperty(window, 'matchMedia', {
  writable: true,
  configurable: true,
  value: vi.fn().mockImplementation((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
})

// jsdom marks Location.href as non-configurable in some versions. Mock it when
// possible so logout redirects do not trigger a jsdom "navigation" error.
try {
  Object.defineProperty(window.location, 'href', {
    writable: true,
    configurable: true,
    value: '/login',
  })
} catch {
  // Navigation attempts are already non-fatal in jsdom; nothing else is needed.
}
