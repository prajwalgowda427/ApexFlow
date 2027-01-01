import React, { useEffect } from 'react'
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { Navbar } from './components/Navbar'
import { Hero } from './components/Hero'
import { Features } from './components/Features'
import { Stats } from './components/Stats'
import { HowItWorks } from './components/HowItWorks'
import { Testimonials } from './components/Testimonials'
import { Pricing } from './components/Pricing'
import { CTA } from './components/CTA'
import { Footer } from './components/Footer'
import { AppShell } from './components/AppShell'
import { Logo } from './components/Logo'
import Dashboard from './pages/Dashboard'
import Board from './pages/Board'
import { TicketDetail } from './pages/TicketDetail'
import { NewTicket } from './pages/NewTicket'
import Projects from './pages/Projects'
import Sprints from './pages/Sprints'
import { Settings } from './pages/Settings'
import { Login } from './pages/Login'
import { Register } from './pages/Register'
import { ForgotPassword } from './pages/ForgotPassword'
import { ResetPassword } from './pages/ResetPassword'
import { OAuthCallback } from './pages/OAuthCallback'
import { useAuth } from './context/AuthContext'
import { Link } from 'react-router-dom'

function FullPageLoader() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-af-bg">
      <div className="flex flex-col items-center gap-4">
        <Logo size={44} />
        <div className="h-1 w-40 overflow-hidden rounded-full bg-af-border">
          <div className="h-full w-1/2 animate-pulse rounded-full bg-af-grad" />
        </div>
        <span className="text-xs font-medium text-af-muted">Loading your workspace...</span>
      </div>
    </div>
  )
}

/** Browser tab title for every route ("ApexFlow | <Page>"). */
export function pageTitleFor(pathname: string): string {
  if (pathname === '/') return 'ApexFlow | Homepage'
  if (pathname === '/features') return 'ApexFlow | Features'
  if (pathname === '/pricing') return 'ApexFlow | Pricing'
  if (pathname === '/login') return 'ApexFlow | Login'
  if (pathname === '/register') return 'ApexFlow | Create Account'
  if (pathname === '/forgot-password') return 'ApexFlow | Forgot Password'
  if (pathname === '/reset-password') return 'ApexFlow | Reset Password'
  if (pathname === '/oauth/callback') return 'ApexFlow | Signing In'
  if (pathname === '/dashboard') return 'ApexFlow | Dashboard'
  if (pathname === '/board' || pathname === '/tickets') return 'ApexFlow | Kanban Board'
  if (pathname === '/tickets/new') return 'ApexFlow | New Ticket'
  if (/^\/tickets\/\d+\/?$/.test(pathname)) return 'ApexFlow | Ticket Details'
  if (pathname === '/projects' || pathname === '/projects/new') return 'ApexFlow | Projects'
  if (pathname === '/sprints') return 'ApexFlow | Sprints'
  if (pathname === '/settings' || pathname === '/settings/security') return 'ApexFlow | Settings'
  return 'ApexFlow | Page Not Found'
}

function DocumentTitleManager() {
  const { pathname } = useLocation()
  useEffect(() => {
    document.title = pageTitleFor(pathname)
  }, [pathname])
  return null
}

// Protected route wrapper
function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth()
  if (isLoading) return <FullPageLoader />
  if (!user) return <Navigate to="/login" replace />
  return <>{children}</>
}

// Public-only route wrapper (redirect if already logged in)
function PublicRoute({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth()
  if (isLoading) return <FullPageLoader />
  if (user) return <Navigate to="/dashboard" replace />
  return <>{children}</>
}

/** Scroll to the hash target (or top on navigation) and offset for the fixed navbar. */
function ScrollManager() {
  const { pathname, hash } = useLocation()
  useEffect(() => {
    if (hash) {
      const id = decodeURIComponent(hash.slice(1))
      const target = document.getElementById(id)
      if (target) {
        requestAnimationFrame(() => {
          target.scrollIntoView({ behavior: 'smooth', block: 'start' })
        })
        return
      }
    }
    window.scrollTo({ top: 0, left: 0 })
  }, [pathname, hash])
  return null
}

function PublicLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-af-bg">
      <Navbar />
      <main className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}

function HomePage() {
  return (
    <>
      <Hero />
      <Stats />
      <Features />
      <HowItWorks />
      <Testimonials />
      <Pricing />
      <CTA />
    </>
  )
}

function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-af-bg px-4 text-center">
      <Logo size={40} />
      <p className="mt-8 text-6xl font-extrabold tracking-tight text-gradient">404</p>
      <h1 className="mt-3 text-2xl font-bold text-af-ink">This page took a different flow</h1>
      <p className="mt-2 max-w-md text-sm text-af-body">
        The page you are looking for does not exist or may have been moved.
      </p>
      <div className="mt-7 flex gap-3">
        <Link to="/" className="btn-outline">
          Back to home
        </Link>
        <Link to="/dashboard" className="btn-primary">
          Open dashboard
        </Link>
      </div>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <DocumentTitleManager />
      <ScrollManager />
      <Routes>
        {/* Public marketing site */}
        <Route element={<PublicLayout />}>
          <Route path="/" element={<HomePage />} />
          <Route
            path="/features"
            element={
              <div className="pt-16">
                <Features />
              </div>
            }
          />
          <Route
            path="/pricing"
            element={
              <div className="pt-16">
                <Pricing />
              </div>
            }
          />
        </Route>

        {/* Auth pages (no navbar/footer) */}
        <Route path="/login" element={<PublicRoute><Login /></PublicRoute>} />
        <Route path="/register" element={<PublicRoute><Register /></PublicRoute>} />
        <Route path="/forgot-password" element={<PublicRoute><ForgotPassword /></PublicRoute>} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="/oauth/callback" element={<OAuthCallback />} />

        {/* Protected application */}
        <Route
          element={
            <ProtectedRoute>
              <AppShell />
            </ProtectedRoute>
          }
        >
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/board" element={<Board />} />
          <Route path="/tickets/new" element={<NewTicket />} />
          <Route path="/tickets/:id" element={<TicketDetail />} />
          <Route path="/projects" element={<Projects />} />
          <Route path="/projects/new" element={<Navigate to="/projects?new=1" replace />} />
          <Route path="/sprints" element={<Sprints />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/settings/security" element={<Navigate to="/settings" replace />} />
        </Route>

        <Route path="/tickets" element={<Navigate to="/board" replace />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </BrowserRouter>
  )
}
