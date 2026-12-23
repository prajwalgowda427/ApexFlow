import { vi } from 'vitest'
import '@testing-library/jest-dom'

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
