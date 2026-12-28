import React from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { ThemeProvider, useTheme } from '@/context/ThemeContext'
import { ThemeToggle } from '@/components/ThemeToggle'

const originalMatchMedia = window.matchMedia

type MediaListener = (event: MediaQueryListEvent) => void

function mockMatchMedia(matches: boolean) {
  const listeners: MediaListener[] = []
  const addEventListener = vi.fn((_type: string, listener: MediaListener) => {
    listeners.push(listener)
  })
  const removeEventListener = vi.fn((_type: string, listener: MediaListener) => {
    const idx = listeners.indexOf(listener)
    if (idx >= 0) listeners.splice(idx, 1)
  })
  const matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener,
    removeEventListener,
    dispatchEvent: vi.fn(),
  }))
  window.matchMedia = matchMedia as unknown as typeof window.matchMedia
  return {
    matchMedia,
    addEventListener,
    removeEventListener,
    emit(next: boolean) {
      act(() => {
        for (const listener of [...listeners]) {
          listener({ matches: next } as MediaQueryListEvent)
        }
      })
    },
    listenerCount: () => listeners.length,
  }
}

function Probe() {
  const { theme, resolvedTheme, setTheme, toggleTheme } = useTheme()
  return (
    <div>
      <span data-testid="theme">{theme}</span>
      <span data-testid="resolved">{resolvedTheme}</span>
      <button onClick={() => setTheme('light')}>set-light</button>
      <button onClick={() => setTheme('dark')}>set-dark</button>
      <button onClick={() => setTheme('system')}>set-system</button>
      <button onClick={toggleTheme}>toggle</button>
    </div>
  )
}

function resetDocument() {
  document.documentElement.classList.remove('dark')
  delete document.documentElement.dataset.theme
  document.documentElement.style.colorScheme = ''
}

beforeEach(() => {
  localStorage.clear()
  resetDocument()
  window.matchMedia = originalMatchMedia
})

afterEach(() => {
  localStorage.clear()
  resetDocument()
  window.matchMedia = originalMatchMedia
  vi.restoreAllMocks()
})

describe('ThemeProvider', () => {
  it('defaults to system preference and applies light when the OS is light', () => {
    mockMatchMedia(false)
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    expect(screen.getByTestId('theme')).toHaveTextContent('system')
    expect(screen.getByTestId('resolved')).toHaveTextContent('light')
    expect(document.documentElement.classList.contains('dark')).toBe(false)
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(document.documentElement.style.colorScheme).toBe('light')
    expect(localStorage.getItem('apexflow_theme')).toBeNull()
  })

  it('resolves system to dark when the OS prefers dark', () => {
    mockMatchMedia(true)
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    expect(screen.getByTestId('resolved')).toHaveTextContent('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(document.documentElement.style.colorScheme).toBe('dark')
  })

  it.each(['light', 'dark'] as const)('honours a stored %s preference over the OS setting', (stored) => {
    localStorage.setItem('apexflow_theme', stored)
    mockMatchMedia(stored === 'light')
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    expect(screen.getByTestId('theme')).toHaveTextContent(stored)
    expect(screen.getByTestId('resolved')).toHaveTextContent(stored)
    expect(document.documentElement.classList.contains('dark')).toBe(stored === 'dark')
  })

  it('ignores an invalid stored preference and falls back to system', () => {
    localStorage.setItem('apexflow_theme', 'neon')
    mockMatchMedia(false)
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    expect(screen.getByTestId('theme')).toHaveTextContent('system')
    expect(screen.getByTestId('resolved')).toHaveTextContent('light')
  })

  it('setTheme updates state, persists the choice and applies document attributes', () => {
    mockMatchMedia(false)
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    fireEvent.click(screen.getByText('set-dark'))
    expect(screen.getByTestId('theme')).toHaveTextContent('dark')
    expect(screen.getByTestId('resolved')).toHaveTextContent('dark')
    expect(localStorage.getItem('apexflow_theme')).toBe('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(document.documentElement.style.colorScheme).toBe('dark')

    fireEvent.click(screen.getByText('set-light'))
    expect(localStorage.getItem('apexflow_theme')).toBe('light')
    expect(document.documentElement.classList.contains('dark')).toBe(false)
    expect(document.documentElement.dataset.theme).toBe('light')
  })

  it('toggleTheme flips the resolved theme', () => {
    mockMatchMedia(false)
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    fireEvent.click(screen.getByText('toggle'))
    expect(screen.getByTestId('theme')).toHaveTextContent('dark')
    expect(localStorage.getItem('apexflow_theme')).toBe('dark')

    fireEvent.click(screen.getByText('toggle'))
    expect(screen.getByTestId('theme')).toHaveTextContent('light')
    expect(localStorage.getItem('apexflow_theme')).toBe('light')
  })

  it('follows OS theme changes while the preference is system', () => {
    const media = mockMatchMedia(false)
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    expect(media.listenerCount()).toBe(1)
    media.emit(true)
    expect(screen.getByTestId('resolved')).toHaveTextContent('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)
    media.emit(false)
    expect(screen.getByTestId('resolved')).toHaveTextContent('light')
  })

  it('stops following OS changes after an explicit theme is chosen', () => {
    const media = mockMatchMedia(false)
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    fireEvent.click(screen.getByText('set-light'))
    expect(media.listenerCount()).toBe(0)
    media.emit(true)
    expect(screen.getByTestId('resolved')).toHaveTextContent('light')
    expect(document.documentElement.classList.contains('dark')).toBe(false)
  })

  it('removes the OS listener on unmount', () => {
    const media = mockMatchMedia(false)
    const { unmount } = render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    expect(media.listenerCount()).toBe(1)
    unmount()
    expect(media.listenerCount()).toBe(0)
    expect(media.removeEventListener).toHaveBeenCalled()
  })

  it('falls back to the legacy addListener API when addEventListener is missing', () => {
    const addListener = vi.fn()
    const removeListener = vi.fn()
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener,
      removeListener,
    })) as unknown as typeof window.matchMedia

    const { unmount } = render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    expect(addListener).toHaveBeenCalledTimes(1)
    unmount()
    expect(removeListener).toHaveBeenCalledTimes(1)
  })

  it('keeps working when matchMedia is unavailable', () => {
    // @ts-expect-error simulate a non-browser environment
    window.matchMedia = undefined
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    expect(screen.getByTestId('resolved')).toHaveTextContent('light')
    fireEvent.click(screen.getByText('set-dark'))
    expect(screen.getByTestId('resolved')).toHaveTextContent('dark')
  })

  it('still toggles in memory when localStorage.setItem throws', () => {
    mockMatchMedia(false)
    const setItem = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('QuotaExceededError')
    })
    try {
      render(
        <ThemeProvider>
          <Probe />
        </ThemeProvider>,
      )
      fireEvent.click(screen.getByText('set-dark'))
      expect(screen.getByTestId('resolved')).toHaveTextContent('dark')
      expect(document.documentElement.classList.contains('dark')).toBe(true)
    } finally {
      setItem.mockRestore()
    }
  })
})

