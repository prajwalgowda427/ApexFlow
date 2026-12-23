import { Layers, Bug, GitBranch, Clock, Shield, BarChart3 } from 'lucide-react'

const features = [
  {
    icon: Layers,
    tile: 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-300',
    title: 'Unified Ticket Management',
    description: 'IT incidents, developer stories, and QA bugs — all tracked in one workspace with custom workflows.',
  },
  {
    icon: Bug,
    tile: 'bg-rose-500/10 text-rose-600 dark:text-rose-300',
    title: 'Bug & QA Tracking',
    description: 'Log bugs with severity, steps to reproduce, screenshots, and link them directly to sprint tickets.',
  },
  {
    icon: GitBranch,
    tile: 'bg-violet-500/10 text-violet-600 dark:text-violet-300',
    title: 'Sprints & Backlog',
    description: 'Plan sprints, rank your backlog, track velocity, and close cycles with confidence.',
  },
  {
    icon: Clock,
    tile: 'bg-amber-500/10 text-amber-600 dark:text-amber-300',
    title: 'SLA & Time Tracking',
    description: 'Monitor response and resolution times for IT tickets with built-in SLA alerts and escalations.',
  },
  {
    icon: Shield,
    tile: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-300',
    title: 'Enterprise Security',
    description: 'Role-based access, audit logs, SSO/SAML, and data encryption for teams of any size.',
  },
  {
    icon: BarChart3,
    tile: 'bg-cyan-500/10 text-cyan-600 dark:text-cyan-300',
    title: 'Real-time Reports',
    description: 'Burndown charts, velocity trends, and team workload dashboards updated live.',
  },
]

export function Features() {
  return (
    <section id="features" className="relative py-20 lg:py-24">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto mb-14 max-w-2xl text-center">
          <span className="eyebrow">Platform</span>
          <h2 className="section-title mt-4">Everything your team needs to ship</h2>
          <p className="section-subtitle !mb-0">
            Built for IT, development, and testing teams working in one synchronized flow.
          </p>
        </div>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((feature) => (
            <div key={feature.title} className="feature-card group">
              <div className={`icon-tile mb-5 ${feature.tile} transition-transform duration-300 group-hover:scale-110`}>
                <feature.icon className="h-5 w-5" />
              </div>
              <h3 className="mb-2 text-lg font-semibold text-af-ink">{feature.title}</h3>
              <p className="text-sm leading-relaxed text-af-body">{feature.description}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

export default Features
