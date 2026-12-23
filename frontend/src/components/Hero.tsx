import { ArrowRight, CheckCircle2, Github, Play, ShieldCheck, Sparkles, TrendingUp, Zap } from 'lucide-react'
import { Link } from 'react-router-dom'

const previewColumns = [
  {
    title: 'To Do',
    dot: 'bg-slate-400',
    cards: [
      { id: 'IT-442', title: 'VPN access for new hires', tone: 'bg-sky-500/10 text-sky-600 dark:text-sky-300', type: 'IT' },
      { id: 'DEV-189', title: 'OAuth refresh-token rotation', tone: 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-300', type: 'DEV' },
    ],
  },
  {
    title: 'In Progress',
    dot: 'bg-blue-500',
    cards: [
      { id: 'BUG-301', title: 'Checkout total wrong on retry', tone: 'bg-rose-500/10 text-rose-600 dark:text-rose-300', type: 'BUG' },
      { id: 'DEV-204', title: 'Board drag-and-drop polish', tone: 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-300', type: 'DEV' },
    ],
  },
  {
    title: 'Done',
    dot: 'bg-emerald-500',
    cards: [
      { id: 'DEV-178', title: 'Redis response caching', tone: 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-300', type: 'DEV' },
      { id: 'DEV-171', title: 'Sprint velocity report', tone: 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-300', type: 'DEV' },
    ],
  },
]

export function Hero() {
  return (
    <section id="product" className="relative overflow-hidden pb-20 pt-28 lg:pb-28 lg:pt-36">
      {/* Ambient background */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute inset-0 bg-grid opacity-70" />
        <div className="absolute -left-32 -top-32 h-[520px] w-[520px] rounded-full bg-indigo-400/25 blur-[120px] animate-blob dark:bg-indigo-500/20" />
        <div className="absolute -right-24 top-24 h-[460px] w-[460px] rounded-full bg-cyan-400/20 blur-[120px] animate-blob delay-500 dark:bg-cyan-500/15" />
        <div className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-af-bg to-transparent" />
      </div>

      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid items-center gap-14 lg:grid-cols-12 lg:gap-10">
          {/* Copy */}
          <div className="animate-fade-in lg:col-span-6">
            <div className="eyebrow">
              <Sparkles className="h-3.5 w-3.5" />
              Trusted by modern engineering teams
            </div>
            <h1 className="mt-6 text-4xl font-extrabold leading-[1.08] tracking-tight text-af-ink sm:text-5xl lg:text-6xl">
              Plan, track, and ship{' '}
              <span className="text-gradient">faster than ever</span>
            </h1>
            <p className="mt-6 max-w-xl text-base leading-relaxed text-af-body sm:text-lg">
              ApexFlow unifies IT tickets, developer stories, and QA bug tracking
              into one powerful workspace. Built for teams that sprint hard and
              deliver faster.
            </p>

            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link to="/register" className="btn-primary !px-6 !py-3 text-base">
                Get started
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link to="/#how-it-works" className="btn-outline !px-6 !py-3 text-base">
                <Play className="h-4 w-4" />
                See how it works
              </Link>
            </div>

            <ul className="mt-7 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-af-muted">
              {['Free forever plan', 'No credit card required', 'Set up in 2 minutes'].map((item) => (
                <li key={item} className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-af-success" />
                  {item}
                </li>
              ))}
            </ul>

            <div className="mt-10 flex flex-wrap items-center gap-5 border-t border-af-border pt-6">
              <div className="flex -space-x-2.5">
                {[
                  { label: 'SC', cls: 'from-indigo-500 to-violet-500' },
                  { label: 'MR', cls: 'from-cyan-500 to-sky-500' },
                  { label: 'EP', cls: 'from-amber-500 to-orange-500' },
                  { label: 'JL', cls: 'from-emerald-500 to-teal-500' },
                ].map((avatar) => (
                  <span
                    key={avatar.label}
                    className={`inline-flex h-9 w-9 items-center justify-center rounded-full border-2 border-af-surface bg-gradient-to-br ${avatar.cls} text-[10px] font-bold text-white shadow-af-sm`}
                  >
                    {avatar.label}
                  </span>
                ))}
              </div>
              <div className="text-sm">
                <p className="flex items-center gap-1.5 font-semibold text-af-ink">
                  <Github className="h-4 w-4" />
                  2,000+ teams shipping every week
                </p>
                <p className="text-xs text-af-muted">IT, engineering and QA in one flow</p>
              </div>
            </div>
          </div>

          {/* Product preview */}
          <div className="relative animate-slide-up delay-100 lg:col-span-6">
            <div
              aria-hidden="true"
              className="absolute -inset-4 -z-10 rounded-[2rem] bg-af-grad opacity-20 blur-2xl"
            />
            <div className="card overflow-hidden !rounded-3xl shadow-af-lg">
              {/* Window chrome */}
              <div className="flex items-center justify-between border-b border-af-border bg-af-surface-2/70 px-4 py-3">
                <div className="flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-rose-400" />
                  <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
                  <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
                </div>
                <span className="rounded-md bg-af-surface px-2.5 py-1 text-[11px] font-medium text-af-muted ring-1 ring-af-border">
                  app.apexflow.io / board
                </span>
                <span className="flex items-center gap-1 text-[11px] font-medium text-af-success">
                  <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-af-success" />
                  Live
                </span>
              </div>

              {/* Mini kanban */}
              <div className="bg-af-bg/60 p-4">
                <div className="mb-4 flex items-center justify-between">
                  <div>
                    <p className="text-sm font-bold text-af-ink">Sprint 14 · Core Platform</p>
                    <p className="text-[11px] text-af-muted">6 tickets · 4 days remaining</p>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-af-success/10 px-2.5 py-1 text-[11px] font-semibold text-af-success">
                    <TrendingUp className="h-3 w-3" />
                    34 pts
                  </span>
                </div>

                <div className="grid grid-cols-3 gap-3">
                  {previewColumns.map((column) => (
                    <div key={column.title} className="rounded-xl border border-af-border bg-af-surface-2/60 p-2.5">
                      <div className="mb-2 flex items-center gap-1.5 px-0.5">
                        <span className={`h-1.5 w-1.5 rounded-full ${column.dot}`} />
                        <span className="text-[11px] font-semibold text-af-body">{column.title}</span>
                      </div>
                      <div className="space-y-2">
                        {column.cards.map((card) => (
                          <div
                            key={card.id}
                            className="rounded-lg border border-af-border bg-af-surface p-2.5 shadow-af-sm"
                          >
                            <span className={`inline-flex rounded px-1.5 py-0.5 text-[9px] font-bold tracking-wide ${card.tone}`}>
                              {card.type}
                            </span>
                            <p className="mt-1.5 text-[11px] font-semibold leading-snug text-af-ink">
                              {card.title}
                            </p>
                            <p className="mt-1.5 text-[10px] font-medium text-af-muted">{card.id}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>

                <div className="mt-4 flex items-center gap-3 rounded-xl border border-af-primary/20 bg-af-primary/5 px-4 py-3">
                  <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-af-grad text-white shadow-af-sm">
                    <Zap className="h-4 w-4" />
                  </span>
                  <div className="flex-1">
                    <p className="text-[11px] font-semibold text-af-ink">Sprint completes in 2d 4h</p>
                    <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-af-border">
                      <div className="h-full w-[72%] rounded-full bg-af-grad" />
                    </div>
                  </div>
                  <span className="text-[11px] font-semibold text-af-primary">72%</span>
                </div>
              </div>
            </div>

            {/* Floating badges */}
            <div className="absolute -bottom-12 -left-4 z-10 hidden animate-float items-center gap-2 rounded-2xl border border-af-border bg-af-surface px-3.5 py-2.5 shadow-af-lg sm:flex">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/10 text-af-success">
                <ShieldCheck className="h-4 w-4" />
              </span>
              <div>
                <p className="text-[11px] font-bold text-af-ink">Deploy succeeded</p>
                <p className="text-[10px] text-af-muted">v2.14.0 · 42s ago</p>
              </div>
            </div>
            <div className="absolute -right-2 -top-5 hidden animate-float items-center gap-2 rounded-2xl border border-af-border bg-af-surface px-3.5 py-2.5 shadow-af-lg delay-300 sm:flex">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-af-primary/10 text-af-primary">
                <TrendingUp className="h-4 w-4" />
              </span>
              <div>
                <p className="text-[11px] font-bold text-af-ink">+24% velocity</p>
                <p className="text-[10px] text-af-muted">vs. last sprint</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}

export default Hero
