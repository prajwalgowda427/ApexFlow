import React from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider } from '@/context/AuthContext'
import { Logo, LogoMark } from '@/components/Logo'
import { SafeLink } from '@/components/SafeLink'
import { Navbar } from '@/components/Navbar'
import { AppShell } from '@/components/AppShell'
import { AuthLayout } from '@/components/AuthLayout'
import { Hero } from '@/components/Hero'
import { Stats } from '@/components/Stats'
import { Features } from '@/components/Features'
import { HowItWorks } from '@/components/HowItWorks'
import { Testimonials } from '@/components/Testimonials'
import { Pricing } from '@/components/Pricing'
import { CTA } from '@/components/CTA'
import { Footer } from '@/components/Footer'

vi.mock('@/lib/api', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import api from '@/lib/api'

const mockedGet = vi.mocked(api.get)
const mockedPut = vi.mocked(api.put)

const USER = { id: 1, email: 'ada@example.com', name: 'Ada Lovelace', role: 'ADMIN' }

function LocationProbe() {
  const location = useLocation()
  return <span data-testid="location">{location.pathname + location.search}</span>
}

beforeEach(() => {
  localStorage.clear()
  vi.resetAllMocks()
})

afterEach(() => {
  localStorage.clear()
  Object.defineProperty(window, 'scrollY', { writable: true, configurable: true, value: 0 })
})

describe('Logo', () => {
  it('renders the accessible brand name, mark and wordmark', () => {
    const { container } = render(<Logo />)
    expect(screen.getByText('ApexFlow')).toHaveClass('sr-only')
    const svg = container.querySelector('svg')
    expect(svg).toHaveAttribute('aria-hidden', 'true')
    expect(svg).toHaveAttribute('width', '36')
    expect(container.querySelector('svg rect')).not.toBeNull()
    expect(container.querySelector('svg path')).not.toBeNull()
  })

  it('honours size, className and onDark props', () => {
    const { container } = render(
      <Logo size={52} onDark className="custom-logo" textClassName="custom-text" />,
    )
    const wrapper = container.firstElementChild as HTMLElement
    expect(wrapper.className).toContain('custom-logo')
    expect(container.querySelector('svg')).toHaveAttribute('width', '52')
    expect(container.querySelector('svg')).toHaveAttribute('height', '52')
    const wordmark = screen.getByText('Apex').parentElement as HTMLElement
    expect(wordmark.className).toContain('custom-text')
    expect(screen.getByText('Flow').className).toContain('from-indigo-300')
  })

  it('LogoMark renders an aria-hidden svg with the requested dimensions', () => {
    const { container } = render(<LogoMark size={40} className="mark" />)
    const svg = container.querySelector('svg')!
    expect(svg).toHaveAttribute('aria-hidden', 'true')
    expect(svg).toHaveAttribute('focusable', 'false')
    expect(svg).toHaveAttribute('width', '40')
    expect(svg.getAttribute('class')).toContain('mark')
    // Gradient ids are sanitised and unique so multiple marks can coexist.
    const firstRect = svg.querySelector('rect')!
    expect(firstRect.getAttribute('fill')).toMatch(/^url\(#afTile[a-zA-Z0-9]+\)$/)
  })
})

describe('SafeLink', () => {
  it('renders a plain anchor outside a router', () => {
    render(
      <SafeLink to="/target" className="lnk" title="Go">
        Plain link
      </SafeLink>,
    )
    const link = screen.getByRole('link', { name: 'Plain link' })
    expect(link.tagName).toBe('A')
    expect(link).toHaveAttribute('href', '/target')
    expect(link).toHaveAttribute('title', 'Go')
    expect(link.className).toBe('lnk')
  })

  it('navigates with the router when inside one', () => {
    render(
      <MemoryRouter initialEntries={['/start']}>
        <SafeLink to="/destination">Go there</SafeLink>
        <Routes>
          <Route path="/start" element={<span>start page</span>} />
          <Route path="/destination" element={<span>destination page</span>} />
        </Routes>
        <LocationProbe />
      </MemoryRouter>,
    )
    fireEvent.click(screen.getByRole('link', { name: 'Go there' }))
    expect(screen.getByText('destination page')).toBeInTheDocument()
    expect(screen.getByTestId('location')).toHaveTextContent('/destination')
  })

  it('invokes onClick handlers', () => {
    let clicked = 0
    render(
      <SafeLink to="/x" onClick={() => (clicked += 1)}>
        Click me
      </SafeLink>,
    )
    fireEvent.click(screen.getByRole('link', { name: 'Click me' }))
    expect(clicked).toBe(1)
  })
})

describe('Landing page sections', () => {
  it('Hero renders headline, CTAs and product preview', () => {
    render(
      <MemoryRouter>
        <Hero />
      </MemoryRouter>,
    )
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Plan, track, and ship')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('faster than ever')
    expect(screen.getByText('Trusted by modern engineering teams')).toBeInTheDocument()
    expect(screen.getByText('Free forever plan')).toBeInTheDocument()
    expect(screen.getByText('No credit card required')).toBeInTheDocument()
    expect(screen.getByText('Set up in 2 minutes')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Get started/i })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: /See how it works/i })).toHaveAttribute(
      'href',
      '/#how-it-works',
    )
    expect(screen.getByText('2,000+ teams shipping every week')).toBeInTheDocument()
    expect(screen.getByText(/Sprint 14 .* Core Platform/)).toBeInTheDocument()
    expect(screen.getByText(/6 tickets .* 4 days remaining/)).toBeInTheDocument()
    expect(screen.getByText('VPN access for new hires')).toBeInTheDocument()
    expect(screen.getByText('IT-442')).toBeInTheDocument()
    expect(screen.getByText('Deploy succeeded')).toBeInTheDocument()
    expect(screen.getByText('+24% velocity')).toBeInTheDocument()
    expect(document.getElementById('product')).not.toBeNull()
  })

  it('Stats renders the four headline metrics', () => {
    render(<Stats />)
    for (const value of ['50K+', '99.9%', '200+', '10x']) {
      expect(screen.getByText(value)).toBeInTheDocument()
    }
    expect(screen.getByText('Tickets tracked monthly')).toBeInTheDocument()
    expect(screen.getByText('Uptime SLA')).toBeInTheDocument()
    expect(screen.getByText('Integrations')).toBeInTheDocument()
    expect(screen.getByText('Faster resolution')).toBeInTheDocument()
  })

  it('Features lists all six capabilities', () => {
    render(<Features />)
    const titles = [
      'Unified Ticket Management',
      'Bug & QA Tracking',
      'Sprints & Backlog',
      'SLA & Time Tracking',
      'Enterprise Security',
      'Real-time Reports',
    ]
    for (const title of titles) {
      expect(screen.getByRole('heading', { name: title })).toBeInTheDocument()
    }
    expect(document.getElementById('features')).not.toBeNull()
    expect(screen.getByText('Everything your team needs to ship')).toBeInTheDocument()
  })

  it('HowItWorks renders the three workflow steps', () => {
    render(<HowItWorks />)
    expect(document.getElementById('how-it-works')).not.toBeNull()
    expect(screen.getByText('From backlog to production')).toBeInTheDocument()
    for (const step of ['01', '02', '03']) {
      expect(screen.getByText(step)).toBeInTheDocument()
    }
    expect(screen.getByRole('heading', { name: 'Create your project' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Add tickets' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Run your sprint' })).toBeInTheDocument()
  })

  it('Testimonials renders three rated customer stories', () => {
    render(<Testimonials />)
    expect(screen.getByText('Loved by teams that ship')).toBeInTheDocument()
    expect(screen.getAllByLabelText('5 out of 5 stars')).toHaveLength(3)
    expect(screen.getByText('Sarah Chen')).toBeInTheDocument()
    expect(screen.getByText('Marcus Rivers')).toBeInTheDocument()
    expect(screen.getByText('Elena Petrov')).toBeInTheDocument()
    expect(screen.getByText('Engineering Manager, TechFlow Inc.')).toBeInTheDocument()
    expect(screen.getByText('CTO, DevStudio')).toBeInTheDocument()
    expect(screen.getByText('QA Lead, ScaleUp Systems')).toBeInTheDocument()
    expect(screen.getByText('SC')).toBeInTheDocument()
    expect(screen.getByText('MR')).toBeInTheDocument()
    expect(screen.getByText('EP')).toBeInTheDocument()
  })

  it('Pricing shows three plans with features and CTAs', () => {
    render(
      <MemoryRouter>
        <Pricing />
      </MemoryRouter>,
    )
    expect(document.getElementById('pricing')).not.toBeNull()
    expect(screen.getByText('Starter')).toBeInTheDocument()
    expect(screen.getByText('Professional')).toBeInTheDocument()
    expect(screen.getByText('Enterprise')).toBeInTheDocument()
    expect(screen.getByText('$0')).toBeInTheDocument()
    expect(screen.getByText('$9')).toBeInTheDocument()
    expect(screen.getByText('Custom')).toBeInTheDocument()
    expect(screen.getByText('Most popular')).toBeInTheDocument()
    expect(screen.getByText('Best value')).toBeInTheDocument()
    expect(screen.getByText('Up to 5 users')).toBeInTheDocument()
    expect(screen.getByText('SSO / SAML')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Get started' })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: 'Start free trial' })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: 'Contact sales' })).toHaveAttribute('href', '/#cta')
  })

  it('CTA renders headline and contact actions', () => {
    render(
      <MemoryRouter>
        <CTA />
      </MemoryRouter>,
    )
    expect(document.getElementById('cta')).not.toBeNull()
    expect(screen.getByRole('heading', { name: /Ready to flow\?/ })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Start free trial/i })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: /Talk to sales/i })).toHaveAttribute(
      'href',
      'mailto:sales@apexflow.io',
    )
  })

  it('Footer renders all link columns, socials and copyright', () => {
    render(
      <MemoryRouter>
        <Footer />
      </MemoryRouter>,
    )
    const footer = screen.getByRole('contentinfo')
    for (const heading of ['Product', 'Company', 'Resources']) {
      expect(within(footer).getByRole('heading', { name: heading })).toBeInTheDocument()
    }
    expect(within(footer).getByRole('link', { name: 'ApexFlow home' })).toHaveAttribute('href', '/')
    expect(within(footer).getAllByRole('link', { name: 'Features' })[0]).toHaveAttribute(
      'href',
      '/#features',
    )
    expect(within(footer).getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/login')
    expect(within(footer).getByRole('link', { name: 'Create account' })).toHaveAttribute(
      'href',
      '/register',
    )
    expect(within(footer).getByRole('link', { name: 'Dashboard' })).toHaveAttribute('href', '/dashboard')
    expect(within(footer).getByRole('link', { name: 'Settings' })).toHaveAttribute('href', '/settings')
    expect(within(footer).getByRole('link', { name: 'Twitter' })).toBeInTheDocument()
    expect(within(footer).getByRole('link', { name: 'LinkedIn' })).toBeInTheDocument()
    expect(within(footer).getByRole('link', { name: 'GitHub' })).toBeInTheDocument()
    expect(footer).toHaveTextContent(String(new Date().getFullYear()))
    expect(within(footer).getByText('All systems operational')).toBeInTheDocument()
  })
})

