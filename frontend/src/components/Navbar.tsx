import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { ArrowRight, Menu, X } from 'lucide-react'
import { Logo } from '@/components/Logo'
import { ThemeToggle } from '@/components/ThemeToggle'
import { useAuth } from '@/context/AuthContext'
import { cn } from '@/lib/utils'

const NAV_LINKS = [
  { label: 'Product', to: '/#product' },
  { label: 'Features', to: '/#features' },
  { label: 'How it works', to: '/#how-it-works' },
  { label: 'Pricing', to: '/#pricing' },
]

export function Navbar() {
  const [isOpen, setIsOpen] = useState(false)
  const [scrolled, setScrolled] = useState(false)
  const location = useLocation()
  const { user } = useAuth()

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  // Close the mobile menu whenever the route changes.
  useEffect(() => {
    setIsOpen(false)
  }, [location.pathname, location.hash])

  return (
    <header
      className={cn(
        'fixed inset-x-0 top-0 z-50 transition-all duration-300',
        scrolled
          ? 'border-b border-af-border bg-af-surface/85 backdrop-blur-xl shadow-af-sm'
          : 'border-b border-transparent bg-transparent',
      )}
    >
      <nav className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:h-[72px] lg:px-8">
        <Link to="/" aria-label="ApexFlow home" className="rounded-xl focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-af-primary/20">
          <Logo size={36} />
        </Link>

        {/* Desktop navigation */}
        <div className="hidden items-center gap-1 md:flex">
          {NAV_LINKS.map((link) => (
            <Link
              key={link.label}
              to={link.to}
              className="rounded-lg px-3.5 py-2 text-sm font-medium text-af-body transition-colors hover:bg-af-surface-2 hover:text-af-ink"
            >
              {link.label}
            </Link>
          ))}
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <ThemeToggle />
          {user ? (
            <Link to="/dashboard" className="btn-primary hidden !px-4 !py-2 sm:inline-flex">
              Open dashboard
              <ArrowRight className="h-4 w-4" />
            </Link>
          ) : (
            <>
              <Link
                to="/login"
                className="hidden rounded-lg px-3 py-2 text-sm font-semibold text-af-body transition-colors hover:text-af-primary sm:inline-flex"
              >
                Log in
              </Link>
              <Link to="/register" className="btn-primary hidden !px-4 !py-2 sm:inline-flex">
                Try it free
                <ArrowRight className="h-4 w-4" />
              </Link>
            </>
          )}
          <button
            type="button"
            onClick={() => setIsOpen((open) => !open)}
            aria-label={isOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={isOpen}
            className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-af-border bg-af-surface text-af-ink md:hidden"
          >
            {isOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </nav>

      {/* Mobile navigation */}
      {isOpen && (
        <div className="border-t border-af-border bg-af-surface px-4 pb-5 pt-3 shadow-af-md md:hidden">
          <div className="flex flex-col gap-1">
            {NAV_LINKS.map((link) => (
              <Link
                key={link.label}
                to={link.to}
                onClick={() => setIsOpen(false)}
                className="rounded-lg px-3 py-2.5 text-sm font-medium text-af-body hover:bg-af-surface-2 hover:text-af-ink"
              >
                {link.label}
              </Link>
            ))}
          </div>
          <div className="mt-3 border-t border-af-border pt-4">
            {user ? (
              <Link to="/dashboard" className="btn-primary w-full">
                Open dashboard
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <div className="grid grid-cols-2 gap-2">
                <Link to="/login" className="btn-outline w-full">
                  Log in
                </Link>
                <Link to="/register" className="btn-primary w-full">
                  Try it free
                </Link>
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  )
}

export default Navbar
