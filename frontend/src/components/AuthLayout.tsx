import React from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, ShieldCheck, Sparkles, TrendingUp, Zap } from 'lucide-react'
import { Logo } from '@/components/Logo'
import { ThemeToggle } from '@/components/ThemeToggle'

const highlights = [
  'Unified IT, developer and QA workflows in one place',
  'Kanban boards, sprints and backlog with real-time updates',
  'Role-based access with JWT security and Redis caching',
]

export function AuthLayout({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string
  subtitle: string
  children: React.ReactNode
  footer: React.ReactNode
}) {
  return (
    <div className="grid min-h-screen bg-af-bg lg:grid-cols-2">
      {/* Form side */}
      <div className="relative flex flex-col px-5 py-6 sm:px-10 lg:px-14">
        <div className="flex items-center justify-between">
          <Link
            to="/"
            aria-label="ApexFlow home"
            className="rounded-xl focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-af-primary/20"
          >
            <Logo size={34} />
          </Link>
          <ThemeToggle />
        </div>

        <div className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-md animate-fade-in">
            <h1 className="text-3xl font-extrabold tracking-tight text-af-ink">{title}</h1>
            <p className="mt-2 text-sm text-af-body sm:text-base">{subtitle}</p>
            <div className="mt-8">{children}</div>
            <div className="mt-8 text-center text-sm text-af-body">{footer}</div>
          </div>
        </div>

        <p className="text-center text-xs text-af-muted">
          © {new Date().getFullYear()} ApexFlow Inc. · Secure workspace access
        </p>
      </div>

      {/* Brand side */}
      <div className="relative hidden overflow-hidden bg-slate-950 lg:flex lg:flex-col lg:justify-between">
        <div aria-hidden="true" className="pointer-events-none absolute inset-0">
          <div className="absolute inset-0 bg-grid opacity-[0.14]" />
          <div className="absolute -left-20 top-10 h-96 w-96 rounded-full bg-indigo-600/40 blur-[110px]" />
          <div className="absolute -right-16 bottom-0 h-[420px] w-[420px] rounded-full bg-cyan-500/30 blur-[120px]" />
          <div className="absolute left-1/3 top-1/2 h-64 w-64 rounded-full bg-violet-600/25 blur-[100px]" />
        </div>

        <div className="relative z-10 flex items-center gap-2 px-12 pt-10">
          <Logo size={34} onDark />
        </div>

        <div className="relative z-10 px-12 py-10 xl:px-16">
          <div className="eyebrow !border-white/15 !bg-white/5 !text-indigo-200">
            <Sparkles className="h-3.5 w-3.5" />
            Project management, in flow
          </div>
          <h2 className="mt-5 max-w-lg text-3xl font-extrabold leading-tight tracking-tight text-white xl:text-4xl">
            One workspace for IT, development and QA teams.
          </h2>
          <p className="mt-4 max-w-md text-sm leading-relaxed text-slate-300 xl:text-base">
            Plan sprints, track incidents and squash bugs without juggling three tools.
            ApexFlow keeps every ticket moving in the same direction.
          </p>

          <ul className="mt-8 space-y-3.5">
            {highlights.map((item) => (
              <li key={item} className="flex items-start gap-3 text-sm text-slate-200">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-cyan-300" />
                {item}
              </li>
            ))}
          </ul>

          {/* Mini metric strip */}
          <div className="mt-10 grid max-w-lg grid-cols-3 gap-3">
            {[
              { icon: TrendingUp, value: '10x', label: 'Faster resolution' },
              { icon: Zap, value: '50K+', label: 'Tickets / month' },
              { icon: ShieldCheck, value: '99.9%', label: 'Uptime SLA' },
            ].map((metric) => (
              <div
                key={metric.label}
                className="rounded-2xl border border-white/10 bg-white/[0.04] p-4 backdrop-blur"
              >
                <metric.icon className="h-4 w-4 text-cyan-300" />
                <p className="mt-3 text-xl font-extrabold text-white">{metric.value}</p>
                <p className="text-[11px] text-slate-400">{metric.label}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 px-12 pb-10 xl:px-16">
          <figure className="max-w-lg rounded-2xl border border-white/10 bg-white/[0.04] p-5 backdrop-blur">
            <blockquote className="text-sm leading-relaxed text-slate-200">
              “ApexFlow replaced Jira for our team. Sprint planning is intuitive, and QA
              finally has a proper bug workflow.”
            </blockquote>
            <figcaption className="mt-4 flex items-center gap-3">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-500 text-xs font-bold text-white">
                SC
              </span>
              <span>
                <span className="block text-sm font-semibold text-white">Sarah Chen</span>
                <span className="block text-xs text-slate-400">Engineering Manager, TechFlow Inc.</span>
              </span>
            </figcaption>
          </figure>
        </div>
      </div>
    </div>
  )
}

export default AuthLayout