describe('Navbar', () => {
  it('renders brand, all marketing links and auth actions when logged out', () => {
    render(
      <MemoryRouter>
        <Navbar />
      </MemoryRouter>,
    )
    expect(screen.getByRole('link', { name: 'ApexFlow home' })).toHaveAttribute('href', '/')
    for (const [label, href] of [
      ['Product', '/#product'],
      ['Features', '/#features'],
      ['How it works', '/#how-it-works'],
      ['Pricing', '/#pricing'],
    ]) {
      expect(screen.getByRole('link', { name: label })).toHaveAttribute('href', href)
    }
    expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute('href', '/login')
    expect(screen.getByRole('link', { name: /Try it free/i })).toHaveAttribute('href', '/register')
    expect(screen.queryByRole('link', { name: /Open dashboard/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Toggle colour theme' })).toBeInTheDocument()
  })

  it('shows Open dashboard instead of auth links when a user is signed in', () => {
    localStorage.setItem('apexflow_token', 'tok')
    localStorage.setItem('apexflow_user', JSON.stringify(USER))
    render(
      <MemoryRouter>
        <AuthProvider>
          <Navbar />
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(screen.getByRole('link', { name: /Open dashboard/i })).toHaveAttribute('href', '/dashboard')
    expect(screen.queryByRole('link', { name: 'Log in' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Try it free/i })).not.toBeInTheDocument()
  })

  it('adds the scrolled styling once the page is scrolled', () => {
    render(
      <MemoryRouter>
        <Navbar />
      </MemoryRouter>,
    )
    const header = document.querySelector('header')!
    expect(header.className).toContain('border-transparent')
    expect(header.className).not.toContain('backdrop-blur-xl')

    Object.defineProperty(window, 'scrollY', { writable: true, configurable: true, value: 40 })
    fireEvent.scroll(window)
    expect(header.className).toContain('backdrop-blur-xl')
    expect(header.className).toContain('shadow-af-sm')

    Object.defineProperty(window, 'scrollY', { writable: true, configurable: true, value: 0 })
    fireEvent.scroll(window)
    expect(header.className).toContain('border-transparent')
  })

  it('opens and closes the mobile menu and navigates from it', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <Navbar />
        <Routes>
          <Route path="/" element={<span>home route</span>} />
          <Route path="/login" element={<span>login route</span>} />
        </Routes>
        <LocationProbe />
      </MemoryRouter>,
    )
    const openButton = screen.getByRole('button', { name: 'Open menu' })
    expect(openButton).toHaveAttribute('aria-expanded', 'false')
    expect(screen.getAllByRole('link', { name: 'Log in' })).toHaveLength(1)

    fireEvent.click(openButton)
    const closeButton = screen.getByRole('button', { name: 'Close menu' })
    expect(closeButton).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getAllByRole('link', { name: 'Log in' })).toHaveLength(2)
    expect(screen.getAllByRole('link', { name: /Try it free/i })).toHaveLength(2)

    // Navigate via the mobile link: the menu closes on route change.
    const mobileLogin = screen.getAllByRole('link', { name: 'Log in' })[1]
    fireEvent.click(mobileLogin)
    expect(screen.getByText('login route')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Open menu' })).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: 'Log in' })).toHaveLength(1)
  })

  it('closes the mobile menu with the toggle and shows the dashboard CTA for signed-in users', () => {
    localStorage.setItem('apexflow_token', 'tok')
    localStorage.setItem('apexflow_user', JSON.stringify(USER))
    render(
      <MemoryRouter>
        <AuthProvider>
          <Navbar />
        </AuthProvider>
      </MemoryRouter>,
    )
    fireEvent.click(screen.getByRole('button', { name: 'Open menu' }))
    expect(screen.getAllByRole('link', { name: /Open dashboard/i })).toHaveLength(2)
    expect(screen.queryByRole('link', { name: 'Log in' })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Close menu' }))
    expect(screen.getByRole('button', { name: 'Open menu' })).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: /Open dashboard/i })).toHaveLength(1)
  })
})