describe('useTheme fallback', () => {
  it('returns a safe light default outside the provider', () => {
    function Isolated() {
      const { theme, resolvedTheme, setTheme, toggleTheme } = useTheme()
      return (
        <div>
          <span data-testid="theme">{theme}</span>
          <span data-testid="resolved">{resolvedTheme}</span>
          <button onClick={() => setTheme('dark')}>set</button>
          <button onClick={toggleTheme}>toggle</button>
        </div>
      )
    }
    render(<Isolated />)
    expect(screen.getByTestId('theme')).toHaveTextContent('light')
    expect(screen.getByTestId('resolved')).toHaveTextContent('light')
    expect(() => fireEvent.click(screen.getByText('set'))).not.toThrow()
    expect(() => fireEvent.click(screen.getByText('toggle'))).not.toThrow()
  })
})

describe('ThemeToggle', () => {
  function renderToggle(props: { label?: string } = {}) {
    return render(
      <ThemeProvider>
        <ThemeToggle {...props} />
      </ThemeProvider>,
    )
  }

  it('renders an accessible button with default label and light-mode tooltip', () => {
    mockMatchMedia(false)
    renderToggle()
    const button = screen.getByRole('button', { name: 'Toggle colour theme' })
    expect(button).toHaveAttribute('title', 'Switch to dark mode')
    expect(button).toHaveAttribute('type', 'button')
  })

  it('toggles to dark and updates tooltip and localStorage', () => {
    mockMatchMedia(false)
    renderToggle()
    const button = screen.getByRole('button', { name: 'Toggle colour theme' })
    fireEvent.click(button)
    expect(button).toHaveAttribute('title', 'Switch to light mode')
    expect(localStorage.getItem('apexflow_theme')).toBe('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)
    fireEvent.click(button)
    expect(button).toHaveAttribute('title', 'Switch to dark mode')
    expect(localStorage.getItem('apexflow_theme')).toBe('light')
  })

  it('supports a custom label and renders standalone without a provider', () => {
    render(<ThemeToggle label="Switch theme" className="extra-class" />)
    const button = screen.getByRole('button', { name: 'Switch theme' })
    expect(button).toHaveAttribute('title', 'Switch to dark mode')
    expect(button.className).toContain('extra-class')
  })
})