describe('AuthLayout', () => {
  it('renders title, subtitle, children, footer and brand panel', () => {
    render(
      <MemoryRouter>
        <AuthLayout
          title="Welcome back"
          subtitle="Sign in to continue"
          footer={<span>footer content</span>}
        >
          <form>
            <input aria-label="field" />
          </form>
        </AuthLayout>
      </MemoryRouter>,
    )
    expect(screen.getByRole('heading', { level: 1, name: 'Welcome back' })).toBeInTheDocument()
    expect(screen.getByText('Sign in to continue')).toBeInTheDocument()
    expect(screen.getByLabelText('field')).toBeInTheDocument()
    expect(screen.getByText('footer content')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'ApexFlow home' })).toHaveAttribute('href', '/')
    expect(screen.getByRole('button', { name: 'Toggle colour theme' })).toBeInTheDocument()
    expect(
      screen.getByRole('heading', { level: 2, name: 'One workspace for IT, development and QA teams.' }),
    ).toBeInTheDocument()
    expect(screen.getByText('Project management, in flow')).toBeInTheDocument()
    expect(screen.getByText('Unified IT, developer and QA workflows in one place')).toBeInTheDocument()
    expect(screen.getByText('Kanban boards, sprints and backlog with real-time updates')).toBeInTheDocument()
    expect(screen.getByText('Role-based access with JWT security and Redis caching')).toBeInTheDocument()
    expect(screen.getByText('Tickets / month')).toBeInTheDocument()
    expect(screen.getByText('Sarah Chen')).toBeInTheDocument()
    expect(screen.getByText('Engineering Manager, TechFlow Inc.')).toBeInTheDocument()
  })
})

describe('AppShell', () => {
  function renderShell(path: string, signedIn = true) {
    if (signedIn) {
      localStorage.setItem('apexflow_token', 'tok')
      localStorage.setItem('apexflow_user', JSON.stringify(USER))
    }
    return render(
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <Routes>
            <Route element={<AppShell />}>
              <Route path="*" element={<div data-testid="outlet">Page content</div>} />
            </Route>
            <Route path="/login" element={<div data-testid="login-route">Login page</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    )
  }

  it.each([
    ['/dashboard', 'Dashboard'],
    ['/board', 'Kanban Board'],
    ['/tickets/new', 'New Ticket'],
    ['/tickets/42', 'Ticket details'],
    ['/projects', 'Projects'],
    ['/projects/42', 'Projects'],
    ['/sprints', 'Sprints'],
    ['/settings', 'Settings'],
    ['/somewhere-else', 'ApexFlow'],
  ])('sets the top-bar title for %s to %s', (path, title) => {
    renderShell(path)
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(title)
    expect(screen.getByTestId('outlet')).toBeInTheDocument()
  })

  it('renders sidebar navigation, user summary and theme toggle', () => {
    renderShell('/dashboard')
    const nav = screen.getByRole('navigation', { name: 'Main navigation' })
    for (const [label, href] of [
      ['Dashboard', '/dashboard'],
      ['Kanban Board', '/board'],
      ['New Ticket', '/tickets/new'],
      ['Projects', '/projects'],
      ['Sprints', '/sprints'],
      ['Settings', '/settings'],
    ]) {
      expect(within(nav).getByRole('link', { name: label })).toHaveAttribute('href', href)
    }
    expect(within(nav).getByRole('link', { name: 'Dashboard' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
    expect(screen.getByText('ADMIN')).toBeInTheDocument()
    // The avatar initials appear in both the sidebar footer and the top bar.
    expect(screen.getAllByText('AL')).toHaveLength(2)
    // Theme toggle is rendered in the sidebar and again in the mobile top bar.
    expect(screen.getAllByRole('button', { name: 'Toggle colour theme' }).length).toBeGreaterThanOrEqual(2)
    // Top bar has a second New Ticket shortcut.
    const newTicketLinks = screen.getAllByRole('link', { name: /New Ticket/i })
    expect(newTicketLinks.length).toBe(2)
    expect(newTicketLinks.every((link) => link.getAttribute('href') === '/tickets/new')).toBe(true)
  })

  it('shows fallback identity when no user is stored', () => {
    renderShell('/dashboard', false)
    expect(screen.getByText('ApexFlow user')).toBeInTheDocument()
    expect(screen.getByText('MEMBER')).toBeInTheDocument()
    expect(screen.getAllByText('U')).toHaveLength(2)
    expect(document.querySelector('[title="Account"]')).not.toBeNull()
  })

  it('signs out from the sidebar, clearing auth', () => {
    renderShell('/dashboard')
    fireEvent.click(screen.getByRole('button', { name: /Sign out/i }))
    expect(localStorage.getItem('apexflow_token')).toBeNull()
    expect(localStorage.getItem('apexflow_user')).toBeNull()
  })

  it('opens and closes the mobile navigation drawer', () => {
    renderShell('/board')
    expect(screen.queryByRole('button', { name: 'Close navigation' })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Open navigation' }))
    expect(screen.getByRole('button', { name: 'Close navigation' })).toBeInTheDocument()
    expect(screen.getAllByRole('navigation', { name: 'Main navigation' })).toHaveLength(2)
    fireEvent.click(screen.getByRole('button', { name: 'Close navigation' }))
    expect(screen.queryByRole('button', { name: 'Close navigation' })).not.toBeInTheDocument()

    // Selecting a destination inside the drawer closes it again.
    fireEvent.click(screen.getByRole('button', { name: 'Open navigation' }))
    const drawerNavs = screen.getAllByRole('navigation', { name: 'Main navigation' })
    fireEvent.click(within(drawerNavs[1]).getByRole('link', { name: 'Settings' }))
    expect(screen.queryByRole('button', { name: 'Close navigation' })).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Settings')
  })

  it('loads notifications for the signed-in user, shows the unread badge and opens the dropdown', async () => {
    mockedGet.mockResolvedValue({
      data: [
        {
          id: 1,
          user_id: 1,
          title: 'You were assigned a ticket',
          message: 'Fix the checkout crash',
          is_read: false,
          created_at: '2026-12-28T10:00:00Z',
        },
        {
          id: 2,
          user_id: 1,
          title: 'New comment',
          message: null,
          is_read: true,
          created_at: '2026-12-27T10:00:00Z',
        },
      ],
    })
    renderShell('/dashboard')
    expect(await screen.findByRole('button', { name: 'Notifications, 1 unread' })).toBeInTheDocument()
    expect(mockedGet).toHaveBeenCalledWith('/notifications/', { params: { user_id: 1 } })

    fireEvent.click(screen.getByRole('button', { name: 'Notifications, 1 unread' }))
    const panel = screen.getByRole('dialog', { name: 'Notifications panel' })
    expect(within(panel).getByText('You were assigned a ticket')).toBeInTheDocument()
    expect(within(panel).getByText('Fix the checkout crash')).toBeInTheDocument()
    expect(within(panel).getByText('New comment')).toBeInTheDocument()
    expect(within(panel).getByRole('link', { name: 'Notification preferences' })).toHaveAttribute(
      'href',
      '/settings?tab=notifications',
    )

    mockedPut.mockResolvedValueOnce({ data: { id: 1, is_read: true } })
    fireEvent.click(within(panel).getByText('You were assigned a ticket'))
    await waitFor(() => expect(mockedPut).toHaveBeenCalledWith('/notifications/1/read'))
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Notifications' })).toBeInTheDocument(),
    )
    expect(within(panel).queryByText('1')).not.toBeInTheDocument()
  })

  it('marks all unread notifications as read', async () => {
    mockedGet.mockResolvedValue({
      data: [
        { id: 1, user_id: 1, title: 'First', is_read: false, created_at: '2026-12-28T10:00:00Z' },
        { id: 2, user_id: 1, title: 'Second', is_read: false, created_at: '2026-12-28T11:00:00Z' },
      ],
    })
    mockedPut.mockResolvedValue({ data: {} })
    renderShell('/dashboard')
    fireEvent.click(await screen.findByRole('button', { name: 'Notifications, 2 unread' }))
    fireEvent.click(screen.getByRole('button', { name: 'Mark all as read' }))
    await waitFor(() => expect(mockedPut).toHaveBeenCalledTimes(2))
    expect(mockedPut).toHaveBeenCalledWith('/notifications/1/read')
    expect(mockedPut).toHaveBeenCalledWith('/notifications/2/read')
    expect(await screen.findByRole('button', { name: 'Notifications' })).toBeInTheDocument()
  })

  it('shows notification errors and reverts a failed read receipt', async () => {
    mockedGet.mockResolvedValue({
      data: [
        { id: 1, user_id: 1, title: 'First', is_read: false, created_at: '2026-12-28T10:00:00Z' },
      ],
    })
    mockedPut.mockRejectedValueOnce(new Error('down'))
    renderShell('/dashboard')
    fireEvent.click(await screen.findByRole('button', { name: 'Notifications, 1 unread' }))
    fireEvent.click(await screen.findByText('First'))
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not update the notification.')
    expect(screen.getByRole('button', { name: 'Notifications, 1 unread' })).toBeInTheDocument()
  })

  it('shows the empty and error states for notifications', async () => {
    mockedGet.mockRejectedValue(new Error('network down'))
    renderShell('/dashboard')
    fireEvent.click(screen.getByRole('button', { name: 'Notifications' }))
    expect(await screen.findByText('You are all caught up.')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Could not load notifications.')
  })
})
